from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

INDICATOR = "Policijos pareigūnų, atitinkančių fizinio pasirengimo ir papildomus reikalavimus, susijusius su fiziniais ir praktiniais gebėjimais eiti tam tikras pareigas, dalis"
CSV = Path(__file__).resolve().parent / "fizinio_pasirengimo_rodiklis.csv"
SYSTEM = "Policijos sistemos"
QUARTERS = {2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}
COLORS = {2024: "#5772CF", 2025: "#DB684B", 2026: "#1D9575"}
ORANGE, RED = "#E17B35", "#D64545"
APPROVED = {
    (2025, 4, "LKPB"): (382, 425, 90.1),
    (2025, 4, "Vilniaus aps. VPK"): (1268, 1588, 79.7),
    (2025, 3, "Šiaulių aps. VPK"): (461, 540, 85.3),
    (2025, 3, "Tauragės aps. VPK"): (189, 227, 83.2),
    (2025, 3, "Vilniaus aps. VPK"): (1213, 1568, 77.3),
    (2025, 3, "Utenos aps. VPK"): (294, 355, 82.9),
    (2025, 3, SYSTEM): (5755, 6939, 83.0),
    (2026, 3, "PD prie VRM"): (311, 421, 73.7),
    (2026, 3, "LKPB"): (322, 406, 79.5),
    (2026, 2, "Kauno aps. VPK"): (888, 1105, 80.3),
}

# 2026-12-07 rankiniu būdu patvirtintas atnaujintos metinės ataskaitos
# Tauragės B (222), monitoringe paliekant pirminį B (221).
APPROVED_MONITOR = {
    (2025, 4, "Tauragės aps. VPK"): (197, 222, 197, 221),
}

def validate(d):
    required = {"Metai", "Ketvirtis", "Įstaiga", "A", "B", "Rodiklis",
                "Siektina reikšmė", "Patikra", "Šaltinis", "Pareigūnų skaičius",
                "Vaiko priežiūros atostogose", "Koordinatoriaus reikšmė",
                "Monitoringo reikšmė", "Monitoringo A", "Monitoringo B",
                "Patvirtinimo pagrindas"}
    if not required.issubset(d.columns) or d.empty:
        raise ValueError("Trūksta CSV stulpelių arba duomenų.")
    if d.duplicated(["Metai", "Ketvirtis", "Įstaiga"]).any():
        raise ValueError("Rasti pasikartojantys įrašai.")
    if d[["Metai", "Ketvirtis", "Įstaiga", "A", "B", "Rodiklis", "Siektina reikšmė"]].isna().any().any():
        raise ValueError("Trūksta skaičiavimo duomenų.")
    if not d["Ketvirtis"].isin(QUARTERS).all():
        raise ValueError("Netinkamas laikotarpis.")
    a, b = d["A"], d["B"]
    calc = a / b * 100
    if ((a < 0) | (b <= 0) | (a > b) | (a % 1 != 0) | (b % 1 != 0)).any() or not np.isfinite(calc).all():
        raise ValueError("Netinkamos A arba B reikšmės.")
    if not np.allclose(calc, d["Rodiklis"], atol=.005001, rtol=0):
        raise ValueError("Rodiklis neatitinka formulės.")
    if not d["Patikra"].isin(["Sutampa", "Patvirtinta rankiniu būdu"]).all():
        raise ValueError("Yra nepatvirtintų klaidų.")
    for i, row in d.iterrows():
        key = (int(row["Metai"]), int(row["Ketvirtis"]), row["Įstaiga"])
        coord = row["Koordinatoriaus reikšmė"]
        if pd.notna(coord) and abs(calc.loc[i] - coord) > .050001:
            if APPROVED.get(key) != (row["A"], row["B"], coord) or row["Patikra"] != "Patvirtinta rankiniu būdu":
                raise ValueError(f"Nepatvirtintas koordinatorių neatitikimas: {key}")
        monitor_value = row["Monitoringo reikšmė"]
        monitor_a = row["Monitoringo A"]
        monitor_b = row["Monitoringo B"]
        monitor_approved = (
            APPROVED_MONITOR.get(key) == (row["A"], row["B"], monitor_a, monitor_b)
            and row["Patikra"] == "Patvirtinta rankiniu būdu"
            and pd.notna(monitor_value)
            and abs(monitor_value - monitor_a / monitor_b * 100) < 0.000001
        )
        if pd.notna(monitor_value) and abs(calc.loc[i] - monitor_value) > .050001:
            if not monitor_approved:
                raise ValueError(f"Monitoringo neatitikimas: {key}")
        for original, monitor in [("A", "Monitoringo A"), ("B", "Monitoringo B")]:
            if pd.notna(row[monitor]) and row[original] != row[monitor]:
                if not monitor_approved:
                    raise ValueError(f"Monitoringo {original} neatitikimas: {key}")
        if pd.notna(row["Pareigūnų skaičius"]) and pd.notna(row["Vaiko priežiūros atostogose"]):
            if row["Pareigūnų skaičius"] - row["Vaiko priežiūros atostogose"] != row["B"]:
                raise ValueError(f"Netinkamas B: {key}")
    for (year, quarter), group in d.groupby(["Metai", "Ketvirtis"]):
        if group["Siektina reikšmė"].nunique() != 1:
            raise ValueError(f"Nesutampa plano reikšmės: {year}, {quarter}")
        if len(group) == 14:
            system = group[group["Įstaiga"] == SYSTEM]
            if len(system) != 1:
                raise ValueError("Nėra bendro Policijos sistemos įrašo.")
            units = group[group["Įstaiga"] != SYSTEM]
            for col in ["A", "B", "Pareigūnų skaičius", "Vaiko priežiūros atostogose"]:
                if group[col].notna().all() and units[col].sum() != system.iloc[0][col]:
                    raise ValueError(f"Nesutampa sistemos suma: {year}, {quarter}, {col}")
    return d

