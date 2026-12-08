from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from indicator_style import (show_chart, show_table, YEAR_COLORS, year_color, ORANGE, RED,
                             TABLE_TITLE, HISTORY_LABEL)

INDICATOR = "Prioritetiniai KET pažeidimai"
CSV = Path(__file__).resolve().parent / "prioritetiniu_ket_pazeidimu_rodiklis.csv"
QUARTERS = {1: "I ketv.", 2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}
KEY = ["Metai", "Ketvirtis", "Įstaiga"]
AGENCIES = {f"{a} aps. VPK" for a in (
    "Alytaus", "Kauno", "Klaipėdos", "Marijampolės", "Panevėžio",
    "Šiaulių", "Tauragės", "Telšių", "Utenos", "Vilniaus"
)}
APPROVED = {
    (2024, 1, "Klaipėdos aps. VPK"): (3665, 3590),
    (2024, 1, "Tauragės aps. VPK"): (761, 732),
    (2024, 3, "Šiaulių aps. VPK"): (7630, 7631),
    (2025, 3, "Alytaus aps. VPK"): (3585, 3584),
}
VALUE = "Rodiklio reikšmė"
PLAN = "Siektina reikšmė"
COMPONENTS = ["Prioritetiniai KET pažeidimai", "Neprioritetiniai KET pažeidimai", "PD KPV pažeidimai"]
PCT = "Perskaičiuota reikšmė (proc.)"
NOTE = "Nuo 2026 m. pasikeitė rodiklio metodika ir matavimo vienetas; rezultatai nėra tiesiogiai palyginami."


def validate(d):
    required = set(KEY + COMPONENTS + [
        VALUE, PLAN, PCT, "Rodiklis", "Plano matavimo vienetas", "VPK reikšmė",
        "VAKV reikšmė", "VAKV reikšmė (proc.)", "Koordinatoriaus reikšmė",
        "Koordinatoriaus planas", "Rodiklio matavimo vienetas", "Rodiklio pavadinimas", "Šaltinis"
    ])
    if d.empty or not required.issubset(d.columns) or d.duplicated(KEY).any():
        raise ValueError("Trūksta duomenų ar stulpelių arba kartojasi įrašai.")
    if d[KEY + [VALUE, PLAN, "Rodiklis", "VPK reikšmė"]].isna().any().any():
        raise ValueError("Trūksta privalomų reikšmių.")
    if set(d["Metai"]) != {2024, 2025, 2026} or not d["Ketvirtis"].isin(QUARTERS).all():
        raise ValueError("Nenumatytas ataskaitinis laikotarpis – reikia peržiūrėti metodiką.")
    for year, g in d.groupby("Metai"):
        expected = {1, 2, 3, 4} if year < 2026 else set(range(1, int(g["Ketvirtis"].max()) + 1))
        if set(g["Ketvirtis"]) != expected:
            raise ValueError(f"Trūksta {year} m. laikotarpių.")
        for q, part in g.groupby("Ketvirtis"):
            if set(part["Įstaiga"]) != AGENCIES:
                raise ValueError(f"Nesutampa įstaigų sąrašas: {year}, {q}")
    for c in ["Rodiklis", "VPK reikšmė", PLAN]:
        v = d[c]
        if not np.isfinite(v).all() or (v < 0).any() or (v % 1 != 0).any():
            raise ValueError(f"Netinkamos reikšmės: {c}")
    hist = d[d["Metai"] < 2026]
    current = d[d["Metai"] == 2026]
    for part, unit in [(hist, "proc."), (current, "sk.")]:
        if not (part["Rodiklio matavimo vienetas"].eq(unit) & part["Plano matavimo vienetas"].eq(unit)).all():
            raise ValueError("Nesutampa matavimo vienetai.")
    a, b, c = (hist[col] for col in COMPONENTS)
    for v in (a, b, c):
        if not np.isfinite(v).all() or (v < 0).any() or (v % 1 != 0).any():
            raise ValueError("Netinkamos istorinės sudedamosios reikšmės.")
    if ((a < c) | (a + b - c <= 0)).any():
        raise ValueError("Neteisingas istorinio rodiklio vardiklis ar skaitiklis.")
    calc = (a - c) / (a + b - c) * 100
    for col in [PCT, "VAKV reikšmė (proc.)", VALUE]:
        if not np.allclose(calc, hist[col], rtol=0, atol=1e-8):
            raise ValueError(f"Rodiklio formulė nesutampa: {col}")
    if not (hist[PLAN].eq(70) & hist["Rodiklis"].eq(a) & hist["VAKV reikšmė"].eq(a)).all():
        raise ValueError("Nesutampa istorinis planas arba VAKV skaičiai.")
    for _, row in hist.iterrows():
        if row["VPK reikšmė"] != row["VAKV reikšmė"]:
            key = tuple(row[k] for k in KEY)
            if APPROVED.get(key) != (row["VPK reikšmė"], row["VAKV reikšmė"]):
                raise ValueError(f"Naujas nepatvirtintas VPK ir VAKV neatitikimas: {key}")
    if not (current[VALUE].eq(current["Rodiklis"]) & current["VPK reikšmė"].eq(current["Rodiklis"]) &
            current[PLAN].eq(current["Koordinatoriaus planas"]) & current[PLAN].gt(0)).all():
        raise ValueError("Nesutampa 2026 m. faktinė arba planinė reikšmė.")
    checked = current[current["Koordinatoriaus reikšmė"].notna()]
    if not checked["Rodiklis"].eq(checked["Koordinatoriaus reikšmė"]).all():
        raise ValueError("Nesutampa koordinatoriaus faktinės reikšmės.")
    if current.loc[current["Ketvirtis"].eq(3), "Koordinatoriaus reikšmė"].isna().any():
        raise ValueError("Trūksta 2026 m. I–III ketv. koordinatoriaus reikšmių.")
    if not current.groupby("Įstaiga")[PLAN].nunique().eq(1).all():
        raise ValueError("Metinis planas keičiasi tarp ketvirčių.")
    return d


