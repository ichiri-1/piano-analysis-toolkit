import csv
import json
import os
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/analyses"
TEMP = ROOT / "tmp"


def save(path, value):
    # A reader polling the server must never see a partial status file.
    partial = path.with_suffix("." + uuid4().hex + ".tmp")
    partial.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf8")
    os.replace(partial, path)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def table(path, rows, fallback=()):
    columns = list(dict.fromkeys(k for row in rows for k in row)) or fallback
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))
