"""Common display components. Indicator values, formulas and hover templates stay in the individual modules."""
import re
import numpy as np
import pandas as pd
from plotly.colors import sample_colorscale
import plotly.graph_objects as go
import streamlit as st

YEAR_COLORS = {2024: "#5265CC", 2025: "#E96248", 2026: "#138E77"}
ORANGE = "#E17B35"
RED = "#C94B4B"
GREEN = "#287B59"
FONT = "#24364B"
TABLE_TITLE = "Peržiūrėti laikotarpio skaičius ir metodiką"
HISTORY_LABEL = "Apskritis / įstaiga"
COMPARISON_TITLE = "Įstaigų palyginimas"
QUARTERS = {1: "I ketv.", 2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}
MONTHS = {1: "Sausis", 2: "Vasaris", 3: "Kovas", 4: "Balandis", 5: "Gegužė", 6: "Birželis", 7: "Liepa", 8: "Rugpjūtis", 9: "Rugsėjis", 10: "Spalis", 11: "Lapkritis", 12: "Gruodis"}


def year_color(year):
    return YEAR_COLORS.get(int(year), "#9467BD")


def finite_number(value):
    try:
        return bool(np.isfinite(float(value)))
    except (TypeError, ValueError):
        return False


def format_value(value, unit="%", decimals=2, *, signed=False, trim=False):
    """Lithuanian presentation of numeric values; do not modify source data."""
    if not finite_number(value):
        return "—"
    value = float(value)
    if round(value, decimals) == 0:
        value = 0.0
    spec = f"{'+' if signed else ''},.{decimals}f"
    result = format(value, spec)
    if trim and "." in result:
        result = result.rstrip("0").rstrip(".")
    result = result.replace(",", " ").replace(".", ",")
    return f"{result} {unit}" if unit else result


def show_summary(value, plan, *, unit="%", decimals=2,
                 label="Policijos sistemos rodiklis", plan_missing="Nenustatyta",
                 value_missing="Nėra duomenų", lower_is_better=False, signed=False):
    """One consistent three-card summary, using only existing fact and plan values."""
    delta_unit = "proc. p." if unit == "%" else unit
    actual = format_value(value, unit, decimals, signed=signed) if finite_number(value) else value_missing
    target = format_value(plan, unit, decimals, trim=True) if finite_number(plan) else plan_missing
    delta = format_value(float(value) - float(plan), delta_unit, decimals, signed=True) if finite_number(value) and finite_number(plan) else "—"
    a, b, c = st.columns(3)
    a.metric(label, actual, border=True)
    b.metric("Siektina reikšmė", target, border=True)
    c.metric("Skirtumas nuo plano", delta, border=True,
             help=("Faktinė reikšmė minus siektina reikšmė. Mažesnė reikšmė yra geresnė."
                   if lower_is_better else "Faktinė reikšmė minus siektina reikšmė."))


_ROW_PLAN = object()


def show_territory_summary(period, territory, *, territory_col="territory", value_col="value",
                           plan_col="target", plan_value=_ROW_PLAN, display_name=None, **kwargs):
    """Use the same selected territory and period for the three top summary cards."""
    rows = period.loc[period[territory_col] == territory]
    row = rows.iloc[0] if len(rows) == 1 else None
    actual = None if row is None else row[value_col]
    if plan_value is _ROW_PLAN:
        plan_value = None if row is None else row[plan_col]
    name = display_name if display_name is not None else territory_label(territory)
    show_summary(actual, plan_value, label=f"{name} rodiklis", **kwargs)


def comparison_gradient(values, *, lower_is_better=False, split_at=None):
    """Use one continuous palette for every comparison chart.

    Without a split, green intensity follows the favorable value direction.
    With a split, keep the existing green/red meaning and apply the same
    relative gradient within each side; missing values are always gray.
    """
    v = np.asarray(values, dtype=float)
    finite = np.isfinite(v)
    quality = -v if lower_is_better else v
    colors = ["#BDBDBD"] * len(v)
    if finite_number(split_at):
        threshold = -float(split_at) if lower_is_better else float(split_at)
        distance = quality - threshold
        groups = ((finite & (distance >= 0), distance, "Greens"),
                  (finite & (distance < 0), -distance, "Reds"))
    else:
        groups = ((finite, quality, "Greens"),)
    for mask, intensity, palette in groups:
        points = intensity[mask]
        if not len(points):
            continue
        scores = np.full(len(points), .55)
        if points.max() != points.min():
            scores = .12 + .84 * (points - points.min()) / (points.max() - points.min())
        for i, color in zip(np.flatnonzero(mask), sample_colorscale(palette, scores.tolist())):
            colors[i] = color
    return colors


