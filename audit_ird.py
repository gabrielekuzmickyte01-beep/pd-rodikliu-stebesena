"""Read-only coverage and freshness audit. No IRD downloads or CSV writes."""
import ast
import csv
import math
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import yaml

ROOT = Path(__file__).resolve().parent
ERRORS, WARNINGS = [], []
def error(message): ERRORS.append(message)
def warn(message): WARNINGS.append(message)
def tree(path): return ast.parse((ROOT/path).read_text(encoding="utf-8-sig"))
def literal(path, name):
    for node in tree(path).body:
        if isinstance(node, ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"{path}: missing {name}")
def rows(path):
    with (ROOT/path).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

# Explicit inventory: every menu module must be classified, not just known IRD jobs.
MANUAL = {"reagavimas_ui","atleidimai_ui","neblaivus_ui","padis_ui","fm1_ui","fizinio_pasirengimo_ui",
          "prioritetiniai_ket_ui","bodycam_ui"}
AUTOMATIC = {
    "drugs_ui": ("narkotiku_rodiklis.csv","update_drugs.py","drugs-update.yml"),
    "drugs_3y_ui": ("narkotiku_3_metu_istyrimas.csv","update_drugs_3y.py","drugs-3y-update.yml"),
    "assets_3y_ui": ("turto_3_metu_istyrimas.csv","update_assets_3y.py","assets-3y-update.yml"),
}
MAIN = ("pd_rodikliai.csv","update_ird.py","ird-update.yml")
COUNTIES = {x+" aps." for x in ["Alytaus","Kauno","Klaipėdos","Marijampolės","Panevėžio","Šiaulių","Tauragės","Telšių","Utenos","Vilniaus"]} | {"LKPB","PD prie VRM"}
START = (2024,1)

def check_workflow(csv_name, updater, workflow):
    path = ROOT/".github/workflows"/workflow
    if not (ROOT/updater).is_file() or not path.is_file():
        error(f"{csv_name}: missing updater or workflow")
        return
    tree(updater)
    config = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    triggers = config.get("on",{})
    if not isinstance(triggers,dict) or not triggers.get("schedule"):
        error(f"{workflow}: missing schedule")
    elif not any(isinstance(s,dict) and s.get("cron") for s in triggers["schedule"]):
        error(f"{workflow}: missing cron")
    if config.get("permissions",{}).get("contents")!="write":
        error(f"{workflow}: missing contents write permission")
    steps = [s for j in config.get("jobs",{}).values() for s in j.get("steps",[])]
    commands = "\n".join(s.get("run","") for s in steps)
    if not re.search(r"(?m)^\s*python(?:3)?\s+"+re.escape(updater)+r"\s*$",commands):
        error(f"{workflow}: updater not executed")
    if not re.search(r"(?m)^\s*git add\s+"+re.escape(csv_name)+r"\s*$",commands) or not re.search(r"(?m)^\s*git push\s*$",commands):
        error(f"{workflow}: CSV not committed/pushed")
    if not any(s.get("uses","").startswith("actions/checkout@") for s in steps):
        error(f"{workflow}: checkout missing")
    if csv_name not in (ROOT/updater).read_text(encoding="utf-8"):
        error(f"{updater}: CSV reference missing")

def months(start,end):
    y,m=start
    while (y,m)<=end:
        yield (y,m)
        y,m=(y+1,1) if m==12 else (y,m+1)

def preceding(y,m): return (y-1,12) if m==1 else (y,m-1)
def period_bounds(now=None):
    """Minimum required period (publication grace) and latest completed month."""
    if now is None:
        now = datetime.now(ZoneInfo("Europe/Vilnius"))
    completed = preceding(now.year, now.month)
    required = preceding(*completed) if now.day <= 15 else completed
    return required, completed

def check_series(label, data, total, required, completed):
    grouped=defaultdict(list)
    for r in data:
        y,m=int(r["year"]),int(r["month"])
        if not 1<=m<=12:
            error(f"{label}: invalid month {y}-{m}")
            continue
        if "quarter" in r and int(r["quarter"])!=(m-1)//3+1:
            error(f"{label}: incorrect quarter {y}-{m}")
        if (y,m)<START or (y,m)>completed:
            error(f"{label}: period outside completed reporting months {y}-{m:02d}")
            continue
        grouped[y,m].append(r["territory"])
    expected=COUNTIES|{total}
    for p, names in grouped.items():
        if len(names)!=len(expected) or set(names)!=expected:
            error(f"{label}: missing/duplicate/unknown territory {p}")
    # An early report is valid. Require continuity through it too, but do
    # not require the latest completed month until the grace period expires.
    end=max(required, max(grouped, default=required))
    for p in months(START,end):
        if p not in grouped: error(f"{label}: missing period {p[0]}-{p[1]:02d}")
    if not grouped: error(f"{label}: empty data")
    else:
        latest=max(grouped)
        print(f"{label}: {len(data)} records; latest {latest[0]}-{latest[1]:02d}")

def numeric(r,k):
    v=float(r[k]) if r[k].strip() else math.nan
    if math.isinf(v): raise ValueError(f"nonfinite {k}")
    return v