@st.cache_data(ttl=300)
def load_data(version):
    return validate(pd.read_csv(CSV))

def fmt(v):
    return "Duomenų nėra" if pd.isna(v) else f"{v:g}"

def extras(d):
    return [[fmt(v) for v in row] for row in d[["A", "B", "Pareigūnų skaičius",
            "Vaiko priežiūros atostogose", "Siektina reikšmė"]].to_numpy()]

def reference(x, color, label, y):
    return (
        dict(type="line", xref="x", yref="paper", x0=x, x1=x, y0=0, y1=1,
             line=dict(color=color, dash="dash", width=2)),
        dict(x=x, y=y, xref="x", yref="paper", text=label, showarrow=False,
             xanchor="right", font=dict(color=color))
    )

def comparison(d):
    fig = go.Figure()
    periods = sorted({(int(y), int(q)) for y, q in zip(d["Metai"], d["Ketvirtis"])}, reverse=True)
    years = sorted({y for y, q in periods}, reverse=True)
    settings = {}
    for year, quarter in periods:
        part = d[(d["Metai"] == year) & (d["Ketvirtis"] == quarter)]
        bars = part[part["Įstaiga"] != SYSTEM].sort_values("Rodiklis")
        system = part[part["Įstaiga"] == SYSTEM]
        target = float(part["Siektina reikšmė"].iloc[0])
        fig.add_trace(go.Bar(x=bars["Rodiklis"].tolist(), y=bars["Įstaiga"].tolist(),
            orientation="h", visible=False, marker=dict(color=bars["Rodiklis"].tolist(),
            colorscale="Greens", showscale=False), customdata=extras(bars),
            hovertemplate="<b>%{y}</b><br>Rodiklis: %{x:.2f} %<br>Normatyvus išlaikė (A): %{customdata[0]}<br>Vertinami pareigūnai (B): %{customdata[1]}<br>Pareigūnų skaičius: %{customdata[2]}<br>Vaiko priežiūros atostogose: %{customdata[3]}<br>Siektina reikšmė: %{customdata[4]} %<extra></extra>"))
        shapes, annotations = [], []
        if not system.empty:
            value = float(system["Rodiklis"].iloc[0])
            shape, annotation = reference(value, ORANGE, f"Policijos sistema: {value:.2f} %", 1.14)
            shapes.append(shape); annotations.append(annotation)
        else:
            annotations.append(dict(x=0, y=1.14, xref="paper", yref="paper",
                                    xanchor="left", text="Policijos sistemos duomenų nėra", showarrow=False))
        shape, annotation = reference(target, RED, f"Siektina reikšmė: {target:g} %", 1.04)
        shapes.append(shape); annotations.append(annotation)
        settings[(year, quarter)] = dict(shapes=shapes, annotations=annotations,
                                         **{"yaxis.categoryorder": "array", "yaxis.categoryarray": bars["Įstaiga"].tolist()})
    def args(year, quarter):
        return [dict(visible=[p == (year, quarter) for p in periods]), settings[(year, quarter)].copy()]
    year_buttons = []
    for year in years:
        quarters = [q for y, q in periods if y == year]
        update = args(year, max(quarters))
        for i, y in enumerate(years):
            update[1][f"updatemenus[{i+1}].visible"] = bool(y == year)
            update[1][f"updatemenus[{i+1}].active"] = 0
        year_buttons.append(dict(label=f"{year} m.", method="update", args=update))
    menus = [dict(buttons=year_buttons, x=0, y=1.27, xanchor="left", active=0, direction="down")]
    for year in years:
        menus.append(dict(buttons=[dict(label=QUARTERS[q], method="update", args=args(year,q))
                                    for y,q in periods if y==year],
                          x=.22, y=1.27, xanchor="left", direction="down", active=0,
                          visible=bool(year==years[0])))
    first = periods[0]
    fig.data[0].visible = True
    fig.update_layout(template="plotly_white", height=700, bargap=.18, showlegend=False,
                      margin=dict(l=15,r=45,t=160,b=50), updatemenus=menus,
                      shapes=settings[first]["shapes"], annotations=settings[first]["annotations"],
                      xaxis=dict(title="Rodiklio reikšmė (proc.)", range=[0,100], ticksuffix=" %"),
                      yaxis=dict(title="", categoryorder="array", categoryarray=settings[first]["yaxis.categoryarray"]))
    return fig

