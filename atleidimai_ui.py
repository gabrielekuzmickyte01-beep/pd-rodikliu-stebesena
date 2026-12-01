"""Atleistų policijos pareigūnų savanoriškais pagrindais dalis."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

INDICATOR = "Atleistų iš policijos sistemos pareigūnų (savanoriškais pagrindais) nuo visų atleistų policijos pareigūnų dalis, proc."
CSV = Path(__file__).resolve().parent / "atleistu_pareigunu_2026.csv"
TOTAL = "Policijos sistemos"
LIMIT = 67.0
QUARTERS = {1: "I ketv.", 2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}
REQUIRED = {"year", "quarter", "territory", "voluntary", "total", "value", "target", "achievement"}
TERRITORIES = {"Alytaus aps. VPK", "Kauno aps. VPK", "Klaipėdos aps. VPK", "Marijampolės aps. VPK", "Panevėžio aps. VPK", "Šiaulių aps. VPK", "Tauragės aps. VPK", "Telšių aps. VPK", "Utenos aps. VPK", "Vilniaus aps. VPK", "LKPB", "LPM", "PD prie VRM", TOTAL}


@st.cache_data(ttl=300)
def load_dismissals(file_version):
    data = pd.read_csv(CSV)
    # Suderinamumas su ankstesne suvestine.
    if "total_dismissed" in data.columns:
        data = data.rename(columns={"total_dismissed": "total"})
        data["target"] = LIMIT
        data["value"] = data.voluntary / data.total.replace(0, np.nan) * 100
        data["achievement"] = data.target / data.value.replace(0, np.nan) * 100
        data = data[list(REQUIRED)]
    if set(data.columns) != REQUIRED or data.empty or data.duplicated(["year", "quarter", "territory"]).any():
        raise ValueError("Neteisinga CSV struktūra arba dublikatai")
    if not data.quarter.isin([1, 2, 3, 4]).all():
        raise ValueError("Netinkami ketvirčiai")
    if data[["year", "quarter", "voluntary", "total", "target"]].isna().any().any():
        raise ValueError("Trūksta pradinių duomenų")
    if ((data.voluntary < 0) | (data.total < 0) | (data.voluntary > data.total)).any():
        raise ValueError("Netinkami atleidimų skaičiai")
    for (year, q), part in data.groupby(["year", "quarter"]):
        if set(part.territory) != TERRITORIES or len(part) != 14:
            raise ValueError(f"Trūksta įstaigų: {year}, {q} ketv.")
        overall = part.loc[part.territory == TOTAL].iloc[0]
        other = part.loc[part.territory != TOTAL]
        if overall.voluntary != other.voluntary.sum() or overall.total != other.total.sum():
            raise ValueError(f"Policijos sistemos suma nesutampa: {year}, {q} ketv.")
    calculated = data.voluntary / data.total.replace(0, np.nan) * 100
    if not np.isclose(data.value, calculated, rtol=0, atol=.001, equal_nan=True).all():
        raise ValueError("Procentai neatitinka formulės")
    if not np.isclose(data.target, LIMIT).all():
        raise ValueError("Netinkama siektina reikšmė")
    achievement = data.target / data.value.replace(0, np.nan) * 100
    if not np.isclose(data.achievement, achievement, rtol=0, atol=.001, equal_nan=True).all():
        raise ValueError("Įvykdymas neatitinka formulės")
    return data


def fmt(value, suffix=" %"):
    return "Neskaičiuojama" if pd.isna(value) else f"{value:.2f}{suffix}"


def bar_color(value):
    # Šiam rodikliui mažesnis procentas – geresnis.
    if pd.isna(value):
        return "#bdbdbd"
    if value <= LIMIT:
        return "#238a63" if value <= 40 else "#69b78b" if value <= 55 else "#a6d6b8"
    return "#f1aaa1" if value <= 75 else "#df7168" if value <= 90 else "#bc3838"


def render():
    try:
        stat = CSV.stat()
        data = load_dismissals((stat.st_mtime_ns, stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti rodiklio duomenų: {exc}")
        return

    st.subheader(INDICATOR)
    st.caption("Kuo mažesnė reikšmė, tuo geriau. Planinė riba – ne daugiau kaip 67 %. Ataskaitiniai laikotarpiai kaupiamieji nuo metų pradžios.")
    cy, cq = st.columns(2)
    with cy:
        year = st.selectbox("Metai", sorted(data.year.unique(), reverse=True), key="dismissals_year")
    with cq:
        quarters = sorted(data.loc[data.year == year, "quarter"].unique(), reverse=True)
        quarter = st.selectbox("Laikotarpio pabaiga", quarters, format_func=lambda q: QUARTERS[q], key="dismissals_quarter")
    territories = [TOTAL] + sorted(t for t in data.territory.unique() if t != TOTAL)
    territory = TOTAL

    period = data[(data.year == year) & (data.quarter == quarter)]
    overall = period.loc[period.territory == TOTAL].iloc[0]
    chosen = period.loc[period.territory == territory].iloc[0]
    national = float(overall.value)
    selected = float(chosen.value)
    m1, m2, m3 = st.columns(3)
    m1.metric("Rodiklio reikšmė", fmt(selected))
    m2.metric("Policijos sistemos rodiklis", f"{national:.2f} %")
    m3.metric("Skirtumas nuo plano ribos", "Neskaičiuojama" if pd.isna(selected) else f"{selected - LIMIT:+.2f} proc. p.")
    st.caption(f"Pasirinktas laikotarpis: {year} m. {QUARTERS[quarter]} | Siektina reikšmė: {LIMIT:.0f} %.")

    st.subheader("Apskričių VPK, LKPB, LPM ir PD prie VRM palyginimas")
    bars = period.loc[period.territory != TOTAL].sort_values(["value", "territory"], ascending=[True, True]).copy()
    colors = [bar_color(v) for v in bars.value]
    fig = go.Figure(go.Bar(
        x=bars.value, y=bars.territory, orientation="h",
        marker=dict(color=colors),
        customdata=bars[["voluntary", "total", "target", "achievement"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>Rodiklis: %{x:.2f} %<br>Savanoriškai atleista: %{customdata[0]:.0f}<br>Iš viso atleista: %{customdata[1]:.0f}<br>Siektina reikšmė: %{customdata[2]:.0f} %<br>Įvykdymas nuo plano: %{customdata[3]:.2f} %<extra></extra>",
        showlegend=False,
    ))
    # Linijų užrašai pateikiami skirtinguose aukščiuose, kad nepersidengtų.
    fig.add_vline(x=national, line_color="#e17b35", line_dash="dash", line_width=2)
    fig.add_vline(x=LIMIT, line_color="#c62828", line_dash="dash", line_width=2)
    fig.add_annotation(
        x=national, y=1.14, xref="x", yref="paper",
        text=f"Policijos sistema: {national:.2f} %",
        showarrow=False, xanchor="center", yanchor="bottom",
        font=dict(color="#c86a26", size=13),
    )
    fig.add_annotation(
        x=LIMIT, y=1.04, xref="x", yref="paper",
        text=f"Plano riba: {LIMIT:.0f} %",
        showarrow=False, xanchor="center", yanchor="bottom",
        font=dict(color="#c62828", size=13),
    )
    fig.update_layout(
        template="plotly_white", height=680, showlegend=False,
        xaxis_title="Savanoriškai atleistų pareigūnų dalis (%)",
        yaxis=dict(title="", categoryorder="array", categoryarray=bars.territory.tolist()),
        margin=dict(l=5, r=45, t=105, b=40),
    )
    fig.update_xaxes(range=[0, 105])
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})
    st.caption("Žalia – reikšmė neviršija 67 % plano ribos, raudona – viršija. Viršuje pateikiami didžiausi (blogiausi) rezultatai. Oranžinė linija – Policijos sistemos faktas; raudona – plano riba. Jei atleistų pareigūnų nėra, rodiklis neskaičiuojamas.")

    st.subheader("Istorinė rodiklio dinamika")
    territory = st.selectbox("Teritorija / įstaiga", territories, key="dismissals_territory")
    trend = data[data.territory == territory].sort_values(["year", "quarter"])
    chart = go.Figure()
    for trend_year, group in trend.groupby("year"):
        chart.add_trace(go.Scatter(
            x=group.quarter, y=group.value, mode="lines+markers",
            marker=dict(size=9), line=dict(width=3),
            customdata=group[["voluntary", "total", "target", "achievement"]].to_numpy(),
            hovertemplate=f"<b>{trend_year} m.</b><br>Ketvirtis: %{{x}}<br>Rodiklis: %{{y:.2f}} %<br>Savanoriškai atleista: %{{customdata[0]:.0f}}<br>Iš viso atleista: %{{customdata[1]:.0f}}<br>Siektina reikšmė: %{{customdata[2]:.0f}} %<br>Įvykdymas nuo plano: %{{customdata[3]:.2f}} %<extra></extra>",
            name=f"{trend_year} m.", connectgaps=False,
        ))
    chart.add_hline(y=LIMIT, line_color="#c62828", line_dash="dash", line_width=2,
                    annotation_text=f"Plano riba: {LIMIT:.0f} %", annotation_position="top right")
    values = trend.value.dropna().tolist() + [LIMIT]
    low = max(0, min(values) - 5)
    high = min(105, max(values) + 5)
    if high <= low:
        high = min(105, low + 10)
    chart.update_layout(
        template="plotly_white", height=480,
        xaxis=dict(title="Ketvirtis (kaupiamasis laikotarpis)", tickmode="array", tickvals=[1, 2, 3, 4],
                   ticktext=list(QUARTERS.values()), range=[.8, 4.2]),
        yaxis=dict(title="Savanoriškai atleistų pareigūnų dalis (%)", ticksuffix=" %", range=[low, high]),
        margin=dict(l=15, r=45, t=40, b=45), showlegend=True, legend_title="Metai"
    )
    st.plotly_chart(chart, width="stretch", theme=None, config={"displaylogo": False})
    st.caption("Žemiau 67 % ribos – planas pasiektas; virš jos – planas viršytas. Rodiklis apima visą laikotarpį nuo sausio pradžios.")

    with st.expander("Peržiūrėti pasirinkto laikotarpio skaičius ir metodiką"):
        table = period[["territory", "voluntary", "total", "value", "target", "achievement"]].sort_values("territory").rename(
            columns={"territory": "Teritorija / įstaiga", "voluntary": "Savanoriškai atleista",
                     "total": "Iš viso atleista", "value": "Rodiklis (%)", "target": "Siektina reikšmė (%)", "achievement": "Įvykdymas nuo plano (%)"})
        st.dataframe(table, hide_index=True, width="stretch")
        st.caption("Formulė: savanoriškai atleistų pareigūnų skaičius / visų atleistų pareigūnų skaičius × 100. Savanoriški pagrindai: paties prašymu, šalių susitarimu, išėjimas į pareigūnų ir karių valstybinę pensiją ir perkėlimas į kitą įstaigą. Šaltinis: POLIS PP; ataskaitos pateiktos 2026 m. I–III ketvirčiams.")
        st.caption("Jeigu ataskaitiniu laikotarpiu nebuvo atleista nė vieno pareigūno, rodiklio reikšmė neskaičiuojama.")
