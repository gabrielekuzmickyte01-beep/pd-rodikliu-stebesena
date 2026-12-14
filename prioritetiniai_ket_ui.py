from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from indicator_style import (show_summary, COMPARISON_TITLE, show_chart, show_table, year_color, RED, TABLE_TITLE, HISTORY_LABEL)

INDICATOR = "Išaiškinta prioritetinių KET pažeidimų, ne mažiau kaip, sk."
CSV = Path(__file__).resolve().parent / "prioritetiniu_ket_pazeidimu_rodiklis.csv"
QUARTERS = {1: "I ketv.", 2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}
KEY = ["Metai", "Ketvirtis", "Įstaiga"]
AGENCIES = {f"{a} aps. VPK" for a in (
    "Alytaus", "Kauno", "Klaipėdos", "Marijampolės", "Panevėžio",
    "Šiaulių", "Tauragės", "Telšių", "Utenos", "Vilniaus"
)}
VALUE = "Rodiklio reikšmė"
PLAN = "Siektina reikšmė"


def validate(d):
    required = set(KEY + [
        VALUE, PLAN, "Rodiklis", "Plano matavimo vienetas", "VPK reikšmė",
        "Koordinatoriaus reikšmė", "Koordinatoriaus planas",
        "Rodiklio matavimo vienetas", "Rodiklio pavadinimas", "Šaltinis"
    ])
    if d.empty or not required.issubset(d.columns) or d.duplicated(KEY).any():
        raise ValueError("Trūksta duomenų ar stulpelių arba kartojasi įrašai.")
    if d[KEY + [VALUE, PLAN, "Rodiklis", "VPK reikšmė"]].isna().any().any():
        raise ValueError("Trūksta privalomų reikšmių.")
    if set(d["Metai"]) != {2026} or not d["Ketvirtis"].isin(QUARTERS).all():
        raise ValueError("Nenumatytas ataskaitinis laikotarpis – reikia peržiūrėti metodiką.")
    expected = set(range(1, int(d["Ketvirtis"].max()) + 1))
    if set(d["Ketvirtis"]) != expected:
        raise ValueError("Trūksta 2026 m. laikotarpių.")
    for q, part in d.groupby("Ketvirtis"):
        if set(part["Įstaiga"]) != AGENCIES:
            raise ValueError(f"Nesutampa įstaigų sąrašas: 2026, {q}")
    for c in ["Rodiklis", "VPK reikšmė", PLAN]:
        v = d[c]
        if not np.isfinite(v).all() or (v < 0).any() or (v % 1 != 0).any():
            raise ValueError(f"Netinkamos reikšmės: {c}")
    if not (d["Rodiklio matavimo vienetas"].eq("sk.") & d["Plano matavimo vienetas"].eq("sk.")).all():
        raise ValueError("Nesutampa matavimo vienetai.")
    current = d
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
    title = INDICATOR
    axis_title, suffix = "Rodiklio reikšmė (sk.)", ""
    xrange = [0, max(part[VALUE].max(), part[PLAN].max()) * 1.15]
    for j, row in part.iterrows():
        plan = row[PLAN]
        shapes.append(dict(type="line", xref="x", yref="y", x0=plan, x1=plan, y0=j-.4, y1=j+.4,
                           line=dict(color=RED, width=2, dash="dash")))
        labels.append(dict(x=plan, y=j, xref="x", yref="y", text=number(plan),
                           showarrow=False, xanchor="left", xshift=5,
                           bgcolor="rgba(255,255,255,0.9)", font=dict(color=RED, size=12)))
    fig.update_layout(
                      template="plotly_white", height=650, font=dict(size=14, color="#24364B"),
                      bargap=.15, showlegend=False, separators=", ",
                      xaxis=dict(title=axis_title, range=xrange,
                                 ticksuffix=suffix, tickformat=",.0f", showgrid=False, zeroline=False),
                      yaxis=dict(tickmode="array", tickvals=list(range(n)),
                                 ticktext=part["Įstaiga"].tolist(), autorange="reversed", showgrid=False, zeroline=False),
                      shapes=shapes, annotations=labels, margin=dict(l=210, r=50, t=75, b=65))
    return fig


def period_table(period):
    table = period[["Įstaiga", VALUE, PLAN]].sort_values("Įstaiga").rename(columns={
        "Įstaiga": "Teritorija / įstaiga",
        VALUE: "Rodiklis (sk.)", PLAN: "Siektina reikšmė (sk.)"
    }).copy()
    for col in ("Rodiklis (sk.)", "Siektina reikšmė (sk.)"):
        table[col] = table[col].astype(int)
    return table


def history(d, agency):
    fig = go.Figure()
    current = d[d["Įstaiga"] == agency].sort_values("Ketvirtis")
    year = int(current["Metai"].iloc[0])
    data, hover = hover_data(current, year, "y")
    fig.add_trace(go.Scatter(x=current["Ketvirtis"], y=current[VALUE],
                             mode="lines+markers", name=f"{year} m.",
                             line=dict(color=year_color(year), width=3), marker=dict(size=8),
                             customdata=data, hovertemplate=hover, connectgaps=False))
    plan = current[PLAN].iloc[0]
    fig.add_hline(y=plan, line_color=RED, line_width=2, line_dash="dash",
                  annotation_text=f"Siektina reikšmė: {number(plan)}", annotation_position="top left",
                  annotation_font_color=RED)
    fig.update_xaxes(tickmode="array", tickvals=list(QUARTERS), ticktext=list(QUARTERS.values()),
                     range=[.8, 4.2], title_text="Ataskaitinis ketvirtis")
    fig.update_yaxes(title_text="Rodiklio reikšmė (sk.)", tickformat=",.0f",
                     range=[0, max(current[VALUE].max(), plan)*1.15])
    return fig


def render():
    try:
        stat = CSV.stat()
        d = load_data((stat.st_mtime_ns, stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti prioritetinių KET pažeidimų duomenų: {exc}")
        return
    cy, cq = st.columns(2)
    with cy:
        year = st.selectbox("Metai", sorted(d["Metai"].unique(), reverse=True), key="ket_year")
    with cq:
        quarters = sorted(d.loc[d["Metai"] == year, "Ketvirtis"].unique(), reverse=True)
        quarter = st.selectbox("Laikotarpio pabaiga", quarters, format_func=lambda q: QUARTERS[q], key="ket_quarter")
    period = d[(d["Metai"] == year) & (d["Ketvirtis"] == quarter)]
    agencies = sorted(d["Įstaiga"].unique())
    # No official system aggregate: the common summary follows the selected VPK.
    selected_agency = st.session_state.get("ket_territory", agencies[0])
    if selected_agency not in agencies:
        selected_agency = agencies[0]
    selected = period.loc[period["Įstaiga"] == selected_agency].iloc[0]
    show_summary(selected[VALUE], selected[PLAN], unit="sk.", decimals=0,
                 label=f"{selected_agency} rodiklis")
    st.subheader(COMPARISON_TITLE)
    show_chart(comparison(period), comparison=True, unit="sk.", decimals=0, system=False, individual=True)
    territory = st.selectbox(HISTORY_LABEL, agencies, key="ket_territory")
    st.subheader(f"Istorinė dinamika – {territory}")
    show_chart(history(d, territory), unit="sk.", decimals=0, zero_origin=True)
    with st.expander(TABLE_TITLE):
        table = period_table(period)
        show_table(table, unit="sk.", decimals=0)
        st.caption("Rodiklis – ataskaitiniu laikotarpiu išaiškintų prioritetinių KET pažeidimų skaičius. Individualus metinis VPK planas.")

