from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

INDICATOR = "Aps. VPK prižiūrimų savivaldybių teritorijų, kuriose mobiliųjų greičio matuoklių PoliScan FM1 faktinis kontrolės laikas proporcingas registruotų eismo įvykių pasiskirstymui, dalis"
CSV = Path(__file__).resolve().parent / "fm1_rodiklis.csv"
SYSTEM = "Policijos sistemos"
QUARTERS = {1:"I ketv.",2:"I–II ketv.",3:"I–III ketv.",4:"I–IV ketv."}
COUNTIES = [x+" aps. VPK" for x in ["Alytaus","Kauno","Klaipėdos","Marijampolės","Panevėžio","Šiaulių","Tauragės","Telšių","Utenos","Vilniaus"]]
ORANGE = "#D88C35"
RED = "#C43D3D"
REQUIRED = {"year","quarter","territory","compliant","total","value","target","achievement"}

@st.cache_data(ttl=300)
def load_fm1(version):
    d = pd.read_csv(CSV)
    if set(d.columns) != REQUIRED or d.empty or d.duplicated(["year","quarter","territory"]).any():
        raise ValueError("Neteisinga CSV struktūra arba dublikatai")
    if d[["year","quarter","compliant","total","target"]].isna().any().any() or not d.quarter.isin(QUARTERS).all():
        raise ValueError("Trūksta pradinių duomenų arba netinkamas laikotarpis")
    if ((d.compliant < 0) | (d.total <= 0) | (d.compliant > d.total) | (d.target <= 0) | (d.target > 100)).any():
        raise ValueError("Netinkami skaičiai arba planas")
    if not np.allclose(d.value,d.compliant/d.total.replace(0,np.nan)*100,rtol=0,atol=.000001,equal_nan=True):
        raise ValueError("Rodiklis neatitinka formulės")
    if not np.allclose(d.achievement,d.value/d.target*100,rtol=0,atol=.000001,equal_nan=True):
        raise ValueError("Įvykdymas neatitinka formulės")
    for (year,q),g in d.groupby(["year","quarter"]):
        if set(g.territory) != set(COUNTIES+[SYSTEM]) or g.target.nunique()!=1:
            raise ValueError(f"Nepilni duomenys: {year}, {q} ketv.")
        system=g.loc[g.territory==SYSTEM].iloc[0]
        counties=g.loc[g.territory!=SYSTEM]
        if system.total!=60 or system.compliant!=counties.compliant.sum() or system.total!=counties.total.sum():
            raise ValueError(f"Policijos sistemos sumos nesutampa: {year}, {q} ketv.")
    if ((d.compliant % 1 != 0) | (d.total % 1 != 0)).any() or not (d.target==100).all():
        raise ValueError("Netinkamas savivaldybių skaičius arba siektina reikšmė")
    return d