def history(d):
    fig = go.Figure()
    agencies = [SYSTEM] + sorted(set(d["Įstaiga"]) - {SYSTEM}) if SYSTEM in set(d["Įstaiga"]) else sorted(set(d["Įstaiga"]))
    owners, settings = [], {}
    for agency in agencies:
        trend = d[d["Įstaiga"] == agency].sort_values(["Metai","Ketvirtis"])
        for year, part in trend.groupby("Metai"):
            year = int(year)
            fig.add_trace(go.Scatter(x=part["Ketvirtis"].tolist(), y=part["Rodiklis"].tolist(),
                mode="lines+markers", name=f"{year} m.", visible=bool(agency==agencies[0]),
                line=dict(color=COLORS.get(year,"#9467BD"),width=3), marker=dict(size=10),
                connectgaps=False, customdata=extras(part),
                hovertemplate=f"<b>{year} m. – {agency}</b><br>" +
                "Rodiklis: %{y:.2f} %<br>Normatyvus išlaikė (A): %{customdata[0]}<br>Vertinami pareigūnai (B): %{customdata[1]}<br>Pareigūnų skaičius: %{customdata[2]}<br>Vaiko priežiūros atostogose: %{customdata[3]}<br>Siektina reikšmė: %{customdata[4]} %<extra></extra>"))
            owners.append(agency)
        ref = go.Figure()
        for target, group in trend.groupby("Siektina reikšmė"):
            years = sorted({int(y) for y in group["Metai"]})
            label = ", ".join(str(y) for y in years)
            if len(years)>1 and years == list(range(years[0],years[-1]+1)):
                label = f"{years[0]}–{years[-1]}"
            ref.add_hline(y=float(target), line_dash="dash", line_color=RED, line_width=1.5,
                          annotation_text=f"{label} m. planas: {target:g} %",
                          annotation_position="bottom left" if len(years)==1 else "top right",
                          annotation_font_color=RED)
        vals = pd.concat([trend["Rodiklis"],trend["Siektina reikšmė"]])
        settings[agency] = {"title.text":f"Istorinė dinamika – {agency}",
                            "yaxis.range":[max(0,float(vals.min())-5),min(105,float(vals.max())+5)],
                            "shapes":[s.to_plotly_json() for s in ref.layout.shapes],
                            "annotations":[a.to_plotly_json() for a in ref.layout.annotations]}
    buttons = [dict(label=agency, method="update", args=[dict(visible=[owner==agency for owner in owners]),settings[agency]])
               for agency in agencies]
    initial=settings[agencies[0]]
    fig.update_layout(title=initial["title.text"], template="plotly_white", height=550,
                      xaxis=dict(title="Ataskaitinis laikotarpis", tickmode="array",tickvals=list(QUARTERS),
                                 ticktext=list(QUARTERS.values()),range=[1.8,4.2]),
                      yaxis=dict(title="Rodiklio reikšmė (proc.)",ticksuffix=" %",range=initial["yaxis.range"]),
                      shapes=initial["shapes"],annotations=initial["annotations"],
                      updatemenus=[dict(buttons=buttons,direction="down",x=0,y=1.23,xanchor="left",active=0)],
                      legend=dict(orientation="v",x=1.02,y=1),margin=dict(l=60,r=40,t=145,b=60),hovermode="x unified")
    return fig

def render():
    try:
        stat=CSV.stat()
        d=load_data((stat.st_mtime_ns,stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti fizinio pasirengimo duomenų: {exc}")
        return
    st.subheader(INDICATOR)
    st.caption("Rankiniu būdu atnaujinami kaupiamieji duomenys. Šaltiniai: koordinatorių duomenys, PD ŽIV / LPM duomenys ir PD metinė ataskaita.")
    st.subheader("Apskričių VPK, LKPB, LPM ir PD prie VRM palyginimas")
    st.plotly_chart(comparison(d),width="stretch",theme=None,config={"displaylogo":False})
    st.caption("Oranžinis punktyras – Policijos sistemos rezultatas; raudonas – siektina reikšmė. 2024 m. bendro sistemos rodiklio nėra.")
    st.plotly_chart(history(d),width="stretch",theme=None,config={"displaylogo":False})
    with st.expander("Visų laikotarpių duomenys ir skaičiavimo metodika"):
        st.dataframe(d.round(2),hide_index=True,width="stretch")
        st.download_button("Atsisiųsti visus duomenis (CSV)",data=CSV.read_bytes(),file_name=CSV.name,mime="text/csv")
        st.caption("Rodiklis = A / B × 100. A – pareigūnai, išlaikę visus kontrolinius normatyvus; B – vertinamos užimtos pareigybės, neįskaitant vaiko priežiūros atostogose esančių pareigūnų. Trūkstamos reikšmės nėra nuliai. Patvirtintų neatitikimų atveju rodoma perskaičiuota reikšmė, o pradinė išsaugota lentelėje.")
