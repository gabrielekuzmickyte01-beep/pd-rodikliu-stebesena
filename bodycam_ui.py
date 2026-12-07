"""Pranešimų fiksavimas mobiliosiomis vaizdo stebėjimo priemonėmis."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

INDICATOR = "Pranešimų, į kuriuos buvo reaguota, fiksavimas mobiliosiomis vaizdo stebėjimo priemonėmis, proc."
CSV = Path(__file__).resolve().parent / "bodycam_rodiklis.csv"
TOTAL = "Policijos sistemos"
KEY = ["Metai", "Ketvirtis", "Įstaiga"]
PERIODS = {2: "I–II ketv.", 4: "I–IV ketv."}
YEAR_COLORS = {2024: "#5265CC", 2025: "#E96248", 2026: "#138E77"}
RED, ORANGE = "#C94B4B", "#E17B35"
PLAN = "Siektina reikšmė"
AGENCIES = {f"{a} aps. VPK" for a in (
    "Alytaus", "Kauno", "Klaipėdos", "Marijampolės", "Panevėžio",
    "Šiaulių", "Tauragės", "Telšių", "Utenos", "Vilniaus"
)}
NOTE = ("2024 m. I–II ketv. Panevėžio ir Šiaulių aps. VPK ataskaitose "
        "nurodyti vienodi A ir B skaičiai (5 058 ir 4 866). "
        "Abi reikšmės paliktos pagal ataskaitas; tai gali turėti įtakos bendram rodikliui.")


def validate(d):
    required = set(KEY + ["A", "B", "Rodiklis", PLAN, "Šaltinis"])
    if d.empty or not required.issubset(d.columns):
        raise ValueError("Trūksta duomenų arba stulpelių.")
    if d.duplicated(KEY).any() or d[list(required)].isna().any().any():
        raise ValueError("Rasti pasikartojantys įrašai arba trūksta reikšmių.")
    if not d["Ketvirtis"].isin(PERIODS).all() or not (d["Metai"] >= 2024).all() or not (d["Metai"] % 1 == 0).all():
        raise ValueError("Netinkami ataskaitiniai laikotarpiai.")
    last_year, last_q = max(map(tuple, d[["Metai", "Ketvirtis"]].to_numpy()))
    expected = {(y, q) for y in range(2024, int(last_year) + 1)
                for q in PERIODS if y < last_year or q <= last_q}
    if set(map(tuple, d[["Metai", "Ketvirtis"]].drop_duplicates().to_numpy())) != expected:
        raise ValueError("Trūksta pusmečio duomenų.")
    for col in ["A", "B", "Rodiklis", PLAN]:
        if not np.isfinite(d[col]).all():
            raise ValueError(f"Netinkamos reikšmės: {col}.")
    if ((d["A"] <= 0) | (d["B"] < 0) | (d["B"] > d["A"]) |
        (d["A"] % 1 != 0) | (d["B"] % 1 != 0)).any():
        raise ValueError("Netinkami A arba B skaičiai.")
    if not np.allclose(d["B"] / d["A"] * 100, d["Rodiklis"], rtol=0, atol=1e-8):
        raise ValueError("Rodiklis nesutampa su formule B / A × 100.")
    if not d[PLAN].eq(92).all():
        raise ValueError("Pasikeitė siektina reikšmė – reikia peržiūrėti.")
    for (y, q), part in d.groupby(["Metai", "Ketvirtis"]):
        if set(part["Įstaiga"]) != AGENCIES | {TOTAL}:
            raise ValueError(f"Trūksta įstaigų: {y} m., {q} ketv.")
        counties = part[part["Įstaiga"] != TOTAL]
        system = part[part["Įstaiga"] == TOTAL].iloc[0]
        if any(system[c] != counties[c].sum() for c in ("A", "B")):
            raise ValueError(f"Nesutampa Policijos sistemos ir VPK suma: {y} m., {q} ketv.")
    return d


@st.cache_data(ttl=300)
def load_data(version):
    return validate(pd.read_csv(CSV))


def hover(axis):
    return ("Rodiklis: %{" + axis + ":.2f} %<br>"
            "Reaguota į įvykius (A): %{customdata[0]:,.0f}<br>"
            "Įvykiai su vaizdo įrašu (B): %{customdata[1]:,.0f}<extra></extra>")


def comparison(period):
    bars = period[period["Įstaiga"] != TOTAL].sort_values("Rodiklis", ascending=True)
    system = period.loc[period["Įstaiga"] == TOTAL, "Rodiklis"].iloc[0]
    plan = period[PLAN].iloc[0]
    fig = go.Figure(go.Bar(
        x=bars["Rodiklis"], y=bars["Įstaiga"], orientation="h",
        marker=dict(color=bars["Rodiklis"], colorscale="Greens", showscale=False),
        customdata=bars[["A", "B"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>" + hover("x"), showlegend=False
    ))
    for value, color, label, anchor, height in (
        (plan, RED, f"Siektina reikšmė: {plan:.0f} %", "right", 1.09),
        (system, ORANGE, f"Policijos sistema: {system:.2f} %", "right", 1.025),
    ):
        fig.add_vline(x=value, line_color=color, line_dash="dash", line_width=2)
        fig.add_annotation(x=value, y=height, xref="x", yref="paper",
                           text=label, xanchor=anchor, showarrow=False, font=dict(color=color))
    fig.update_layout(template="plotly_white", height=600, showlegend=False,
                      font=dict(size=14, color="#24364B"), separators=", ",
                      xaxis=dict(title="Rodiklio reikšmė (proc.)", range=[0, 100], ticksuffix=" %",
                                 showgrid=False, zeroline=False),
                      yaxis=dict(title="", categoryorder="array", categoryarray=bars["Įstaiga"].tolist(),
                                 showgrid=False),
                      margin=dict(l=5, r=35, t=85, b=55))
    return fig


def history(d, territory):
    fig = go.Figure()
    subset = d[d["Įstaiga"] == territory]
    for year in sorted(subset["Metai"].unique()):
        part = subset[subset["Metai"] == year].sort_values("Ketvirtis")
        fig.add_trace(go.Scatter(
            x=part["Ketvirtis"], y=part["Rodiklis"], mode="lines+markers+text",
            name=f"{year} m.", line=dict(color=YEAR_COLORS.get(year, "#138E77"), width=3),
            marker=dict(size=9), connectgaps=False,
            text=[f"{v:.1f} %" for v in part["Rodiklis"]],
            textposition={2024: "top center", 2025: "bottom center", 2026: "middle right"}.get(year, "top center"),
            customdata=part[["A", "B"]].to_numpy(), hovertemplate=f"<b>{year} m.</b><br>" + hover("y")
        ))
    fig.add_hline(y=92, line_color=RED, line_dash="dash", line_width=2,
                  annotation_text="Siektina reikšmė: 92 %", annotation_position="top left",
                  annotation_font_color=RED)
    fig.update_layout(template="plotly_white", height=500, font=dict(size=14, color="#24364B"),
                      separators=", ", xaxis=dict(title="Ataskaitinis laikotarpis (kaupiamasis)",
                                                 tickmode="array", tickvals=list(PERIODS),
                                                 ticktext=list(PERIODS.values()), range=[1.8, 4.2]),
                      yaxis=dict(title="Rodiklio reikšmė (proc.)", ticksuffix=" %",
                                 range=[min(85, subset["Rodiklis"].min() - 1), 101]),
                      legend=dict(title="Metai", x=1.02, y=1),
                      margin=dict(l=15, r=55, t=35, b=55))
    return fig


def period_table(period):
    table = period[["Įstaiga", "A", "B", "Rodiklis", PLAN]].sort_values("Įstaiga").copy()
    for col in ["A", "B", PLAN]:
        table[col] = table[col].astype(int)
    table["Rodiklis"] = table["Rodiklis"].round(2)
    return table.rename(columns={"Įstaiga": "Teritorija / įstaiga",
                                 "A": "Reaguota į įvykius",
                                 "B": "Įvykiai su vaizdo įrašu",
                                 "Rodiklis": "Rodiklis (%)",
                                 PLAN: "Siektina reikšmė (%)"})


def render():
    try:
        stat = CSV.stat()
        d = load_data((stat.st_mtime_ns, stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti vaizdo fiksavimo duomenų: {exc}")
        return
    st.subheader(INDICATOR)
    st.caption("Kaupiamieji duomenys, atnaujinami kas pusmetį.")
    cy, cq = st.columns(2)
    with cy:
        year = st.selectbox("Metai", sorted(d["Metai"].unique(), reverse=True), key="bodycam_year")
    with cq:
        quarters = sorted(d.loc[d["Metai"] == year, "Ketvirtis"].unique(), reverse=True)
        quarter = st.selectbox("Laikotarpio pabaiga", quarters, format_func=lambda q: PERIODS[q], key="bodycam_quarter")
    period = d[(d["Metai"] == year) & (d["Ketvirtis"] == quarter)]
    st.subheader("Apskričių VPK palyginimas")
    st.plotly_chart(comparison(period), width="stretch", theme=None, config={"displaylogo": False})
    st.caption("Oranžinis punktyras – Policijos sistemos rezultatas; raudonas – siektina reikšmė.")
    if year == 2024 and quarter == 2:
        st.caption(NOTE)
    territories = [TOTAL] + sorted(AGENCIES)
    territory = st.selectbox("Teritorija / įstaiga istoriniam palyginimui", territories, key="bodycam_territory")
    st.subheader(f"Istorinė dinamika – {territory}")
    st.plotly_chart(history(d, territory), width="stretch", theme=None, config={"displaylogo": False})
    if territory == TOTAL or territory in {"Panevėžio aps. VPK", "Šiaulių aps. VPK"}:
        if not (year == 2024 and quarter == 2):
            st.caption(NOTE)
    with st.expander("Peržiūrėti laikotarpio skaičius ir metodiką"):
        st.dataframe(period_table(period), hide_index=True, width="stretch")
        st.caption("Formulė: B / A × 100. A – PRĮR registruoti įvykiai, į kuriuos reaguota nuvykstant "
                   "į įvykio vietą (pradėtas ikiteisminis tyrimas, IBPS patikslinimo medžiaga, "
                   "administracinio nusižengimo teisena arba nustatytas SAA įvykio tipas). "
                   "B – iš jų įvykiai, kurių vaizdo duomenys įkelti į centralizuotą vaizdo duomenų saugyklą. "
                   "Policijos sistemos rodiklis skaičiuojamas iš apskričių VPK A ir B sumų.")
