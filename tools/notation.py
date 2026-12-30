"""既存の比較台帳を変えず、同一ハッシュのXMLから記号だけを補足。"""
from hashlib import sha256
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.services.storage import DATA,load,save
from backend.services.xmlscore import parse


def supplement(folder,blob):
    report=load(folder/"report.json")
    if sha256(blob).hexdigest()!=report["sha256"]:
        raise ValueError("比較時と異なるMusicXMLです。")
    bars=parse(blob)["bars"]
    notes={str(e["index"]):e for b in bars for e in b["events"]}
    for pair in report["ledger"]:
        old=pair["xml"]
        if old and not all(notes[str(old["index"])].get(k)==v for k,v in old.items()):
            raise ValueError("比較時の音符と一致しません。")
    result=dict(sha256=report["sha256"],marks=[b["marks"] for b in bars],
                notes={k:{f:e[f] for f in ("dots","tuplet","accidental","alter")} for k,e in notes.items()})
    path=folder/"notation.json"
    if path.exists() and load(path)!=result:
        raise ValueError("既存の補足資料と内容が異なります。")
    if not path.exists():
        save(path,result)
    return len(notes)


if __name__=="__main__":
    paths={sha256(p.read_bytes()).hexdigest():p for p in Path(sys.argv[1]).rglob("*.mxl")}
    for case in load(ROOT/"logs/stage4.json"):
        d=DATA/case["id"]
        folder=d/"comparisons"/load(d/"comparison.json")["id"]
        src=folder/"audiveris.mxl"
        if not src.exists():
            src=paths[case["xml"]]
        print(d.name,supplement(folder,src.read_bytes()))
