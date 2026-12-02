from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

INDICATOR = "Sulaikytų ir priverstinai nuvežtų bei užregistruotų PADIS transporto priemonių, kurių statusas PADIS yra „Saugoma sandėlyje“, dalis"
CSV = Path(__file__).resolve().parent / "padis_rodiklis.csv"
SYSTEM = "Policijos sistemos"
QUARTERS = {1:"I ketv.",2:"I–II ketv.",3:"I–III ketv.",4:"I–IV ketv."}
COUNTIES = [x+" aps. VPK" for x in ["Alytaus","Kauno","Klaipėdos","Marijampolės","Panevėžio","Šiaulių","Tauragės","Telšių","Utenos","Vilniaus"]]
ORANGE = "#D88C35"
RED = "#C43D3D"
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
    st.subheader(INDICATOR)
    cy,cq=st.columns(2)
    with cy:
        year=st.selectbox("Metai",sorted(d.year.unique(),reverse=True),key="padis_year")
    with cq:
        quarter=st.selectbox("Ketvirtis",sorted(d.loc[d.year==year,"quarter"].unique(),reverse=True),format_func=lambda q:QUARTERS[q],key=f"padis_quarter_{year}")
    period=d[(d.year==year)&(d.quarter==quarter)]
    system=period.loc[period.territory==SYSTEM].iloc[0]
    target=float(system.target)
    national=float(system.value)
    m1,m2,m3=st.columns(3)
    m1.metric("Policijos sistemos rodiklis",f"{national:.2f} %")
    m2.metric("Siektina reikšmė",f"{target:g} %")
    m3.metric("Įvykdymas nuo plano",f"{system.achievement:.2f} %")
    st.subheader("Apskričių VPK palyginimas")
    bars=period[period.territory!=SYSTEM].sort_values("value")
    colors=px.colors.sample_colorscale(["#D8EDE2","#8CC8A7","#49A078","#146C46"],np.linspace(.15,1,len(bars)))
    hover=("<b>%{y}</b><br>Rodiklio reikšmė: %{x:.2f} %<br>Tinkamai ir laiku perduota į PADIS: %{customdata[0]:.0f}<br>Iš viso nuvežta TP: %{customdata[1]:.0f}<br>Siektina reikšmė: %{customdata[2]:g} %<br>Įvykdymas nuo plano: %{customdata[3]:.2f} %<extra></extra>")
    fig=go.Figure(go.Bar(x=bars.value,y=bars.territory,orientation="h",marker_color=colors,customdata=bars[["registered","total","target","achievement"]].to_numpy(),hovertemplate=hover))
    for value,color,label,ypos in [(national,ORANGE,f"Policijos sistema: {national:.2f} %",1.14),(target,RED,f"Siektina reikšmė: {target:g} %",1.04)]:
        fig.add_vline(x=value,line_color=color,line_dash="dash",line_width=2)
        fig.add_annotation(x=value,y=ypos,xref="x",yref="paper",text=label,showarrow=False,xanchor="right",font_color=color)
    fig.update_layout(template="plotly_white",height=650,bargap=.18,showlegend=False,margin=dict(l=5,r=35,t=105,b=60),xaxis_title="Rodiklio reikšmė (proc.)",yaxis_title="")
    fig.update_xaxes(range=[0,105],dtick=10,ticksuffix=" %")
    st.plotly_chart(fig,use_container_width=True,theme=None,config={"displaylogo":False})
    st.subheader("Istorinė rodiklio dinamika")
    territory=st.selectbox("Teritorija / įstaiga",[SYSTEM]+COUNTIES,key="padis_territory")
    trend=d[d.territory==territory].sort_values(["year","quarter"])
    chart=go.Figure()
    for i,(y,g) in enumerate(trend.groupby("year")):
        chart.add_trace(go.Scatter(x=g.quarter,y=g.value,mode="lines+markers",name=f"{y} m.",line=dict(width=3,color={2025:"#636EFA",2026:"#159D82"}.get(y,px.colors.qualitative.Plotly[i%10])),marker=dict(size=8),customdata=g[["registered","total","target","achievement"]].to_numpy(),hovertemplate=f"<b>{y} m.</b><br>Ketvirtis: %{{x}}<br>Rodiklis: %{{y:.2f}} %<br>Tinkamai perduota į PADIS: %{{customdata[0]:.0f}}<br>Iš viso nuvežta TP: %{{customdata[1]:.0f}}<br>Siektina reikšmė: %{{customdata[2]:g}} %<br>Įvykdymas nuo plano: %{{customdata[3]:.2f}} %<extra></extra>",connectgaps=False))
        for t in g.target.unique():
            chart.add_hline(y=t,line_color=RED,line_dash="dash",line_width=1.5,annotation_text=f"{y} m. siektina reikšmė: {t:g} %",annotation_position="top left",annotation_font_color=RED)
    low=max(0,min(trend.value.min(),trend.target.min())-3)
    chart.update_layout(template="plotly_white",height=500,legend_title="Metai",margin=dict(l=10,r=30,t=45,b=65),xaxis=dict(title="Ataskaitinis ketvirtis (kaupiamasis rodiklis)",tickmode="array",tickvals=list(QUARTERS),ticktext=list(QUARTERS.values()),range=[.8,4.2]),yaxis=dict(title="Rodiklio reikšmė (proc.)",ticksuffix=" %",range=[low,102]))
    st.plotly_chart(chart,use_container_width=True,theme=None,config={"displaylogo":False})
    with st.expander("Peržiūrėti duomenis ir skaičiavimo metodiką"):
        table=period[["territory","registered","total","value","target","achievement"]].rename(columns={"territory":"Policijos įstaiga","registered":"Tinkamai ir laiku perduota į PADIS","total":"Iš viso nuvežta TP","value":"Rodiklis (%)","target":"Siektina reikšmė (%)","achievement":"Įvykdymas nuo plano (%)"})
        st.dataframe(table.round(2),hide_index=True,use_container_width=True)
        st.caption("Rodiklis = tinkamai ir laiku į PADIS perduotų transporto priemonių skaičius / visų sulaikytų ir priverstinai nuvežtų transporto priemonių skaičius × 100. Duomenys kaupiami nuo metų pradžios. Šaltinis: PADIS, koordinatorių ataskaitos ir monitoringas.")
        sums=period[period.territory!=SYSTEM][["registered","total"]].sum()
        if system.registered!=sums.registered or system.total!=sums.total:
            st.caption("Policijos sistemos reikšmė pateikta pagal koordinatorių duomenis; apskričių sumos nuo jos skiriasi.")