def render():
    try:
        stat=CSV.stat()
        d=load_fm1((stat.st_mtime_ns,stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti FM1 duomenų: {exc}")
        return
    st.subheader(INDICATOR)
    cy,cq=st.columns(2)
    with cy:
        year=st.selectbox("Metai",sorted(d.year.unique(),reverse=True),key="fm1_year")
    with cq:
        quarter=st.selectbox("Ketvirtis",sorted(d.loc[d.year==year,"quarter"].unique(),reverse=True),format_func=lambda q:QUARTERS[q],key=f"fm1_quarter_{year}")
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
    low,high=bars.value.min(),bars.value.max()
    positions=[.85]*len(bars) if low==high else (.15+.85*(bars.value-low)/(high-low)).tolist()
    colors=px.colors.sample_colorscale(["#D8EDE2","#8CC8A7","#49A078","#146C46"],positions)
    hover=("<b>%{y}</b><br>Rodiklio reikšmė: %{x:.2f} %<br>Kriterijų atitiko savivaldybių: %{customdata[0]:.0f}<br>Iš viso savivaldybių: %{customdata[1]:.0f}<br>Siektina reikšmė: %{customdata[2]:g} %<br>Įvykdymas nuo plano: %{customdata[3]:.2f} %<extra></extra>")
    fig=go.Figure(go.Bar(x=bars.value,y=bars.territory,orientation="h",marker_color=colors,customdata=bars[["compliant","total","target","achievement"]].to_numpy(),hovertemplate=hover))
    for value,color,label,ypos in [(national,ORANGE,f"Policijos sistema: {national:.2f} %",1.14),(target,RED,f"Siektina reikšmė: {target:g} %",1.04)]:
        fig.add_vline(x=value,line_color=color,line_dash="dash",line_width=2)
        fig.add_annotation(x=value,y=ypos,xref="x",yref="paper",text=label,showarrow=False,xanchor="right",font_color=color)
    fig.update_layout(template="plotly_white",height=650,bargap=.18,showlegend=False,margin=dict(l=5,r=35,t=105,b=60),xaxis_title="Rodiklio reikšmė (proc.)",yaxis_title="")
    fig.update_xaxes(range=[0,105],dtick=10,ticksuffix=" %")
    st.plotly_chart(fig,use_container_width=True,theme=None,config={"displaylogo":False})
    st.subheader("Istorinė rodiklio dinamika")
    territory=st.selectbox("Teritorija / įstaiga",[SYSTEM]+COUNTIES,key="fm1_territory")
    trend=d[d.territory==territory].sort_values(["year","quarter"])
    chart=go.Figure()
    for i,(y,g) in enumerate(trend.groupby("year")):
        chart.add_trace(go.Scatter(x=g.quarter,y=g.value,mode="lines+markers",name=f"{y} m.",line=dict(width=3,color={2024:"#5772CF",2025:"#DB684B",2026:"#159D82"}.get(y,px.colors.qualitative.Plotly[i%10])),marker=dict(size=8),customdata=g[["compliant","total","target","achievement"]].to_numpy(),hovertemplate=f"<b>{y} m.</b><br>Ketvirtis: %{{x}}<br>Rodiklis: %{{y:.2f}} %<br>Kriterijų atitiko savivaldybių: %{{customdata[0]:.0f}}<br>Iš viso savivaldybių: %{{customdata[1]:.0f}}<br>Siektina reikšmė: %{{customdata[2]:g}} %<br>Įvykdymas nuo plano: %{{customdata[3]:.2f}} %<extra></extra>",connectgaps=False))
    for t in trend.target.unique():
        chart.add_hline(y=t,line_color=RED,line_dash="dash",line_width=2,annotation_text=f"Siektina reikšmė: {t:g} %",annotation_position="top left",annotation_font_color=RED)
    low=max(0,min(trend.value.min(),trend.target.min())-3)
    chart.update_layout(template="plotly_white",height=500,legend_title="Metai",margin=dict(l=10,r=30,t=45,b=65),xaxis=dict(title="Ataskaitinis ketvirtis (kaupiamasis rodiklis)",tickmode="array",tickvals=list(QUARTERS),ticktext=list(QUARTERS.values()),range=[.8,4.2]),yaxis=dict(title="Rodiklio reikšmė (proc.)",ticksuffix=" %",range=[low,102]))
    st.plotly_chart(chart,use_container_width=True,theme=None,config={"displaylogo":False})
    with st.expander("Peržiūrėti duomenis ir skaičiavimo metodiką"):
        table=period[["territory","compliant","total","value","target","achievement"]].rename(columns={"territory":"Policijos įstaiga","compliant":"Kriterijų atitiko savivaldybių","total":"Iš viso savivaldybių","value":"Rodiklis (%)","target":"Siektina reikšmė (%)","achievement":"Įvykdymas nuo plano (%)"})
        st.dataframe(table.round(2),hide_index=True,use_container_width=True)
        st.caption("Rodiklis = savivaldybių, kuriose faktinio kontrolės laiko nuokrypis nuo proporcingai eismo įvykiams apskaičiuoto kontrolės laiko yra didesnis nei −30 %, skaičius / visų prižiūrimų savivaldybių skaičius × 100. Policijos sistemos rodiklis skaičiuojamas pagal savivaldybių skaičių, ne pagal apskričių procentų vidurkį. Duomenys kaupiami nuo metų pradžios.")
