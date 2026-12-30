"""Check the supplied PDFs against snapshots from v110, v112 and v102."""
from pathlib import Path
import hashlib
import json
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.services.analyzer import analyze
from backend.services.storage import ROOT, TEMP, load, read_table, save


def digest(data):
    return hashlib.sha256(data).hexdigest()


SPRING = "0687355f4dbf7de58772a4e5300b9e4f98f5c1f2e94309f062a156fad2c84882"


def check_spring(out, summary):
    assert not summary["blocked"] and summary["placed"] == 3696 and summary["unplaced"] == 10
    review = load(out / "review.json")
    assert sum(i["reason"] == "装飾音" for i in review["issues"]) == 9
    assert [i["measure"] for i in review["issues"] if i["reason"] != "装飾音"] == ["144"]
    assert sorted((r["page"], r["staff"], r["measures"], r["shift"], r["heads"])
                  for r in review["octaves"]) == [
        (1, 1, "1 2 3 4", 12, 25), (1, 2, "1 2 3 4", 12, 19), (6, 1, "100", 12, 2)]
    rows = read_table(out / "performance.csv")
    draft = {n[6]["pdfRow"]: n[2] for n in load(out / "draft.json")["notes"]}
    for i, row in enumerate(rows):
        shift = int(row["octave_shift"])
        if row["measure"] in ("1", "2", "3", "4"):
            assert shift == 12 and row["onset"]
        elif row["measure"] != "100":
            assert shift == 0
        if i in draft:
            assert draft[i] == int(row["pitch_candidate"]) + shift
    assert sum(r["kind"] == "cross_beam" and r["measure"] == 4 for r in review["timing"]) == 14
    assert sum(r["kind"] == "triplet_beam" for r in review["timing"]) == 6


def run(folder, spring=None):
    refs = load(ROOT / "tests/engine_baselines.json")
    inputs = {digest(p.read_bytes()): p for p in folder.rglob("*.pdf")}
    if spring:
        assert digest(spring.read_bytes()) == SPRING
        inputs[SPRING] = spring
        refs[SPRING] = {"heads": 3707, "checks": {}}
    results = []
    TEMP.mkdir(exist_ok=True)
    for sha, ref in refs.items():
        pdf = inputs[sha]
        with TemporaryDirectory(dir=TEMP) as tmp:
            out = Path(tmp)
            summary = analyze(pdf, out, pdf.stem)
            assert summary["heads"] == ref["heads"]
            if sha == SPRING:
                check_spring(out, summary)
            if sha == "764962cacdbb077081d36b50bd0c93cd79340dfe4aef4d463ed327c307490ae1":
                assert not summary["blocked"] and summary["placed"] == 4156 and summary["shared_heads"] == 1
                assert summary["unmatched"] == 0 and summary["courtesy_marks"] == 18
                reviewed = read_table(out / "performance.csv")
                assert reviewed[377]["corrected_duration"] == "1" and reviewed[381]["onset"] == "1"
                assert len(load(out / "mapping.json")) == 4157
                assert load(out / "mapping.json")[3071]["attackRow"] == 3067
                assert (summary["shortBar"], summary["shortBarTicks"]) == (100, 36)
            for key, (fields, expected) in ref["checks"].items():
                rows = read_table(out / (key + ".csv"))
                matrix = [[r[f] for f in fields] for r in rows]
                assert digest(json.dumps(matrix).encode()) == expected, (pdf, key)
            assert len(load(out / "mapping.json")) == ref["heads"]
            assert len(read_table(out / "unresolved.csv")) == summary["unplaced"]
            assert (out / "draft.json").exists() == (not summary["blocked"])
            results.append(dict(name=pdf.name, sha256=sha, **summary))
            print(pdf.name, summary, flush=True)
    (ROOT/"logs").mkdir(exist_ok=True)
    save(ROOT/"logs/regression.json", results)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else None)
