from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from manual_status import status_text as manual_status_text
from indicator_style import (show_chart, show_table, YEAR_COLORS, year_color, ORANGE, RED,
                             TABLE_TITLE, HISTORY_LABEL, territory_label)

from ird_plans import target, comparison_plan, history_plan, plan_caption

st.set_page_config(page_title="Policijos veiklos rodiklių stebėsena", page_icon="📊", layout="wide")

MONTHS = {1: "Sausis", 2: "Vasaris", 3: "Kovas", 4: "Balandis", 5: "Gegužė", 6: "Birželis", 7: "Liepa", 8: "Rugpjūtis", 9: "Rugsėjis", 10: "Spalis", 11: "Lapkritis", 12: "Gruodis"}
GREEN = "#287b59"

@st.cache_data(ttl=300)
def load_data(file_version):
    # Talpyklos raktas priklauso nuo CSV versijos; neatiduodame senų duomenų.
    path = Path(__file__).resolve().parent / "pd_rodikliai.csv"
    data = pd.read_csv(path)
    required = {"indicator", "territory", "year", "month", "value", "unit", "registered", "investigated", "remaining", "change_days", "case_count"}
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"CSV trūksta stulpelių: {', '.join(sorted(missing))}")
    if data.duplicated(["indicator", "territory", "year", "month"]).any():
        raise ValueError("Duomenyse rasti pasikartojantys įrašai.")
    return data

try:
    csv_path = Path(__file__).resolve().parent / "pd_rodikliai.csv"
    csv_stat = csv_path.stat()
    df = load_data((csv_stat.st_mtime_ns, csv_stat.st_size))
except Exception as exc:
    st.error(f"Nepavyko įkelti duomenų: {exc}")
    st.stop()

st.title("Policijos veiklos rodiklių stebėsena")
st.caption("IRD ir rodiklių koordinatorių duomenys · bandomoji versija")
st.info("Duomenys kaupiamieji: pasirinkus laikotarpio pabaigą, rodomi rezultatai nuo metų pradžios. Istorinėje dinamikoje rodomi visi turimi laikotarpiai.", icon="ℹ️")

from drugs_ui import INDICATOR as DRUGS_INDICATOR, render as render_drugs
from drugs_3y_ui import INDICATOR as DRUGS_3Y_INDICATOR, render as render_drugs_3y
from assets_3y_ui import INDICATOR as ASSETS_3Y_INDICATOR, render as render_assets_3y
from reagavimas_ui import INDICATORS as RESPONSE_INDICATORS, render as render_response
from atleidimai_ui import INDICATOR as DISMISSALS_INDICATOR, render as render_dismissals

from neblaivus_ui import INDICATOR as NEBLAIVUS_INDICATOR, render as render_neblaivus
from padis_ui import INDICATOR as PADIS_INDICATOR, render as render_padis
from fm1_ui import INDICATOR as FM1_INDICATOR, render as render_fm1
from fizinio_pasirengimo_ui import INDICATOR as FITNESS_INDICATOR, render as render_fitness
from prioritetiniai_ket_ui import INDICATOR as KET_INDICATOR, render as render_ket
from bodycam_ui import INDICATOR as BODYCAM_INDICATOR, render as render_bodycam

indicators = df["indicator"].drop_duplicates().tolist() + [DRUGS_INDICATOR, DRUGS_3Y_INDICATOR, ASSETS_3Y_INDICATOR] + list(RESPONSE_INDICATORS.values()) + [DISMISSALS_INDICATOR, NEBLAIVUS_INDICATOR, PADIS_INDICATOR, FM1_INDICATOR, FITNESS_INDICATOR, KET_INDICATOR, BODYCAM_INDICATOR]
indicator = st.selectbox("Stebimas rodiklis", indicators, index=indicators.index("Policijos ištirtų sunkių ir labai sunkių nusikaltimų dalis") if "Policijos ištirtų sunkių ir labai sunkių nusikaltimų dalis" in indicators else 0)

