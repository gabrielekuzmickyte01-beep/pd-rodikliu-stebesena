from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from menu_options import sorted_agencies, quarter_end_month_label
from indicator_style import (show_territory_summary, COMPARISON_TITLE, show_chart, show_table, show_formula, YEAR_COLORS, year_color, ORANGE, RED,
                             TABLE_TITLE, HISTORY_LABEL)

INDICATOR = "Sulaikytų ir priverstinai nuvežtų bei užregistruotų PADIS transporto priemonių, kurių statusas PADIS yra „Saugoma sandėlyje“, dalis"
CSV = Path(__file__).resolve().parent / "padis_rodiklis.csv"
SYSTEM = "Policijos sistemos"
QUARTERS = {1:"I ketv.",2:"I–II ketv.",3:"I–III ketv.",4:"I–IV ketv."}
COUNTIES = [x+" aps. VPK" for x in ["Alytaus","Kauno","Klaipėdos","Marijampolės","Panevėžio","Šiaulių","Tauragės","Telšių","Utenos","Vilniaus"]]
REQUIRED = {"year","quarter","territory","registered","total","value","target","achievement"}

@st.cache_data(ttl=300)
def load_padis(version):
    d = pd.read_csv(CSV)
    if set(d.columns) != REQUIRED or d.empty or d.duplicated(["year","quarter","territory"]).any():
        raise ValueError("Neteisinga CSV struktūra arba dublikatai")
    if d[["year","quarter","registered","total","target"]].isna().any().any() or not d.quarter.isin(QUARTERS).all():
        raise ValueError("Trūksta pradinių duomenų arba netinkamas laikotarpis")
    if ((d.registered < 0) | (d.total < 0) | (d.registered > d.total) | (d.target <= 0) | (d.target > 100)).any():
        raise ValueError("Netinkami skaičiai arba planas")
    if not np.allclose(d.value,d.registered/d.total.replace(0,np.nan)*100,rtol=0,atol=.000001,equal_nan=True):
        raise ValueError("Rodiklis neatitinka formulės")
    if not np.allclose(d.achievement,d.value/d.target*100,rtol=0,atol=.000001,equal_nan=True):
        raise ValueError("Įvykdymas neatitinka formulės")
    for (year,q),g in d.groupby(["year","quarter"]):
        if set(g.territory) != set(COUNTIES+[SYSTEM]) or g.target.nunique()!=1:
            raise ValueError(f"Nepilni duomenys: {year}, {q} ketv.")
    return d

