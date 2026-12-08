"""Rankiniu būdu atnaujinamų rodiklių duomenų aktualumas.

Datos siejamos su konkrečia Git CSV versija, ne su failo kopijavimo ar
Streamlit paleidimo laiku. Vykdyti kaip skriptą Git repozitorijoje, kad
atnaujintume metaduomenis pagal pagrindinės šakos istoriją.
"""
import csv
import hashlib
import io
import json
from datetime import datetime
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
STATUS = "manual_data_status.json"
DATASETS = {
    "reagavimas_ab.csv": ("year", "quarter", 1),
    "atleistu_pareigunu_2026.csv": ("year", "quarter", 1),
    "neblaiviu_vairuotoju_rodiklis.csv": ("Metai", "Mėnuo", 3),
    "padis_rodiklis.csv": ("year", "quarter", 1),
    "fm1_rodiklis.csv": ("year", "quarter", 1),
    "fizinio_pasirengimo_rodiklis.csv": ("Metai", "Ketvirtis", 1),
    "prioritetiniu_ket_pazeidimu_rodiklis.csv": ("Metai", "Ketvirtis", 1),
    "bodycam_rodiklis.csv": ("Metai", "Ketvirtis", 1),
}
QUARTERS = {1: "I ketv.", 2: "I–II ketv.", 3: "I–III ketv.", 4: "I–IV ketv."}


def blob_sha(raw):
    # Git blob object ID (same identifier as the committed CSV).
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def latest_period(raw, dataset, category=None):
    year_col, period_col, divisor = DATASETS[dataset]
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    periods = []
    for row in reader:
        if category is not None and row["category"] != category:
            continue
        year = int(row[year_col])
        period = int(row[period_col])
        if period % divisor or period // divisor not in QUARTERS:
            raise ValueError("Netinkamas ataskaitinis laikotarpis")
        periods.append((year, period // divisor))
    year, quarter = max(periods)
    return f"{year} m. {QUARTERS[quarter]}"


def status_text(dataset, category=None, root=ROOT):
    prefix = "Atnaujinimas: rankinis"
    try:
        raw = (root / dataset).read_bytes()
        period = latest_period(raw, dataset, category)
    except (OSError, ValueError, KeyError):
        return f"{prefix} · Naujausias laikotarpis nepatvirtintas."
    prefix += f" · Naujausias turimas laikotarpis: {period}"
    try:
        status = json.loads((root / STATUS).read_text(encoding="utf-8"))[dataset]
        if status["git_blob_sha"] != blob_sha(raw):
            raise ValueError("CSV versija pasikeitė")
        date = datetime.fromisoformat(status["uploaded_at"].replace("Z", "+00:00"))
        if date.tzinfo is None:
            raise ValueError("Nėra laiko juostos")
        date = date.astimezone(ZoneInfo("Europe/Vilnius")).strftime("%Y-%m-%d %H:%M")
        return f"{prefix} · Paskutinės CSV versijos įkėlimas: {date}"
    except (OSError, ValueError, KeyError, TypeError):
        return f"{prefix} · Paskutinės CSV versijos įkėlimo data dar neužregistruota."


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def refresh():
    """Use committed file history, not working-tree modification times."""
    results = {}
    for dataset in DATASETS:
        raw = (ROOT / dataset).read_bytes()
        digest = blob_sha(raw)
        if git("rev-parse", f"HEAD:{dataset}") != digest:
            raise ValueError(f"CSV turi neįrašytų pakeitimų: {dataset}")
        commit, date = git("log", "-1", "--first-parent", "--format=%H%x09%cI", "--", dataset).split("\t")
        results[dataset] = {"git_blob_sha": digest, "commit_sha": commit, "uploaded_at": date}
    # Canonicalize to UTC so repeated runs produce the exact same metadata.
    from datetime import timezone
    for entry in results.values():
        entry["uploaded_at"] = datetime.fromisoformat(entry["uploaded_at"]).astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    (ROOT / STATUS).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    refresh()
