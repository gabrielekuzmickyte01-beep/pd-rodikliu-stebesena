"""Shared visual conventions for every indicator; no data calculations."""
import re
import numpy as np
import pandas as pd
from plotly.colors import sample_colorscale
import streamlit as st

YEAR_COLORS = {2024: "#5265CC", 2025: "#E96248", 2026: "#138E77"}
ORANGE = "#E17B35"
RED = "#C94B4B"
GREEN = "#287B59"
FONT = "#24364B"
TABLE_TITLE = "Peržiūrėti laikotarpio skaičius ir metodiką"
HISTORY_LABEL = "Teritorija / įstaiga istoriniam palyginimui"
QUARTERS = {1: "I ketv.", 2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}

def year_color(year):
    return YEAR_COLORS.get(int(year), "#9467BD")

def green_gradient(values):
    v = np.asarray(values, dtype=float)
    good = np.isfinite(v)
    scores = np.full(len(v), .55)
    if good.any() and v[good].max() != v[good].min():
        scores[good] = .12 + .84 * (v[good] - v[good].min()) / (v[good].max() - v[good].min())
    colors = sample_colorscale("Greens", scores.tolist()) if len(v) else []
    return [c if ok else "#BDBDBD" for c, ok in zip(colors, good)]

def show_chart(fig, *, comparison=False, semantic_colors=False):
    """Apply visual styling without replacing traces or reference values."""
    fig.update_layout(template="plotly_white", font=dict(size=14, color=FONT),
                      paper_bgcolor="white", plot_bgcolor="white", separators=", ",
                      hoverlabel=dict(bgcolor="white", font_size=13, font_color=FONT, align="left"))
    for axis in [fig.layout.xaxis, fig.layout.yaxis]:
        title = axis.title.text or ""
        if "(%)" in title or "(proc.)" in title:
            axis.ticksuffix = " %"
    if comparison:
        for trace in fig.data:
            if trace.type == "bar":
                if not semantic_colors:
                    trace.marker.color = green_gradient(trace.x)
                    trace.marker.colorscale = None
                    trace.marker.showscale = False
        fig.update_layout(height=650, bargap=.18, showlegend=False,
                          margin=dict(l=15, r=45, t=max(105, fig.layout.margin.t or 0), b=60))
        for annotation in fig.layout.annotations:
            label = annotation.text or ""
            if label.startswith(("Policijos sistema:", "Policijos sistemos:")):
                annotation.font.color = ORANGE
            elif label.startswith(("Siektina reikšmė:", "Plano riba:")):
                annotation.font.color = RED
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=False, automargin=True)
    else:
        for trace in fig.data:
            if trace.type != "scatter":
                continue
            name = trace.name or ""
            match = re.match(r"^(\d{4}) m\.", name)
            if match:
                trace.line.color = year_color(match.group(1))
                # Keep separately identified comparison series dashed.
                if "markers" in (trace.mode or ""):
                    trace.mode = "lines+markers"
                    trace.text = None
                    # Emphasize 2026 while retaining the shared year palette.
                    is_highlighted = int(match.group(1)) == 2026
                    trace.line.width = 5 if is_highlighted else 2.5
                    trace.marker.size = 11 if is_highlighted else 7
                    trace.opacity = 1.0 if is_highlighted else 0.7
                trace.connectgaps = False
            elif name.startswith(("Planas", "Siektina reikšmė")):
                trace.line.color = RED
                trace.line.dash = "dash"
        # Two panels with different units (KET) retain their own axes.
        multi_axis = bool(fig.layout.to_plotly_json().get("xaxis2"))
        fig.update_layout(height=550, legend=dict(title="Metai", orientation="v", x=1.02, y=1),
                          margin=dict(l=65 if multi_axis else 15, r=70 if multi_axis else 45,
                                      t=max(55, fig.layout.margin.t or 0), b=65),
                          hovermode="closest")
        fig.update_xaxes(automargin=True, gridcolor="#E5ECF6")
        fig.update_yaxes(automargin=True, gridcolor="#E5ECF6")
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})

def territory_label(value):
    if value == "Visa Lietuva":
        return "Policijos sistemos"
    return value + " VPK" if isinstance(value, str) and value.endswith(" aps.") else value

def show_table(table, **kwargs):
    table = table.copy()
    if "Teritorija / įstaiga" in table:
        table["Teritorija / įstaiga"] = table["Teritorija / įstaiga"].map(territory_label)
        table = table.sort_values("Teritorija / įstaiga")
    st.dataframe(table.round(2), hide_index=True, width="stretch")
    st.download_button("Atsisiųsti laikotarpio duomenis (CSV)",
                       data=table.to_csv(index=False).encode("utf-8-sig"),
                       file_name="laikotarpio_duomenys.csv", mime="text/csv")