def check_formula(label,data,numerator,denominator,value,subtract=False):
    for r in data:
        a,b,v=numerator(r),denominator(r),numeric(r,value)
        if not math.isfinite(a) or not math.isfinite(b) or min(a,b)<0:
            error(f"{label}: invalid counts {r['year']}-{r['month']} {r['territory']}")
            continue
        expected=((a-b if subtract else a)/b*100) if b else math.nan
        if not ((math.isnan(expected) and math.isnan(v)) or math.isclose(expected,v,rel_tol=0,abs_tol=.011)):
            error(f"{label}: formula mismatch {r['year']}-{r['month']} {r['territory']}")

def check_aggregate_counts(label, data, total, fields):
    """Detect missing, doubled or inconsistent national counts; do not rewrite any values."""
    grouped=defaultdict(list)
    for r in data:
        grouped[int(r["year"]),int(r["month"])].append(r)
    for (y,m), part in grouped.items():
        system=[r for r in part if r["territory"]==total]
        others=[r for r in part if r["territory"]!=total]
        if len(system)!=1 or len(others)!=len(COUNTIES):
            error(f"{label}: invalid aggregate membership {y}-{m:02d}")
            continue
        for field in fields:
            whole=numeric(system[0],field)
            values=[numeric(r,field) for r in others]
            if not all(math.isfinite(v) and v>=0 for v in [whole,*values]):
                error(f"{label}: invalid counts {field} {y}-{m:02d}")
            elif not math.isclose(whole,sum(values),rel_tol=0,abs_tol=1e-8):
                error(f"{label}: system count differs from institution sum ({field}) {y}-{m:02d}")

def check_main_data(required, completed):
    main_rows=rows(MAIN[0])
    configured=set(literal("update_ird.py","INDICATORS"))
    actual={r["indicator"] for r in main_rows}
    if configured!=actual: error(f"Main IRD coverage mismatch: {sorted(configured^actual)}")
    for label in sorted(configured|actual):
        data=[r for r in main_rows if r["indicator"]==label]
        check_series(label,data,"Visa Lietuva",required,completed)
        if data and all(r["unit"]=="%" for r in data):
            check_aggregate_counts(label,data,"Visa Lietuva",("registered","investigated","remaining"))
    return configured

def main():
    end, completed=period_bounds()
    app=tree("app.py")
    modules={n.module for n in ast.walk(app) if isinstance(n,ast.ImportFrom) and n.module and n.module.endswith("_ui")}
    if modules!=set(AUTOMATIC)|MANUAL:
        error(f"Unclassified or removed UI modules: {sorted(modules ^ (set(AUTOMATIC)|MANUAL))}")
    # Ensure imported indicator aliases actually occur in the menu expression.
    menu=next(n.value for n in app.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="indicators" for t in n.targets))
    menu_names={n.id for n in ast.walk(menu) if isinstance(n,ast.Name)}
    for n in ast.walk(app):
        if isinstance(n,ast.ImportFrom) and n.module in modules:
            for a in n.names:
                if a.name in {"INDICATOR","INDICATORS"} and (a.asname or a.name) not in menu_names:
                    error(f"{n.module}: indicator missing from menu")
    for spec in [MAIN,*AUTOMATIC.values()]: check_workflow(*spec)
    configured=check_main_data(end, completed)
    for module,(path,_,_) in AUTOMATIC.items():
        data=rows(path)
        # Match the UI data path as well as the workflow output.
        if path not in (ROOT/(module+".py")).read_text(encoding="utf-8"):
            error(f"{module}: CSV reference missing")
        label=literal(module+".py","INDICATOR")
        check_series(label,data,"Visa Lietuva" if module=="drugs_ui" else "Policijos sistemos",end,completed)
        if module=="drugs_ui":
            check_formula(label,data,lambda r:numeric(r,"current_total"),lambda r:numeric(r,"previous_total"),"growth_percent",True)
            check_aggregate_counts(label,data,"Visa Lietuva",("previous_total","current_total"))
        elif module=="drugs_3y_ui":
            check_formula(label,data,lambda r:numeric(r,"investigated_3y"),lambda r:numeric(r,"registered_3y"),"value")
        else:
            if any(r["indicator"]!=label for r in data): error(f"{module}: indicator name mismatch")
            check_formula(label,data,lambda r:numeric(r,"A_3y"),lambda r:numeric(r,"B_3y")+numeric(r,"C_3y"),"value")
    print(f"Coverage: {len(configured)+len(AUTOMATIC)} automatic IRD indicators; {len(MANUAL)} manual UI modules.")
    print("Manual modules: "+", ".join(sorted(MANUAL)))
    print(f"Required through: {end[0]}-{end[1]:02d}; latest allowed completed month: {completed[0]}-{completed[1]:02d}; publication grace through day 15.")
    print("Scope: repository configuration and CSV consistency; not original-source accuracy or successful downloads.")

if __name__=="__main__":
    try: main()
    except Exception as exc: error(f"Audit exception: {exc}")
    for message in WARNINGS: print("::warning::"+message)
    for message in ERRORS: print("::error::"+message)
    print(f"Audit: {len(ERRORS)} errors, {len(WARNINGS)} warnings")
    raise SystemExit(1 if ERRORS else 0)
