"""Automatinis turto ištyrimo per trejus metus rodiklio atnaujinimas."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import os
import numpy as np
import pandas as pd
import requests
from ird_excel import clean_numbers
from update_drugs_3y import raw_excel
from update_ird import get_report_excel

CSV = Path(__file__).resolve().parent / "turto_3_metu_istyrimas.csv"
INDICATOR = "Per trejus metus policijos ištirtų nusikalstamų veikų dėl nusikalstamu būdu gauto turto įgijimo, realizavimo arba legalizavimo ir neteisėto praturtėjimo dalis, proc."
TERRITORIES = {x + " aps." for x in ["Alytaus","Kauno","Klaipėdos","Marijampolės","Panevėžio","Šiaulių","Tauragės","Telšių","Utenos","Vilniaus"]} | {"LKPB","PD prie VRM","Policijos sistemos"}
FIELDS = ["A_3y","B_3y","C_3y"]
KEYS = ["year","month","territory"]
COLUMNS = ["indicator", *KEYS, *FIELDS, "value"]

def read_report(content, earlier, later):
    raw = raw_excel(content)
    if "97." not in str(raw.iloc[0,0]):
        raise ValueError("Ne 97 puslapis")
    title = " ".join(str(x) for x in raw.iloc[:5].to_numpy().ravel()).lower()
    if not all(x in title for x in ["neteisėtas praturtėjimas","189","216","legalizavimas"]):
        raise ValueError("Netinkamas BK straipsnių pavadinimas")
    official = {3,4,10,11,12,13}
    candidates = []
    for i in range(1,min(22,len(raw))):
        vals = pd.to_numeric(raw.iloc[i], errors="coerce")
        positions = {n: np.flatnonzero(vals.to_numpy()==n) for n in official}
        if not all(len(p)==1 for p in positions.values()):
            continue
        mapping = {n:int(p[0]) for n,p in positions.items()}
        if len({mapping[n]-n for n in official}) != 1:
            continue
        header = raw.iloc[max(0,i-5):i]
        if all(y in pd.to_numeric(header.iloc[:,mapping[n]],errors="coerce").tolist()
               for n,y in [(3,earlier),(4,later),(10,earlier),(11,later),(12,earlier),(13,later)]):
            candidates.append((i,mapping))
    if len(candidates)!=1:
        raise ValueError("Nepatvirtinti oficialūs stulpeliai ir jų metai")
    i,mapping = candidates[0]
    for n, phrase in [(3,"užregistruota"),(10,"ištirta"),(12,"iki ataskait.")]:
        label = " ".join(str(x) for x in raw.iloc[:i,mapping[n]]).lower()
        if phrase not in label:
            raise ValueError(f"Pasikeitė {n} stulpelio antraštė")
    names = raw.iloc[:,0].astype("string").str.replace(r"\s+"," ",regex=True).str.strip().replace({"Polic. įstaigos":"Policijos sistemos"})
    mask = names.isin(TERRITORIES)
    if mask.sum()!=13 or set(names[mask])!=TERRITORIES:
        raise ValueError("Nepilnas arba pasikartojantis įstaigų sąrašas")
    out = pd.DataFrame(index=names[mask].tolist())
    for n in sorted(official):
        vals = clean_numbers(raw.loc[mask,mapping[n]].reset_index(drop=True),f"97 psl. {n} stulpelis").to_numpy()
        if (vals<0).any() or (vals%1!=0).any():
            raise ValueError("Neigiamos arba ne sveikųjų skaičių reikšmės")
        out[n] = vals
        if out.loc["Policijos sistemos",n] != out.drop("Policijos sistemos")[n].sum():
            raise ValueError(f"97 psl. {n} stulpelio įstaigų suma nesutampa")
    return out.sort_index()

def calculate(annual,current,year,month):
    out = pd.DataFrame(index=annual.index)
    for field,n in zip(FIELDS,[10,3,12]):
        out[field] = annual[n]+annual[n+1]+current[n+1]
    out["value"] = out.A_3y/(out.B_3y+out.C_3y).replace(0,np.nan)*100
    out.index.name = "territory"
    out = out.reset_index()
    out["indicator"],out["year"],out["month"] = INDICATOR,year,month
    return out[COLUMNS]

def validate(df):
    if set(df.columns)!=set(COLUMNS) or df.empty or df.duplicated(KEYS).any() or not df.indicator.eq(INDICATOR).all():
        raise ValueError("Neteisinga CSV struktūra")
    if not df.month.between(1,12).all():
        raise ValueError("Neteisingas mėnuo")
    nums=df[FIELDS].to_numpy(dtype=float)
    if not np.isfinite(nums).all() or (nums<0).any() or (nums%1!=0).any():
        raise ValueError("Netinkamos A, B, C reikšmės")
    expected=df.A_3y/(df.B_3y+df.C_3y).replace(0,np.nan)*100
    if not np.isclose(df.value,expected,rtol=0,atol=.011,equal_nan=True).all():
        raise ValueError("Neteisinga formulė")
    for period,g in df.groupby(["year","month"]):
        if len(g)!=13 or set(g.territory)!=TERRITORIES:
            raise ValueError(f"Nepilnas laikotarpis {period}")
        if not g.set_index("territory").loc["Policijos sistemos",FIELDS].eq(g.loc[g.territory!="Policijos sistemos",FIELDS].sum()).all():
            raise ValueError(f"Nesutampa agregatas {period}")

def main():
    old=pd.read_csv(CSV)
    validate(old)
    existing=set(old[["year","month"]].itertuples(index=False,name=None))
    now=datetime.now(ZoneInfo("Europe/Vilnius"))
    end=pd.Period(now.date(),freq="M")-(2 if now.day<8 else 1)
    first=min(existing)
    periods=[(p.year,p.month) for p in pd.period_range(f"{first[0]}-{first[1]:02d}",end,freq="M")]
    missing=[p for p in periods if p not in existing]
    if not missing:
        print("Visi laikotarpiai yra; duomenys nepakeisti")
        return
    session=requests.Session()
    session.headers["User-Agent"]="Policijos-veiklos-IRD-prototipas/1.0"
    annual={}
    combined=old.copy()
    for year,month in missing:
        if year not in annual:
            annual[year]=read_report(get_report_excel(session,year-1,12,"EK-ITĮ",97),year-2,year-1)
        current=read_report(get_report_excel(session,year,month,"EK-ITĮ",97),year-1,year)
        candidate=calculate(annual[year],current,year,month)
        validate(candidate)
        prev=pd.Period(f"{year}-{month:02d}",freq="M")-1
        previous=combined[(combined.year==prev.year)&(combined.month==prev.month)]
        if month>1 and len(previous)==13 and candidate.set_index("territory")[FIELDS].sort_index().equals(previous.set_index("territory")[FIELDS].sort_index()):
            raise ValueError(f"{year}-{month:02d}: identiškos ankstesnio mėnesio reikšmės; reikia patvirtinti laikotarpį")
        combined=pd.concat([combined,candidate],ignore_index=True)
        print(f"Patikrinta {year}-{month:02d}: 13 eilučių")
    validate(combined)
    tmp=CSV.with_suffix(".tmp")
    combined.sort_values(KEYS).to_csv(tmp,index=False,encoding="utf-8-sig")
    os.replace(tmp,CSV)

if __name__=="__main__":
    main()