# IRD status is tied to the exact CSV bytes; never infer update times from file mtime.
def show_ird_status(dataset, selected_indicator):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    import hashlib
    import json
    root = Path(__file__).resolve().parent
    status_path = root / "ird_status" / (Path(dataset).stem + ".json")
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
        digest = hashlib.sha256((root / dataset).read_bytes()).hexdigest()
        if status["sha256"] != digest or status["dataset"] != dataset:
            raise ValueError("CSV versija neatitinka būsenos įrašo")
        entry = status["indicators"].get(selected_indicator, status["indicators"].get(dataset))
        if entry is None:
            raise ValueError("Nėra rodiklio būsenos")
        def format_date(value):
            if not value:
                return "data nežinoma"
            return datetime.fromisoformat(value).astimezone(ZoneInfo("Europe/Vilnius")).strftime("%Y-%m-%d %H:%M")
        st.caption(
            f"Naujausias turimas laikotarpis: {entry['latest_period']} · "
            f"Paskutinis sėkmingas atnaujinimo programos paleidimas: {format_date(status['last_successful_run_utc'])} · "
            f"Paskutinis duomenų atnaujinimas: {format_date(entry['last_data_change_utc'])}"
        )
    except (OSError, ValueError, KeyError, TypeError):
        st.caption("Automatinio atnaujinimo būsena šiai duomenų versijai dar neužregistruota.")

ird_datasets = {
    **{name: "pd_rodikliai.csv" for name in df["indicator"].drop_duplicates()},
    DRUGS_INDICATOR: "narkotiku_rodiklis.csv",
    DRUGS_3Y_INDICATOR: "narkotiku_3_metu_istyrimas.csv",
    ASSETS_3Y_INDICATOR: "turto_3_metu_istyrimas.csv",
}
manual_datasets = {
    **{name: ("reagavimas_ab.csv", category) for category, name in RESPONSE_INDICATORS.items()},
    DISMISSALS_INDICATOR: ("atleistu_pareigunu_2026.csv", None),
    NEBLAIVUS_INDICATOR: ("neblaiviu_vairuotoju_rodiklis.csv", None),
    PADIS_INDICATOR: ("padis_rodiklis.csv", None),
    FM1_INDICATOR: ("fm1_rodiklis.csv", None),
    FITNESS_INDICATOR: ("fizinio_pasirengimo_rodiklis.csv", None),
    KET_INDICATOR: ("prioritetiniu_ket_pazeidimu_rodiklis.csv", None),
    BODYCAM_INDICATOR: ("bodycam_rodiklis.csv", None),
}
if indicator in ird_datasets:
    show_ird_status(ird_datasets[indicator], indicator)
elif indicator in manual_datasets:
    st.caption(manual_status_text(*manual_datasets[indicator]))

if indicator == DRUGS_INDICATOR:
    render_drugs()
    st.stop()
if indicator == DRUGS_3Y_INDICATOR:
    render_drugs_3y()
    st.stop()
if indicator == ASSETS_3Y_INDICATOR:
    render_assets_3y()
    st.stop()
for response_category, response_name in RESPONSE_INDICATORS.items():
    if indicator == response_name:
        render_response(response_category)
        st.stop()
if indicator == DISMISSALS_INDICATOR:
    render_dismissals()
    st.stop()
if indicator == NEBLAIVUS_INDICATOR:
    render_neblaivus()
    st.stop()
if indicator == PADIS_INDICATOR:
    render_padis()
    st.stop()
if indicator == FM1_INDICATOR:
    render_fm1()
    st.stop()
if indicator == FITNESS_INDICATOR:
    render_fitness()
    st.stop()
if indicator == KET_INDICATOR:
    render_ket()
    st.stop()
if indicator == BODYCAM_INDICATOR:
    render_bodycam()
    st.stop()
subset = df.loc[df["indicator"] == indicator].copy()
st.subheader(indicator)

col_year, col_month = st.columns(2)
with col_year:
    years = sorted(subset["year"].unique().tolist(), reverse=True)
    year = st.selectbox("Metai", years)
with col_month:
    months = sorted(subset.loc[subset["year"] == year, "month"].unique().tolist(), reverse=True)
    month = st.selectbox("Laikotarpio pabaiga", months, format_func=lambda m: MONTHS[m])

period = subset[(subset["year"] == year) & (subset["month"] == month)]
country = period.loc[period["territory"] == "Visa Lietuva"]
if len(country) != 1:
    st.error("Pasirinktam laikotarpiui nėra vienos bendros policijos įstaigų reikšmės.")
    st.stop()
country_value = float(country.iloc[0]["value"])
is_duration = country.iloc[0]["unit"] == "dienos"
unit = "d." if is_duration else "%"


