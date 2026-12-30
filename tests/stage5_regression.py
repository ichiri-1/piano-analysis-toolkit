"""保存結果を変更せず7曲の比較項目と演奏データを検査する。"""
from collections import Counter
from pathlib import Path
import sys
import subprocess

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.services import verification
from backend.services.storage import DATA,save,load


def run():
    results=[]
    for case in load(ROOT/"logs/stage4.json"):
        out=DATA/case["id"]
        folder=out/"comparisons"/load(out/"comparison.json")["id"]
        report=load(folder/"report.json")
        check=verification.audit(out,folder)
        assert check["extended"] and check["pdf"]==case["sha256"] and check["xml"]==case["xml"]
        bars=check["measures"]
        assert len(bars)==case["after"]["measures"]
        assert sum(m["before"] for m in bars)==sum(bool(e["diff"]) for e in report["ledger"] if e["measure"])
        if not check["version"]:
            assert all(m["after"]==m["before"] for m in bars)
        result=dict(id=out.name,comparison=report["id"],version=check["version"],bars=len(bars),
                    oldReview=sum(g["grade"]!="一致" for g in report["measures"]),
                    review=sum(bool(m["reasons"]) for m in bars),ties=len(report["ties"]),hands=len(report["hands"]),
                    counts=Counter(k for m in bars for k in m["reasons"]),
                    confidence=Counter(e["confidence"] for m in bars for e in m["entries"]),
                    differences=[dict(measure=m["measure"],before=m["before"],after=m["after"],reasons=m["reasons"])
                                 for m in bars if m["reasons"]])
        results.append(result)
        print(case["sha256"][:6],len(bars),result["oldReview"],result["review"],result["ties"],result["hands"])
    save(ROOT/"logs/stage5.json",results)
    subprocess.run(["node","tests/frontend/final_check.js"],cwd=ROOT,check=True)


if __name__=="__main__":
    run()
