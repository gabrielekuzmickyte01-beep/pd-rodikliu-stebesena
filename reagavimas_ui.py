"""A ir B kategorijos reagavimo į įvykius ketvirtiniai rodikliai."""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from menu_options import sorted_agencies, quarter_end_month_label
from indicator_style import (show_territory_summary, COMPARISON_TITLE, show_chart, show_table, show_formula, YEAR_COLORS, year_color, ORANGE, RED,
                             TABLE_TITLE, HISTORY_LABEL)

CSV = Path(__file__).resolve().parent / "reagavimas_ab.csv"
TOTAL = "Policijos sistemos"
from indicator_style import QUARTERS
INDICATORS = {
    "A": "Policijos reagavimo (atvykimo) į A kategorijos įvykius per nustatytą laiką dalis, proc.",
    "B": "Policijos reagavimo (atvykimo) į B kategorijos įvykius per nustatytą laiką dalis, proc.",
}
REQUIRED = {"year", "quarter", "category", "territory", "on_time", "total_events", "value", "target", "source_file"}

@st.cache_data(ttl=300)
def load_response(file_version):
    data = pd.read_csv(CSV)
    if set(data.columns) != REQUIRED:
        raise ValueError("Pasikeitė reagavimo CSV struktūra")
    if data.duplicated(["year", "quarter", "category", "territory"]).any():
        raise ValueError("Duomenyse yra pasikartojančių įrašų")
    if data[list(REQUIRED - {"source_file"})].isna().any().any():
        raise ValueError("Trūksta privalomų reikšmių")
    if set(data.category) != {"A", "B"}:
        raise ValueError("Neteisingos kategorijos")
    if data.empty or not data.quarter.isin([1, 2, 3, 4]).all() or not (data.year >= 2024).all() or not (data.year % 1 == 0).all():
        raise ValueError("Neteisingi metai arba ketvirčiai")
    last_year, last_quarter = max(map(tuple, data[["year","quarter"]].to_numpy()))
    expected_periods = {(y, q, c) for y in range(2024, int(last_year)+1)
                        for q in range(1, (int(last_quarter) if y == last_year else 4)+1)
                        for c in ("A","B")}
    observed_periods = set(map(tuple, data[["year","quarter","category"]].drop_duplicates().to_numpy()))
    if observed_periods != expected_periods:
        raise ValueError("Trūksta ketvirčių arba A / B kategorijos duomenų")
    territories = {x + " aps. VPK" for x in ["Alytaus", "Kauno", "Klaipėdos", "Marijampolės", "Panevėžio", "Šiaulių", "Tauragės", "Telšių", "Utenos", "Vilniaus"]} | {TOTAL}
    if set(data.territory) != territories:
        raise ValueError("Tikėtasi 10 apskričių ir Policijos sistemos")
    for _, part in data.groupby(["year","quarter","category"]):
        if len(part) != 11 or set(part.territory) != territories:
            raise ValueError("Trūksta teritorijų")
    if ((data.total_events <= 0) | (data.on_time < 0) | (data.on_time > data.total_events)).any():
        raise ValueError("Neteisingi įvykių skaičiai")
    if not np.isclose(data.on_time / data.total_events * 100, data.value, atol=.001, rtol=0).all():
        raise ValueError("Procentai nesutampa su formule")
    return data