st.subheader("Apskričių VPK, LKPB ir PD prie VRM palyginimas")
counties = period.loc[(period["territory"] != "Visa Lietuva") & period["value"].notna()].sort_values("value", ascending=True).copy()
if len(period.loc[period["territory"] != "Visa Lietuva"]) != 12:
    st.warning("Tikėtasi 10 apskričių VPK ir 2 papildomų įstaigų.")
fig_bar = go.Figure()
if is_duration:
    hover = "<b>%{y}</b><br>Vidutinė tyrimo trukmė: %{x:.2f} d.<br>Pokytis nuo ankstesnių metų: %{customdata[0]:+.2f} d.<br>Ataskaitoje nurodytų veikų skaičius: %{customdata[1]:.0f}<extra></extra>"
    extras = counties[["change_days", "case_count"]].to_numpy()
else:
    hover = "<b>%{y}</b><br>Ištyrimo rodiklis: %{x:.1f} %<br>Registruota: %{customdata[0]:.0f}<br>Ištirta: %{customdata[1]:.0f}<br>Iš ankstesnių laikotarpių ištirta: %{customdata[2]:.0f}<extra></extra>"
    extras = counties[["registered", "investigated", "remaining"]].to_numpy()
bar_colors = (["#4caa7c" if v <= target(indicator, year) else "#d45b56" for v in counties["value"]]
              if is_duration and target(indicator,year) is not None else None)
fig_bar.add_trace(go.Bar(x=counties["value"], y=counties["territory"].map(territory_label), orientation="h", marker=dict(color=bar_colors) if bar_colors is not None else dict(color=counties["value"], colorscale="Greens", showscale=False), customdata=extras, hovertemplate=hover))
if is_duration:
    fig_bar.add_vline(x=country_value, line_dash="dash", line_color=ORANGE, line_width=2)
    fig_bar.add_annotation(x=country_value, y=1.17, xref="x", yref="paper",
                           text=f"Policijos sistema: {country_value:.2f} d.",
                           showarrow=False, xanchor="center", font=dict(color=ORANGE, size=12))
else:
    fig_bar.add_vline(x=country_value, line_dash="dash", line_color=ORANGE, line_width=2,
                      annotation_text=f"Policijos sistema: {country_value:.1f} %", annotation_position="top")
fig_bar.update_layout(template="plotly_white", height=510, xaxis_title="Vidutinė trukmė (kalendorinėmis dienomis)" if is_duration else "Ištyrimo rodiklis (%)", yaxis_title="", margin=dict(l=5, r=20, t=105 if is_duration else 35, b=35), showlegend=False)
fig_bar.update_xaxes(rangemode="tozero")
comparison_plan(fig_bar, indicator, year, counties["territory"].tolist(), unit)
show_chart(fig_bar, comparison=True, semantic_colors=is_duration)
st.caption(plan_caption(indicator,year))
st.caption("Oranžinė linija – Policijos sistemos rodiklis; raudona – metų plano riba. Žalia spalva reiškia, kad planas pasiektas, raudona – viršytas. LKPB rodoma pagal IRD „Polic. įstaigos“ eilutę." if is_duration else "Oranžinė punktyrinė linija – IRD policijos sistemos rodiklis („Polic. įstaigos“). Bendro rodiklio papildomai nesumuojame su įstaigų reikšmėmis.")

territories = ["Visa Lietuva"] + sorted([t for t in subset["territory"].unique() if t != "Visa Lietuva"])
territory = st.selectbox(HISTORY_LABEL, territories, format_func=territory_label)
selected_record = period.loc[period["territory"] == territory]
if len(selected_record) != 1:
    st.error("Pasirinktai teritorijai nėra duomenų.")
    st.stop()
selected_record = selected_record.iloc[0]

c1, c2, c3 = st.columns(3)
c1.metric("Pasirinktos teritorijos / įstaigos rodiklis", "Neskaičiuojama" if pd.isna(selected_record["value"]) else (f"{float(selected_record['value']):.2f} d." if is_duration else f"{float(selected_record['value']):.1f} %"))
c2.metric("Policijos sistemos rodiklis", f"{country_value:.2f} d." if is_duration else f"{country_value:.1f} %")
diff = float(selected_record["value"]) - country_value if pd.notna(selected_record["value"]) else float("nan")
selected_plan = target(indicator,year,territory)
if selected_plan is not None:
    c3.metric(f"Skirtumas nuo plano ({selected_plan:g} {unit})", "Neskaičiuojama" if pd.isna(selected_record["value"]) else f"{float(selected_record['value']) - selected_plan:+.2f} " + ("d." if is_duration else "proc. p."))
