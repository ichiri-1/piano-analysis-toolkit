"""保存済み解析の補正前後を編集モデルと全音比較する。Node.jsが必要。"""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from backend.api import analysis
from backend.services import proof
from backend.services.storage import load


def check():
    seen=set()
    for meta in analysis.history():
        out=analysis.DATA/meta["id"]
        if meta["sha256"] in seen or not (out/"comparison.json").exists():
            continue
        seen.add(meta["sha256"])
        job=analysis.detail(meta["id"])
        uid=job["comparison"]["id"]
        js = """
const data=JSON.parse(require("fs").readFileSync(0,"utf8"));
const byNote=(a,b)=>a[0]-b[0]||a[3]-b[3]||b[2]-a[2];
const pdfTimingLabels={};
const compareLabels={};
const check=(ok,msg)=>{ if(!ok) throw Error(msg); };
const model=proofModel(data.job,data.score,data.base,data.ties);
const state=model.build({});
check(!state.errors.length,"validation");
const compact=n=>[...n.slice(0,5),n[6].pdfRow,n[6].tieRows||[]];
check(state.draft.notes.length===data.expected.notes.length,"count "+state.draft.notes.length+" vs "+data.expected.notes.length);
for(const [i,n] of data.expected.notes.entries()){
 if(JSON.stringify(compact(n))!==JSON.stringify(compact(state.draft.notes[i]))) throw Error("row "+i);
}
"""
        keyboard=(ROOT/"frontend/js/render/keyboard.js").read_text("utf8").split("function fmt(")[0]
        script=keyboard+(ROOT/"frontend/js/analysis/score-model.js").read_text("utf8")+js
        for flag in (False,True):
            data=dict(job=job,score=proof.score(out),base=analysis.draft(meta["id"],uid,False,flag,flag),
                      expected=analysis.draft(meta["id"],uid,flag,flag,flag),ties=flag)
            subprocess.run(["node","-e",script],input=json.dumps(data).encode(),check=True)
        print(meta["name"],"OK",flush=True)
    assert seen


if __name__=="__main__":
    check()