def render(category):
    try:
        stat = CSV.stat()
        data = load_response((stat.st_mtime_ns, stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti reagavimo duomenų: {exc}")
        return
    segment = data.loc[data.category == category]
    cy, cq, c_territory = st.columns(3)
    with cy:
        year = st.selectbox("Metai", sorted(segment.year.unique(), reverse=True), key=f"response_{category}_year")
    with cq:
        quarters = sorted(segment.loc[segment.year == year,"quarter"].unique(), reverse=True)
        quarter = st.selectbox("Laikotarpio pabaiga", quarters, format_func=quarter_end_month_label, key=f"response_{category}_quarter")
    with c_territory:
        territories = sorted_agencies(segment.territory.unique(), total=TOTAL)
        territory = st.selectbox(HISTORY_LABEL, territories, key=f"response_{category}_territory")
    period = segment[(segment.year == year) & (segment.quarter == quarter)]
    system = period.loc[period.territory == TOTAL].iloc[0]
    national = float(system.value)
    show_territory_summary(period, territory)

    st.subheader(COMPARISON_TITLE)
    bars = period.loc[period.territory != TOTAL].sort_values("value", na_position="first", ascending=True)
    fig = go.Figure(go.Bar(
        x=bars.value, y=bars.territory, orientation="h",
        marker=dict(color=bars.value, colorscale="Greens", showscale=False),
        customdata=bars[["on_time","total_events"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>Rodiklis: %{x:.2f} %<br>Laiku reaguota: %{customdata[0]:,.0f}<br>Visi įvykiai: %{customdata[1]:,.0f}<extra></extra>",
        showlegend=False,
    ))
    fig.add_vline(x=national, line_color=ORANGE, line_dash="dash", line_width=2,
                  annotation_text=f"Policijos sistema: {national:.2f} %", annotation_position="top")
    fig.add_vline(x=float(system.target), line_color=RED, line_dash="dash", line_width=2)
    fig.add_annotation(x=float(system.target), y=1.12, xref="x", yref="paper",
                       text=f"Siektina reikšmė: {system.target:g} %", showarrow=False,
                       xanchor="right", font_color=RED)
    fig.update_layout(template="plotly_white", height=550, showlegend=False,
                      xaxis_title="Laiku reaguotų įvykių dalis (%)",
                      yaxis=dict(title="", categoryorder="array", categoryarray=bars.territory.tolist()),
                      margin=dict(l=5,r=30,t=55,b=40))
    fig.update_xaxes(range=[0,105])
    show_chart(fig, comparison=True, targets=bars.target.to_numpy())
    delta_on_time = int(system.on_time) - int(bars.on_time.sum())
    delta_total = int(system.total_events) - int(bars.total_events.sum())
    if delta_on_time or delta_total:
        st.caption("Pastaba. Policijos sistemos bendri skaičiai gali skirtis nuo apskričių VPK sumos, nes į įvykius reaguoja ir Policijos departamento padaliniai. Bendram rodikliui naudojami koordinatoriaus pateikti duomenys. "
                f"Skirtumas šį laikotarpį: laiku reaguota {delta_on_time:+d}, visi įvykiai {delta_total:+d}.")
    st.subheader(f"Istorinė dinamika – {territory}")
    trend = go.Figure()
    for y in sorted(segment.year.unique()):
        part = segment[(segment.year == y) & (segment.territory == territory)].sort_values("quarter")
        trend.add_trace(go.Scatter(
            x=part.quarter, y=part.value, mode="lines+markers", name=f"{y} m.",
            line=dict(color=year_color(int(y)), width=3),
            marker=dict(size=8), connectgaps=False,
            customdata=part[["on_time","total_events"]].to_numpy(),
            hovertemplate=f"<b>{y} m.</b><br>Iki ketvirčio: %{{x}}<br>Rodiklis: %{{y:.2f}} %<br>Laiku reaguota: %{{customdata[0]:,.0f}}<br>Visi įvykiai: %{{customdata[1]:,.0f}}<extra></extra>"
        ))
    for target in sorted(segment.target.unique()):
        trend.add_hline(y=float(target), line_color=RED, line_dash="dash", line_width=2,
                        annotation_text=f"Siektina reikšmė: {target:g} %", annotation_position="top left",
                        annotation_font_color=RED)
    trend.update_layout(template="plotly_white", height=480, hovermode="x unified",
                        xaxis=dict(title="Ketvirtis",tickmode="array",tickvals=[1,2,3,4],ticktext=list(QUARTERS.values()),range=[.8,4.2]),
                        yaxis=dict(title="Laiku reaguotų įvykių dalis (%)",ticksuffix=" %",autorange=True),
                        margin=dict(l=15,r=55,t=35,b=45),
                        legend=dict(title="Metai",orientation="v",x=1.02,y=1))
    show_chart(trend)
    with st.expander(TABLE_TITLE):
        table = period[["territory","on_time","total_events","value","target"]].sort_values("territory").rename(columns={"territory": "Teritorija / įstaiga", "on_time": "Laiku reaguota", "total_events": "Visi įvykiai", "value": "Rodiklis (%)", "target": "Siektina reikšmė (%)"})
        show_table(table)
        show_formula("A / B × 100", {
            "A": "atitinkamos kategorijos įvykių, į kuriuos reaguota per nustatytą laiką, skaičius",
            "B": "visų atitinkamos kategorijos įvykių skaičius",
        },
            notes="A kategorija: iki 12 min. mieste, 25 min. kitose teritorijose. B kategorija: iki 20 min. mieste, 40 min. kitose teritorijose.")