def render():
    try:
        stat=CSV.stat()
        d=load_padis((stat.st_mtime_ns,stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti PADIS duomenų: {exc}")
        return
    cy,cq, c_territory = st.columns(3)
    with cy:
        year=st.selectbox("Metai",sorted(d.year.unique(),reverse=True),key="padis_year")
    with cq:
        quarter=st.selectbox("Laikotarpio pabaiga",sorted(d.loc[d.year==year,"quarter"].unique(),reverse=True),format_func=quarter_end_month_label,key=f"padis_quarter_{year}")
    with c_territory:
        territory=st.selectbox(HISTORY_LABEL,sorted_agencies([SYSTEM]+COUNTIES, total=SYSTEM),key="padis_territory")
    period=d[(d.year==year)&(d.quarter==quarter)]
    system=period.loc[period.territory==SYSTEM].iloc[0]
    target=float(system.target)
    national=float(system.value)
    show_territory_summary(period, territory)
    st.subheader(COMPARISON_TITLE)
    bars=period[period.territory!=SYSTEM].sort_values("value", na_position="first")
    hover=("<b>%{y}</b><br>Rodiklio reikšmė: %{x:.2f} %<br>Tinkamai ir laiku perduota į PADIS: %{customdata[0]:.0f}<br>Iš viso nuvežta TP: %{customdata[1]:.0f}<br>Siektina reikšmė: %{customdata[2]:g} %<br>Įvykdymas nuo plano: %{customdata[3]:.2f} %<extra></extra>")
    fig=go.Figure(go.Bar(x=bars.value,y=bars.territory,orientation="h",customdata=bars[["registered","total","target","achievement"]].to_numpy(),hovertemplate=hover))
    for value,color,label,ypos in [(national,ORANGE,f"Policijos sistema: {national:.2f} %",1.14),(target,RED,f"Siektina reikšmė: {target:g} %",1.04)]:
        fig.add_vline(x=value,line_color=color,line_dash="dash",line_width=2)
        fig.add_annotation(x=value,y=ypos,xref="x",yref="paper",text=label,showarrow=False,xanchor="right",font_color=color)
    fig.update_layout(template="plotly_white",height=650,bargap=.18,showlegend=False,margin=dict(l=5,r=35,t=105,b=60),xaxis_title="Rodiklio reikšmė (proc.)",yaxis_title="")
    fig.update_xaxes(range=[0,105],dtick=10,ticksuffix=" %")
    show_chart(fig, comparison=True, targets=target)
    st.subheader(f"Istorinė dinamika – {territory}")
    trend=d[d.territory==territory].sort_values(["year","quarter"])
    chart=go.Figure()
    for i,(y,g) in enumerate(trend.groupby("year")):
        chart.add_trace(go.Scatter(x=g.quarter,y=g.value,mode="lines+markers",name=f"{y} m.",line=dict(width=3,color=year_color(y)),marker=dict(size=8),customdata=g[["registered","total","target","achievement"]].to_numpy(),hovertemplate=f"<b>{y} m.</b><br>Ketvirtis: %{{x}}<br>Rodiklis: %{{y:.2f}} %<br>Tinkamai perduota į PADIS: %{{customdata[0]:.0f}}<br>Iš viso nuvežta TP: %{{customdata[1]:.0f}}<br>Siektina reikšmė: %{{customdata[2]:g}} %<br>Įvykdymas nuo plano: %{{customdata[3]:.2f}} %<extra></extra>",connectgaps=False))
    for t, group in trend.groupby("target"):
        years = ", ".join(str(y) for y in sorted(group.year.unique()))
        chart.add_hline(y=t,line_color=RED,line_dash="dash",line_width=2,annotation_text=f"{years} m. siektina reikšmė: {t:g} %",annotation_position="top left",annotation_font_color=RED)
    low=max(0,min(trend.value.min(),trend.target.min())-3)
    chart.update_layout(template="plotly_white",height=500,legend_title="Metai",margin=dict(l=10,r=30,t=45,b=65),xaxis=dict(title="Ataskaitinis ketvirtis (kaupiamasis rodiklis)",tickmode="array",tickvals=list(QUARTERS),ticktext=list(QUARTERS.values()),range=[.8,4.2]),yaxis=dict(title="Rodiklio reikšmė (proc.)",ticksuffix=" %",range=[low,102]))
    show_chart(chart)
    with st.expander(TABLE_TITLE):
        table=period[["territory","registered","total","value","target","achievement"]].rename(columns={"territory":"Teritorija / įstaiga","registered":"Tinkamai ir laiku perduota į PADIS","total":"Iš viso nuvežta TP","value":"Rodiklis (%)","target":"Siektina reikšmė (%)","achievement":"Įvykdymas nuo plano (%)"})
        show_table(table)
        show_formula("A / B × 100", {
            "A": "tinkamai ir laiku į PADIS perduotų transporto priemonių skaičius",
            "B": "visų sulaikytų ir priverstinai nuvežtų transporto priemonių skaičius",
        },
            notes="Duomenys kaupiami nuo metų pradžios.")
        sums=period[period.territory!=SYSTEM][["registered","total"]].sum()
        if system.registered!=sums.registered or system.total!=sums.total:
            st.caption("Policijos sistemos skaičiai nesutampa su apskričių VPK sumomis.")

