"""Store public source bytes and a cell-independent CSV change journal."""
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal, InvalidOperation

ROOT=Path(__file__).resolve().parent
ARCHIVE=ROOT/"ird_archive"
def now():
    return datetime.now(timezone.utc).isoformat()

def archive_report(content,year,month,form,page,listing_url,report_url,excel_url):
    digest=hashlib.sha256(content).hexdigest()
    if content.startswith(b"\xd0\xcf\x11\xe0"):
        ext="xls"
    elif content.startswith(b"PK\x03\x04"):
        ext="xlsx"
    else:
        raise ValueError("IRD atsakymas nėra Excel failas")
    folder=ARCHIVE/f"{year}-{month:02d}"/f"{re.sub(r'[^A-Za-z0-9-]', '_', form)}-{page}"
    folder.mkdir(parents=True,exist_ok=True)
    file=folder/f"{digest}.{ext}"
    if not file.exists():
        file.write_bytes(content)
    elif hashlib.sha256(file.read_bytes()).hexdigest()!=digest:
        raise ValueError("Archyvo kontrolinė suma nesutampa")
    metadata=folder/f"{digest}.json"
    record={"sha256":digest,"requested_year":year,"requested_month":month,"form":form,"page":page,
            "listing_url":listing_url,"report_url":report_url,"excel_url":excel_url}
    if not metadata.exists():
        metadata.write_text(json.dumps({**record,"first_download_utc":now()},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"IRD SOURCE {file.relative_to(ROOT)} {excel_url}")
    return str(file.relative_to(ROOT))

def read_csv(text):
    reader=csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    keys=["year","month","territory"]
    if "indicator" in reader.fieldnames:
        keys.insert(0,"indicator")
    result={}
    for row in reader:
        key=tuple(row[k] for k in keys)
        if key in result:
            raise ValueError(f"Duplicate journal key: {key}")
        result[key]=row
    return keys,result

def equivalent(a,b):
    if a==b: return True
    if a is None or b is None: return False
    try:
        x,y=Decimal(a),Decimal(b)
        return x.is_finite() and y.is_finite() and x==y
    except InvalidOperation:
        return False

def changes(before,after):
    keys,old=read_csv(before)
    newkeys,new=read_csv(after)
    if keys!=newkeys:
        raise ValueError("CSV key structure changed")
    result=[]
    for key in sorted(old.keys()|new.keys()):
        a,b=old.get(key),new.get(key)
        if a is None or b is None:
            result.append({"key":dict(zip(keys,key)),"operation":"added" if a is None else "removed","old":a,"new":b})
        else:
            fields={k:{"old":a.get(k),"new":b.get(k)} for k in sorted(a.keys()|b.keys()) if not equivalent(a.get(k),b.get(k))}
            if fields:
                result.append({"key":dict(zip(keys,key)),"operation":"changed","fields":fields})
    return result

def journal(csv_name):
    if csv_name not in {"pd_rodikliai.csv","narkotiku_rodiklis.csv","narkotiku_3_metu_istyrimas.csv","turto_3_metu_istyrimas.csv"}:
        raise ValueError("Unknown CSV")
    before=subprocess.check_output(["git","show",f"HEAD:{csv_name}"],cwd=ROOT).decode("utf-8-sig")
    after=(ROOT/csv_name).read_text(encoding="utf-8-sig")
    delta=changes(before,after)
    if not delta:
        print("No substantive CSV changes")
        return
    folder=ROOT/"ird_change_log"
    folder.mkdir(exist_ok=True)
    run=os.environ.get("GITHUB_RUN_ID","local")
    attempt=os.environ.get("GITHUB_RUN_ATTEMPT","1")
    if run=="local":
        run=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    if not re.fullmatch(r"[A-Za-z0-9]+",run) or not re.fullmatch(r"[0-9]+",attempt):
        raise ValueError("Invalid run ID")
    record={"timestamp_utc":now(),"dataset":csv_name,"run_id":run,"run_attempt":attempt,"base_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"changes":delta}
    path=folder/f"{Path(csv_name).stem}-{run}-{attempt}.json"
    path.write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Journal: {len(delta)} changed records")

if __name__=="__main__":
    journal(sys.argv[1])