PLAN_TOLERANCE = 0.05
PLAN_GREEN = [[0, "#C6E9CE"], [0.5, "#56B878"], [1, "#006633"]]
PLAN_RED = [[0, "#FFCDCA"], [0.5, "#FF6661"], [1, "#E31B23"]]


def plan_colors(values, targets, lower_is_better=False):
    """Use the same relative deviation scale across agencies and indicators."""
    actual = np.asarray(values, dtype=float)
    goals = np.broadcast_to(np.asarray(targets, dtype=float), actual.shape)
    valid = np.isfinite(actual) & np.isfinite(goals)
    colors = ["#A2AAB4"] * len(actual)
    gap = (actual - goals) if lower_is_better else (goals - actual)
    limit = np.abs(goals) * PLAN_TOLERANCE
    missed = (gap > limit) & ~np.isclose(gap, limit, rtol=1e-12, atol=1e-12)
    # Continuous saturation, with half intensity 15% away from the boundary.
    distance = np.abs(gap - limit)
    scale = np.where(goals == 0, 1, np.abs(goals))
    for mask, palette in ((valid & missed, PLAN_RED), (valid & ~missed, PLAN_GREEN)):
        idx = np.flatnonzero(mask)
        if len(idx):
            scores = distance[idx] / (distance[idx] + 0.15 * scale[idx])
            for i, color in zip(idx, sample_colorscale(palette, scores.tolist())):
                colors[i] = color
    return colors


def _reference_text(label, unit, decimals):
    # Preserve the year and the actual reference amount; only format its label.
    label = re.sub(r"^Policijos sistemos:", "Policijos sistema:", label)
    label = label.replace("Plano riba:", "Siektina reikšmė:")
    label = re.sub(r" m\. planas:", " m. siektina reikšmė:", label)
    match = re.match(r"^(.*(?:Policijos sistema|Siektina reikšmė|siektina reikšmė):)\s*([+-]?\d[\d ]*(?:[.,]\d+)?)\s*(?:%|d\.|sk\.)?$", label)
    if match:
        prefix, number = match.groups()
        value = float(number.replace(" ", "").replace(",", "."))
        return f"{prefix} {format_value(value, unit, decimals, trim=not prefix.startswith('Policijos sistema'), signed=number.startswith('+'))}"
    return label


def _mark_empty_bars(fig, unit):
    """Make zero and undefined bars distinguishable without creating new hover content."""
    existing = [str(t) for tr in fig.data if tr.type == "scatter" for t in (tr.text if tr.text is not None and not isinstance(tr.text, str) else [tr.text])]
    has_zero = any(t.startswith("0 ") or t == "0" for t in existing)
    has_missing = any(t in {"Neskaičiuojama", "Nėra reikšmės"} for t in existing)
    # The asset recovery indicator already supplies its own accurate custom markers.
    if has_zero or has_missing:
        return has_zero, has_missing
    for trace in tuple(fig.data):
        if trace.type != "bar" or trace.x is None:
            continue
        vals = np.asarray(trace.x, dtype=float)
        labels = list(trace.y)
        zeros = np.flatnonzero(np.isfinite(vals) & (vals == 0))
        missing = np.flatnonzero(~np.isfinite(vals))
        for indices, is_missing in ((zeros, False), (missing, True)):
            if not len(indices):
                continue
            has_missing |= is_missing
            has_zero |= not is_missing
            opts = {"hoverinfo": "skip"} if is_missing else {
                "hovertemplate": trace.hovertemplate,
                "customdata": None if trace.customdata is None else [trace.customdata[i] for i in indices],
                "hovertext": None if trace.hovertext is None else [trace.hovertext[i] for i in indices],
            }
            fig.add_trace(go.Scatter(x=[0] * len(indices), y=[labels[i] for i in indices],
                mode="markers+text", text=["Nėra reikšmės" if is_missing else f"0 {unit}"] * len(indices),
                textposition="middle right", marker=dict(color="#777777" if is_missing else GREEN,
                size=9, symbol="x" if is_missing else "circle"), showlegend=False, **opts))
    return has_zero, has_missing