@st.cache_data(ttl=300)
def load_data(version):
    return validate(pd.read_csv(CSV))


def number(v):
    return f"{v:,.0f}".replace(",", " ")


def hover_data(part, year, axis):
    if year < 2026:
        cols = ["Įstaiga"] + COMPONENTS + [PLAN]
        hover = (
            "<b>%{customdata[0]}</b> · " + str(year) + " m.<br>"
            "Rodiklio reikšmė: %{" + axis + ":.1f} %<br>"
            "Prioritetiniai KET pažeidimai: %{customdata[1]:,.0f}<br>"
            "Neprioritetiniai KET pažeidimai: %{customdata[2]:,.0f}<br>"
            "PD KPV pažeidimai (atimami): %{customdata[3]:,.0f}<br>"
            "Metinis planas: %{customdata[4]:.0f} %<extra></extra>"
        )
    else:
        cols = ["Įstaiga", PLAN]
        hover = (
            "<b>%{customdata[0]}</b> · " + str(year) + " m.<br>"
            "Faktinė reikšmė: %{" + axis + ":,.0f} sk.<br>"
            "Metinis planas: %{customdata[1]:,.0f} sk.<extra></extra>"
        )
    return part[cols].to_numpy(), hover


def comparison(period):
    year = int(period["Metai"].iloc[0])
    q = int(period["Ketvirtis"].iloc[0])
    part = period.sort_values(VALUE, ascending=False).reset_index(drop=True)
    n = len(part)
    data, hover = hover_data(part, year, "x")
    fig = go.Figure(go.Bar(x=part[VALUE], y=list(range(n)), orientation="h",
                           width=.82, customdata=data,
                           hovertemplate=hover))
    shapes, labels = [], []
    if year < 2026:
        title = "Išaiškintų prioritetinių KET pažeidimų dalis"
        axis_title, suffix, xrange = "Rodiklio reikšmė (proc.)", " %", [0, 100]
        plan = part[PLAN].iloc[0]
        shapes.append(dict(type="line", xref="x", yref="paper", x0=plan, x1=plan, y0=0, y1=1,
                           line=dict(color=RED, width=2, dash="dash")))
        labels.append(dict(x=plan, y=1.03, xref="x", yref="paper",
                           text=f"Siektina reikšmė: {plan:.0f} %", showarrow=False, font=dict(color=RED)))
    else:
        title = "Išaiškinta prioritetinių KET pažeidimų"
        axis_title, suffix = "Rodiklio reikšmė (sk.)", ""
        xrange = [0, max(part[VALUE].max(), part[PLAN].max()) * 1.15]
        for j, row in part.iterrows():
            plan = row[PLAN]
            shapes.append(dict(type="line", xref="x", yref="y", x0=plan, x1=plan, y0=j-.4, y1=j+.4,
                               line=dict(color=RED, width=2, dash="dash")))
            labels.append(dict(x=plan, y=j, xref="x", yref="y", text=number(plan),
                               showarrow=False, xanchor="left", xshift=5,
                               bgcolor="rgba(255,255,255,0.9)", font=dict(color=RED, size=12)))
    fig.update_layout(title=dict(text=f"{title} – {year} m. {QUARTERS[q]}", x=.5),
                      template="plotly_white", height=650, font=dict(size=14, color="#24364B"),
                      bargap=.15, showlegend=False, separators=", ",
                      xaxis=dict(title=axis_title, range=xrange,
                                 ticksuffix=suffix, tickformat=",.0f", showgrid=False, zeroline=False),
                      yaxis=dict(tickmode="array", tickvals=list(range(n)),
                                 ticktext=part["Įstaiga"].tolist(), autorange="reversed", showgrid=False, zeroline=False),
                      shapes=shapes, annotations=labels, margin=dict(l=210, r=50, t=75, b=65))
    return fig


