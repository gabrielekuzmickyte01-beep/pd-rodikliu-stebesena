"""Approved annual IRD indicator targets (2024–2026), separate from actuals."""
from indicator_style import RED, territory_label

SERIOUS = "Policijos ištirtų sunkių ir labai sunkių nusikaltimų dalis"
COUNTY = {f"{name} aps.": target for name, target in [
    ("Alytaus",82), ("Kauno",78), ("Klaipėdos",78), ("Marijampolės",82),
    ("Panevėžio",80), ("Šiaulių",80), ("Tauragės",82), ("Telšių",82),
    ("Utenos",82), ("Vilniaus",78)]}
ANNUAL = {
    "Vidutinė nusikalstamos veikos tyrimo trukmė policijoje, kalendorinėmis dienomis": {2024:130,2025:130,2026:140},
    "Nusikalstamos veikos, kurių metu nuo fizinio ar seksualinio smurto nukentėjo vaikai": {2024:85,2025:85,2026:70},
    "Ištirtų nusikalstamų veikų, padarytų elektroninėje erdvėje, dalis": {2024:35,2025:35,2026:35},
    "growth": {2026:5}, "drugs_3y": {2025:85,2026:85}, "assets_3y": {2024:55,2025:55,2026:55},
}
TOTALS = {"Visa Lietuva","Policijos sistemos"}

def target(indicator, year, territory="Visa Lietuva"):
    year = int(year)
    if indicator == SERIOUS and year in (2024,2025,2026):
        if territory == "LKPB":
            return 38
        return (78 if year in (2024,2025) else None) if territory in TOTALS else COUNTY.get(territory)
    return ANNUAL.get(indicator,{}).get(year)

def comparison_plan(fig, indicator, year, territories, unit="%"):
    if indicator == SERIOUS:
        # Category axes accept numeric serial positions for row-local shapes.
        labels = [territory_label(t) for t in territories]
        fig.update_yaxes(categoryorder="array", categoryarray=labels)
        for i,t in enumerate(territories):
            p = target(indicator, year, t)
            if p is not None:
                fig.add_shape(type="line", xref="x", yref="y", x0=p,x1=p,y0=i-.38,y1=i+.38,
                              line=dict(color=RED,dash="dash",width=2))
                fig.add_annotation(x=p,y=i,xref="x",yref="y",text=f"{p:g} %",showarrow=False,
                                   xanchor="left",font=dict(color=RED,size=11))
    p = target(indicator, year)
    if p is not None:
        fig.add_vline(x=p,line_color=RED,line_dash="dash",line_width=2)
        fig.add_annotation(x=p,y=1.05,xref="x",yref="paper",text=f"Siektina reikšmė: {p:g} {unit}",
                           showarrow=False,font=dict(color=RED,size=12))
    if p is not None or any(target(indicator,year,t) is not None for t in territories):
        return True
    return False

def history_plan(fig, indicator, years, territory, unit="%"):
    grouped={}
    for y in sorted(set(int(y) for y in years)):
        p=target(indicator,y,territory)
        if p is not None: grouped.setdefault(p,[]).append(str(y))
    for p,ys in grouped.items():
        fig.add_hline(y=p,line_color=RED,line_dash="dash",line_width=2,
                      annotation_text=f"{', '.join(ys)} m. planas: {p:g} {unit}",
                      annotation_position="top right",annotation_font_color=RED)

def plan_caption(indicator,year):
    if indicator == SERIOUS:
        return "Raudoni punktyrai – individualūs apskričių VPK ir LKPB planai; bendras planas rodomas tik tais metais, kai nustatytas."
    p=target(indicator,year)
    return f"Raudonas punktyras – {year} m. planas." if p is not None else f"{year} m. šio rodiklio planas nenustatytas."