def _history_range(fig, *, zero_origin=False):
    """Use one untruncated adaptive rule; include plan lines in the visible range."""
    values = []
    for trace in fig.data:
        if trace.y is not None:
            values.extend(float(y) for y in trace.y if finite_number(y))
    for shape in fig.layout.shapes:
        if shape.yref in (None, "y") and shape.y0 == shape.y1 and finite_number(shape.y0):
            values.append(float(shape.y0))
    if not values:
        return None
    low, high = min(values), max(values)
    pad = max((high - low) * .10, max(abs(low), abs(high), 1) * .02)
    if zero_origin:
        low = min(0, low - pad)
    else:
        low = max(0, low - pad) if low >= 0 else low - pad
    return [low, high + pad]


def show_chart(fig, *, comparison=False, lower_is_better=False, gradient_split=None,
               unit="%", decimals=2, system=True, plan=True, individual=False,
               color_meaning=None, zero_origin=False, axis_title=None, targets=None):
    """Apply shared chart styling and reference legend, without changing valid hover templates."""
    fig.update_layout(template="plotly_white", font=dict(size=14, color=FONT),
                      paper_bgcolor="white", plot_bgcolor="white", separators=", ",
                      hoverlabel=dict(bgcolor="white", font_size=13, font_color=FONT, align="left"))
    title = axis_title or f"Rodiklio reikšmė ({unit})"
    ticksuffix = f" {unit}" if unit == "%" else ""
    tickformat = ",.0f" if decimals == 0 else ",.2~f"
    if comparison:
        zero_colors = {}
        no_target = False
        for trace in fig.data:
            if trace.type == "bar":
                if targets is None:
                    trace.marker.color = comparison_gradient(trace.x, lower_is_better=lower_is_better,
                                                             split_at=gradient_split)
                else:
                    colors = plan_colors(trace.x, targets, lower_is_better)
                    trace.marker.color = colors
                    no_target |= bool(np.any(~np.isfinite(np.asarray(targets, dtype=float))))
                    zero_colors.update({y: c for x, y, c in zip(trace.x, trace.y, colors) if x == 0})
                trace.marker.colorscale = None
                trace.marker.showscale = False
        has_zero, has_missing = _mark_empty_bars(fig, unit)
        if zero_colors:
            for marker in fig.data:
                if marker.type == "scatter" and marker.marker.symbol != "x" and marker.y is not None:
                    if all(y in zero_colors for y in marker.y):
                        marker.marker.color = [zero_colors[y] for y in marker.y]
        fig.update_layout(height=650, bargap=.18, showlegend=False,
                          margin=dict(l=15, r=60, t=115, b=65))
        # Keep reference labels inside the plotting area when a line is near an edge.
        bar_values = [float(v) for tr in fig.data if tr.type == "bar" for v in tr.x if finite_number(v)]
        ref_values = [float(a.x) for a in fig.layout.annotations
                      if (a.xref in (None, "x") and finite_number(a.x))]
        bounds = fig.layout.xaxis.range
        low, high = (map(float, bounds) if bounds is not None and len(bounds) == 2 else
                     (min([0] + bar_values + ref_values), max([0] + bar_values + ref_values)))
        def anchor(annotation):
            if not finite_number(annotation.x) or high <= low:
                return "center"
            relative = (float(annotation.x) - low) / (high - low)
            return "left" if relative < .20 else "right" if relative > .80 else "center"
        for annotation in fig.layout.annotations:
            label = _reference_text(annotation.text or "", unit, decimals)
            annotation.text = label
            if label.startswith("Policijos sistema:"):
                annotation.font.color = ORANGE
                annotation.yref, annotation.y, annotation.xanchor = "paper", 1.14, anchor(annotation)
                annotation.showarrow = False
            elif label.startswith("Siektina reikšmė:"):
                annotation.font.color = RED
                annotation.yref, annotation.y, annotation.xanchor = "paper", 1.04, anchor(annotation)
                annotation.showarrow = False
        fig.update_xaxes(title_text=title, ticksuffix=ticksuffix, tickformat=tickformat, showgrid=False)
        fig.update_yaxes(showgrid=False, automargin=True)
        st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})
        notes = []
        if system:
            notes.append("Oranžinis punktyras – Policijos sistemos rodiklis.")
        if plan:
            notes.append("Raudonas punktyras – siektina reikšmė." if not individual else
                         "Raudoni punktyrai – individualios VPK siektinos reikšmės.")
        if color_meaning:
            notes.append(color_meaning)
        if targets is not None:
            if plan:
                notes.append("Žalia – planas pasiektas arba nuokrypis neviršija 5 % plano. Raudona – iki plano trūksta daugiau nei 5 %."
                             if not lower_is_better else
                             "Žalia – plano riba neviršyta arba viršyta iki 5 %. Raudona – riba viršyta daugiau nei 5 %.")
            if no_target:
                notes.append("Pilka – planas nenustatytas.")
        if has_zero:
            notes.append("Taškas – 0." if targets is not None else "Žalias taškas – 0.")
        if has_missing:
            notes.append("Pilkas kryželis – reikšmė nepateikta arba neskaičiuojama.")
        if notes:
            st.caption(" ".join(notes))
    else:
        for trace in fig.data:
            if trace.type != "scatter":
                continue
            name = trace.name or ""
            match = re.match(r"^(\d{4}) m\.", name)
            if match:
                trace.line.color = year_color(match.group(1))
                if "markers" in (trace.mode or ""):
                    trace.mode = "lines+markers"
                    trace.text = None
                    is_highlighted = int(match.group(1)) == 2026
                    trace.line.width = 5 if is_highlighted else 2.5
                    trace.marker.size = 11 if is_highlighted else 7
                    trace.opacity = 1.0 if is_highlighted else 0.7
                trace.connectgaps = False
            elif name.startswith(("Planas", "Siektina reikšmė")):
                trace.line.color = RED
                trace.line.dash = "dash"
        for annotation in fig.layout.annotations:
            annotation.text = _reference_text(annotation.text or "", unit, decimals)
        fig.update_layout(height=550, legend=dict(title="Metai", orientation="v", x=1.02, y=1),
                          margin=dict(l=15, r=65, t=65, b=65), hovermode="closest")
        fig.update_xaxes(title_text="Ataskaitinio laikotarpio pabaiga", automargin=True, gridcolor="#E5ECF6")
        limits = _history_range(fig, zero_origin=zero_origin)
        fig.update_yaxes(title_text=title, ticksuffix=ticksuffix, tickformat=tickformat,
                         automargin=True, gridcolor="#E5ECF6")
        if limits is not None:
            fig.update_yaxes(range=limits, autorange=False)
        st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})


