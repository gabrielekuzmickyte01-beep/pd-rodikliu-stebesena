"""Record successful updater execution and substantive data changes."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from ird_provenance import changes, now, read_csv

ROOT = Path(__file__).resolve().parent
DATASETS = {"pd_rodikliai.csv", "narkotiku_rodiklis.csv",
            "narkotiku_3_metu_istyrimas.csv", "turto_3_metu_istyrimas.csv"}

def build_status(csv_name, before, after, prior, timestamp, digest, run_id):
    keys, records = read_csv(after.decode('utf-8-sig'))
    if not records:
        raise ValueError("Empty dataset")
    groups = {}
    for key, row in records.items():
        name = row.get("indicator", csv_name)
        period = (int(row["year"]), int(row["month"]))
        groups[name] = max(groups.get(name, period), period)
    changed = {d["key"].get("indicator", csv_name) for d in changes(before.decode('utf-8-sig'), after.decode('utf-8-sig'))}
    previous = prior.get("indicators", {})
    old = prior.get("sha256")
    # Only inherit change dates when the prior status matches the pre-run CSV.
    before_hash = hashlib.sha256(before).hexdigest()
    result = {}
    for name, period in groups.items():
        previous_date = previous.get(name, {}).get("last_data_change_utc") if old == before_hash else None
        result[name] = {
            "latest_period": f"{period[0]}-{period[1]:02d}",
            "last_data_change_utc": timestamp if name in changed else previous_date,
        }
    return {"dataset": csv_name, "sha256": digest, "last_successful_run_utc": timestamp,
            "run_id": run_id, "indicators": result}

def record_status(csv_name):
    if csv_name not in DATASETS:
        raise ValueError("Unknown CSV")
    before = subprocess.check_output(["git", "show", f"HEAD:{csv_name}"], cwd=ROOT)
    after = (ROOT / csv_name).read_bytes()
    path = ROOT / "ird_status" / (Path(csv_name).stem + ".json")
    prior = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    status = build_status(csv_name, before, after, prior, now(),
                          hashlib.sha256(after).hexdigest(), os.environ.get("GITHUB_RUN_ID"))
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Successful updater run recorded:", csv_name)

if __name__ == "__main__":
    record_status(sys.argv[1])