else:
    c3.metric("Skirtumas nuo bendro rodiklio", "Neskaičiuojama" if pd.isna(diff) else f"{diff:+.1f} proc. p.")
if is_duration and target(indicator,year) is not None:
    st.caption(f"Kuo mažesnė tyrimo trukmė, tuo geriau. {year} m. planas – ne daugiau kaip {target(indicator,year):g} kalendorinių dienų. LKPB reikšmei naudojama IRD „Polic. įstaigos“ eilutė.")


st.subheader(f"Istorinė dinamika – {territory_label(territory)}")
trend = subset[subset["territory"] == territory].sort_values(["year", "month"])
fig_line = go.Figure()
for y in sorted(trend["year"].unique()):
    part = trend.loc[trend["year"] == y]
    if is_duration:
        custom = part[["change_days", "case_count"]].to_numpy()
        hover_line = f"<b>{y} m.</b><br>Iki mėnesio: %{{x}}<br>Vidutinė trukmė: %{{y:.2f}} d.<br>Pokytis nuo ankstesnių metų: %{{customdata[0]:+.2f}} d.<br>Veikų skaičius: %{{customdata[1]:.0f}}<extra></extra>"
    else:
        custom = part[["registered", "investigated", "remaining"]].to_numpy()
        hover_line = f"<b>{y} m.</b><br>Iki mėnesio: %{{x}}<br>Ištyrimo rodiklis: %{{y:.1f}} %<br>Registruota: %{{customdata[0]:.0f}}<br>Ištirta: %{{customdata[1]:.0f}}<br>Iš ankstesnių laikotarpių ištirta: %{{customdata[2]:.0f}}<extra></extra>"
    fig_line.add_trace(go.Scatter(x=part["month"], y=part["value"], mode="lines+markers", name=f"{y} m.", line=dict(width=3, color=year_color(y)), marker=dict(size=7), customdata=custom, hovertemplate=hover_line))
history_plan(fig_line, indicator, trend["year"].unique(), territory, unit)
fig_line.update_layout(template="plotly_white", height=460, xaxis=dict(title="Ataskaitinis mėnuo (kaupiamasis laikotarpis)", tickmode="array", tickvals=list(MONTHS), ticktext=[m[:3] for m in MONTHS.values()], range=[0.5,12.5]), yaxis=dict(title="Vidutinė trukmė (kalendorinėmis dienomis)" if is_duration else "Ištyrimo rodiklis (%)", autorange=True, rangemode="normal" if is_duration else "tozero"), margin=dict(l=15,r=25,t=50 if is_duration else 30,b=40), legend_title="Metai")
show_chart(fig_line)

with st.expander(TABLE_TITLE):
    columns = ["territory", "value", "unit"] + (["change_days", "case_count"] if is_duration else ["registered", "investigated", "remaining"])
    table = period[columns].sort_values("territory").rename(columns={"territory": "Teritorija / įstaiga", "value": "Rodiklio reikšmė", "unit": "Matavimo vienetas", "change_days": "Pokytis (dienomis)", "case_count": "Nusikalstamų veikų skaičius", "registered": "Užregistruota", "investigated": "Ištirta", "remaining": "Iš ankstesnių laikotarpių ištirta"}).copy()
    table["Teritorija / įstaiga"] = table["Teritorija / įstaiga"].map(territory_label)
    table["Siektina reikšmė"] = table["Teritorija / įstaiga"].map({territory_label(t):target(indicator,year,t) for t in period.territory})
    show_table(table)
    if is_duration:
        st.caption("Tyrimo trukmė pateikiama kalendorinėmis dienomis. Ataskaitos stulpelio „nusikalstamų veikų skaičius“ tiksli metodinė apibrėžtis turi būti patvirtinta prieš oficialų naudojimą. LKPB reikšmė imama iš „Polic. įstaigos“ eilutės.")
    else:
        st.caption("Procentiniai ištyrimo rodikliai gali viršyti 100 %; jų automatiškai neribojame.")

st.divider()
st.caption("Prototipas, skirtas viešų IRD ataskaitų duomenims vizualizuoti. Automatinė IRD patikra suplanuota kasdien per GitHub Actions. Naujai paskelbti duomenys matomi tik po sėkmingos patikros ir CSV atnaujinimo; tikrinimo rezultatus galima stebėti GitHub Actions skiltyje.")

