from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from indicator_style import (show_territory_summary, COMPARISON_TITLE, show_chart, show_table, YEAR_COLORS, year_color, ORANGE, RED,
                             TABLE_TITLE, HISTORY_LABEL)

INDICATOR = "Policijos pareigūnų, atitinkančių fizinio pasirengimo ir papildomus reikalavimus, susijusius su fiziniais ir praktiniais gebėjimais eiti tam tikras pareigas, dalis"
CSV = Path(__file__).resolve().parent / "fizinio_pasirengimo_rodiklis.csv"
SYSTEM = "Policijos sistemos"
QUARTERS = {2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}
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

def comparison(part):
    bars = part[part["Įstaiga"] != SYSTEM].sort_values("Rodiklis")
    system = part[part["Įstaiga"] == SYSTEM]
    target = float(part["Siektina reikšmė"].iloc[0])
    fig = go.Figure(go.Bar(x=bars["Rodiklis"], y=bars["Įstaiga"], orientation="h",
        customdata=extras(bars),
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
    fig.update_layout(shapes=shapes, annotations=annotations, xaxis=dict(title="Rodiklio reikšmė (proc.)", range=[0,100], ticksuffix=" %"),
                      yaxis=dict(title="", categoryorder="array", categoryarray=bars["Įstaiga"].tolist()))
    return fig


def history(d, agency):
    trend = d[d["Įstaiga"] == agency].sort_values(["Metai","Ketvirtis"])
    fig = go.Figure()
    for year, part in trend.groupby("Metai"):
        fig.add_trace(go.Scatter(x=part["Ketvirtis"], y=part["Rodiklis"],
            mode="lines+markers", name=f"{year} m.", line=dict(color=year_color(year),width=3), marker=dict(size=8),
            connectgaps=False, customdata=extras(part),
            hovertemplate=f"<b>{year} m. – {agency}</b><br>" +
            "Rodiklis: %{y:.2f} %<br>Normatyvus išlaikė (A): %{customdata[0]}<br>Vertinami pareigūnai (B): %{customdata[1]}<br>Pareigūnų skaičius: %{customdata[2]}<br>Vaiko priežiūros atostogose: %{customdata[3]}<br>Siektina reikšmė: %{customdata[4]} %<extra></extra>"))
    for target, group in trend.groupby("Siektina reikšmė"):
        years = ", ".join(str(y) for y in sorted(group["Metai"].unique()))
        fig.add_hline(y=float(target), line_dash="dash", line_color=RED, line_width=2,
                      annotation_text=f"{years} m. planas: {target:g} %",
                      annotation_position="top left", annotation_font_color=RED)
    vals = pd.concat([trend["Rodiklis"],trend["Siektina reikšmė"]])
    fig.update_layout(xaxis=dict(title="Ataskaitinis ketvirtis (kaupiamasis laikotarpis)", tickmode="array",
                                 tickvals=list(QUARTERS), ticktext=list(QUARTERS.values()), range=[1.8,4.2]),
                      yaxis=dict(title="Rodiklio reikšmė (proc.)", ticksuffix=" %",
                                 range=[max(0,float(vals.min())-5),min(105,float(vals.max())+5)]))
    return fig


def render():
    try:
        stat=CSV.stat()
        d=load_data((stat.st_mtime_ns,stat.st_size))
    except Exception as exc:
        st.error(f"Nepavyko įkelti fizinio pasirengimo duomenų: {exc}")
        return
    cy, cq, c_territory = st.columns(3)
    with cy:
        year = st.selectbox("Metai", sorted(d["Metai"].unique(), reverse=True), key="fitness_year")
    with cq:
        quarters = sorted(d.loc[d["Metai"] == year, "Ketvirtis"].unique(), reverse=True)
        quarter = st.selectbox("Laikotarpio pabaiga", quarters, format_func=lambda q: QUARTERS[q], key=f"fitness_quarter_{year}")
    with c_territory:
        agencies = ([SYSTEM] if SYSTEM in set(d["Įstaiga"]) else []) + sorted(set(d["Įstaiga"]) - {SYSTEM})
        territory = st.selectbox(HISTORY_LABEL, agencies, key="fitness_territory")
    period = d[(d["Metai"] == year) & (d["Ketvirtis"] == quarter)]
    system = period[period["Įstaiga"] == SYSTEM]
    show_territory_summary(period, territory, territory_col="Įstaiga", value_col="Rodiklis",
                           plan_value=period["Siektina reikšmė"].iloc[0])
    st.subheader(COMPARISON_TITLE)
    show_chart(comparison(period), comparison=True, system=not system.empty)
    st.subheader(f"Istorinė dinamika – {territory}")
    show_chart(history(d, territory))
    with st.expander(TABLE_TITLE):
        table = period[["Įstaiga", "A", "B", "Rodiklis", "Siektina reikšmė", "Pareigūnų skaičius", "Vaiko priežiūros atostogose"]].rename(columns={
            "Įstaiga": "Teritorija / įstaiga", "A": "Normatyvus išlaikė", "B": "Vertinami pareigūnai",
            "Rodiklis": "Rodiklis (%)", "Siektina reikšmė": "Siektina reikšmė (%)"})
        show_table(table)
        st.caption("Šaltiniai: koordinatorių duomenys, PD ŽIV / LPM duomenys ir PD metinė ataskaita. Pirminės reikšmės ir patvirtinimo pagrindai išsaugoti CSV.")
        st.caption("Rodiklis = A / B × 100. A – pareigūnai, išlaikę visus kontrolinius normatyvus; B – vertinamos užimtos pareigybės, neįskaitant vaiko priežiūros atostogose esančių pareigūnų. Trūkstamos reikšmės nėra nuliai. Patvirtintų neatitikimų atveju rodoma perskaičiuota reikšmė, o pradinė išsaugota pradiniame CSV.")