def territory_label(value):
    if value == "Visa Lietuva":
        return "Policijos sistemos"
    return value + " VPK" if isinstance(value, str) and value.endswith(" aps.") else value


def show_formula(expression, variables, *, notes=None):
    """Render a consistent symbolic formula, variable key and methodological notes."""
    st.caption(f"**Formulė: X = {expression}**")
    st.caption("; ".join(f"{letter} – {description}" for letter, description in variables.items()) + ".")
    if notes:
        st.caption(notes)


def show_table(table, *, unit="%", decimals=2):
    """Place comparable values first; retain all source columns and numeric CSV data."""
    table = table.copy()
    actual, plan = f"Rodiklio reikšmė ({unit})", f"Siektina reikšmė ({unit})"
    actual_aliases = {"Rodiklio reikšmė", "Rodiklis (%)", "Rodiklis (sk.)", "Pokytis (%)"}
    plan_aliases = {"Siektina reikšmė", "Siektina reikšmė (%)", "Siektina reikšmė (sk.)"}
    table = table.rename(columns={c: actual if c in actual_aliases else plan for c in table if c in actual_aliases | plan_aliases})
    if "Teritorija / įstaiga" in table:
        table["Teritorija / įstaiga"] = table["Teritorija / įstaiga"].map(territory_label)
        table = (table.assign(_system_first=table["Teritorija / įstaiga"].ne("Policijos sistemos"))
                 .sort_values(["_system_first", "Teritorija / įstaiga"]).drop(columns="_system_first"))
    first = [c for c in ["Teritorija / įstaiga", actual, plan, "Įvykdymas nuo plano (%)"] if c in table]
    table = table[first + [c for c in table if c not in first]]
    config = {}
    for c in table.select_dtypes(include="number").columns:
        v = table[c].dropna()
        places = decimals if c == actual else (0 if (v % 1 == 0).all() else 2)
        config[c] = st.column_config.NumberColumn(format=f"%.{places}f")
    st.dataframe(table, hide_index=True, width="stretch", column_config=config)
    if table.isna().any().any():
        st.caption("Tuščia reikšmė – duomenų nėra, reikšmė neskaičiuojama arba planas nenustatytas.")
    st.download_button("Atsisiųsti laikotarpio duomenis (CSV)",
                       data=table.to_csv(index=False).encode("utf-8-sig"),
                       file_name="laikotarpio_duomenys.csv", mime="text/csv")