def period_table(period):
    year = int(period["Metai"].iloc[0])
    if year < 2026:
        cols = ["Įstaiga"] + COMPONENTS + [VALUE, PLAN]
        table = period[cols].sort_values("Įstaiga").rename(columns={
            "Įstaiga": "Teritorija / įstaiga",
            "PD KPV pažeidimai": "PD KPV pažeidimai (atimami)",
            VALUE: "Rodiklis (%)", PLAN: "Siektina reikšmė (%)"
        }).copy()
        table["Rodiklis (%)"] = table["Rodiklis (%)"].round(2)
        for col in ("Prioritetiniai KET pažeidimai", "Neprioritetiniai KET pažeidimai",
                    "PD KPV pažeidimai (atimami)", "Siektina reikšmė (%)"):
            table[col] = table[col].astype(int)
    else:
        table = period[["Įstaiga", VALUE, PLAN]].sort_values("Įstaiga").rename(columns={
            "Įstaiga": "Teritorija / įstaiga",
            VALUE: "Rodiklis (sk.)", PLAN: "Siektina reikšmė (sk.)"
        }).copy()
        for col in ("Rodiklis (sk.)", "Siektina reikšmė (sk.)"):
            table[col] = table[col].astype(int)
    return table


def history(d, agency):
    fig = make_subplots(rows=1, cols=2, subplot_titles=["2024–2025 m. (proc.)", "2026 m. (sk.)"], horizontal_spacing=.15)
    part = d[d["Įstaiga"] == agency].sort_values(["Metai", "Ketvirtis"])
    for year in (2024, 2025, 2026):
        year_data = part[part["Metai"] == year]
        data, hover = hover_data(year_data, year, "y")
        fig.add_trace(go.Scatter(x=year_data["Ketvirtis"], y=year_data[VALUE],
                                 mode="lines+markers", name=f"{year} m.",
                                 line=dict(color=year_color(year), width=3), marker=dict(size=8),
                                 customdata=data, hovertemplate=hover, connectgaps=False),
                      row=1, col=1 if year < 2026 else 2)
    current = part[part["Metai"] == 2026]
    plan = current[PLAN].iloc[0]
    for col, target, label in ((1, 70, "70 %"), (2, plan, number(plan))):
        fig.add_hline(y=target, line_color=RED, line_width=2, line_dash="dash",
                      annotation_text=f"Siektina reikšmė: {label}", annotation_position="top left",
                      annotation_font_color=RED, row=1, col=col)
    fig.update_xaxes(tickmode="array", tickvals=list(QUARTERS), ticktext=list(QUARTERS.values()),
                     range=[.8, 4.2], title_text="Ataskaitinis ketvirtis")
    fig.update_yaxes(title_text="Rodiklio reikšmė (proc.)", ticksuffix=" %", range=[0, 100], row=1, col=1)
    fig.update_yaxes(title_text="Rodiklio reikšmė (sk.)", tickformat=",.0f",
                     range=[0, max(current[VALUE].max(), plan)*1.15], row=1, col=2)
    return fig


def render():
    try:
        stat = CSV.stat()
        d = load_data((stat.st_mtime_ns, stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti prioritetinių KET pažeidimų duomenų: {exc}")
        return
    st.subheader(INDICATOR)
    st.caption("Rankiniu būdu atnaujinami kaupiamieji duomenys.")
    cy, cq = st.columns(2)
    with cy:
        year = st.selectbox("Metai", sorted(d["Metai"].unique(), reverse=True), key="ket_year")
    with cq:
        quarters = sorted(d.loc[d["Metai"] == year, "Ketvirtis"].unique(), reverse=True)
        quarter = st.selectbox("Laikotarpio pabaiga", quarters, format_func=lambda q: QUARTERS[q], key="ket_quarter")
    period = d[(d["Metai"] == year) & (d["Ketvirtis"] == quarter)]
    st.subheader("Apskričių VPK palyginimas")
    show_chart(comparison(period), comparison=True)
    st.caption("Raudonas punktyras – metinė siektina reikšmė (2024–2025 m. 70 %, 2026 m. individualus VPK planas).")
    territory = st.selectbox(HISTORY_LABEL, sorted(d["Įstaiga"].unique()), key="ket_territory")
    st.subheader(f"Istorinė dinamika – {territory}")
    show_chart(history(d, territory))
    st.caption(NOTE)
    with st.expander(TABLE_TITLE):
        table = period_table(period)
        show_table(table)
        if year < 2026:
            st.caption("Formulė: (A − C) / (A + B − C) × 100. A – prioritetiniai, B – neprioritetiniai, C – PD KPV pažeidimai (atimami).")
        else:
            st.caption("Rodiklis – ataskaitiniu laikotarpiu išaiškintų prioritetinių KET pažeidimų skaičius. Individualus metinis VPK planas.")

