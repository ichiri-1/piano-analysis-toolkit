"""保存済みの解析・比較台帳を再検証する。原譜のコピーは不要。"""
from collections import Counter
from pathlib import Path
import hashlib
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.services.storage import DATA,load


def comparison(out):
    return load(out/"comparisons"/load(out/"comparison.json")["id"]/"report.json")


def check():
    paths=[]
    for case in load(ROOT/"logs/stage4.json"):
        old=DATA/case["old"]
        out=DATA/case["id"]
        paths.append(out)
        meta=load(out/"metadata.json")
        assert meta["sha256"]==case["sha256"]==load(old/"metadata.json")["sha256"]
        for name in ("notes.csv","pitch.csv","sounding.csv"):
            assert (old/name).read_bytes()==(out/name).read_bytes(),name
        assert not list(out.rglob("*.pdf"))
        a,b=comparison(old),comparison(out)
        assert a["sha256"]==b["sha256"]==case["xml"]
        exact=sum(1 for pair in b["ledger"] if not pair["diff"] and not pair["pdf"]["grace"])
        assert exact==case["exactAfter"]>=case["exactBefore"]==a["counts"]["exact"]
        summary=meta["summary"]
        mapping=load(out/"mapping.json")
        notes=load(out/"draft.json")["notes"]
        review=load(out/"review.json")
        assert summary["placed"]==len(notes) and summary["unplaced"]==len(review["issues"])
        counts=Counter((n[6]["pdfRow"],n[0]) for n in notes)
        assert counts==Counter((i,t) for i,ref in enumerate(mapping) if "attackRow" not in ref for t in ref["ticks"])
        marks=load(out/"expression.json")
        assert len(marks["events"])==case["marks"]
        if case["sha256"].startswith("5100bd"):
            assert not summary["unplaced"] and not summary["duplicates"] and len(notes)==1637
            assert mapping[361]["ticks"]==[26*48+30]
            assert sum(g.get("evidence")=="same_glyph_stem" for g in review["duplicates"])==66
            assert any(e["kind"]=="fermata" and e.get("rest") and e["tick"]==3048 for e in marks["events"])
        if case["sha256"].startswith("d4f868"):
            assert not any(e["kind"] in ("rit","tempo") for e in marks["events"])
            assert {"rit","tempo"}<={e["kind"] for e in marks["excluded"] if e["page"]==12}
        print(meta["name"],len(notes),exact,flush=True)
    subprocess.run(["node","tests/frontend/expressions.js",*paths],cwd=ROOT,check=True)
    originals=load(ROOT/"docs/originals.json")
    for name,digest in originals.items():
        assert hashlib.sha256((ROOT.parent/name).read_bytes()).hexdigest()==digest,name
    print("Originals",len(originals),"OK")


if __name__=="__main__":
    check()
