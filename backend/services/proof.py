"""原譜のページ描画と解析ID単位の手動修正。元の解析表は読み取り専用。"""
from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
from threading import Lock
from typing import Literal
import fitz
from pydantic import BaseModel, ConfigDict, Field

from .storage import load, read_table, save

_lock = Lock()


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    page: int = Field(ge=1)
    x: float = Field(ge=0, le=100000, allow_inf_nan=False)
    y: float = Field(ge=0, le=100000, allow_inf_nan=False)
    measure: int = Field(ge=1, le=2000)
    pitch: int = Field(ge=21, le=108)
    start: int = Field(ge=0, le=47)
    length: int = Field(ge=1, le=48)
    hand: int = Field(ge=0, le=1)
    voice: str = Field(max_length=20)
    tie: int | None = None


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=0)
    op: Literal["set","remove","reset","undo","redo"]
    row: int | None = None
    note: Note | None = None


class Conflict(Exception):
    pass


def journal(out):
    path = out/"corrections.json"
    if path.is_file():
        return load(path)
    return dict(version=0, changes={}, undo=[], redo=[], history=[])


def ticks(value):
    if value:
        n=Fraction(value)*12
        if n.denominator==1:
            return int(n)
    return None


def score(out):
    data = out/"performance.csv"
    rows = read_table(data if data.exists() else out/"sounding.csv")
    refs = load(out/"mapping.json")
    bars = read_table(out/"bars.csv")
    items=[]
    for i,r in enumerate(rows):
        if "attackRow" in refs[i]:
            continue
        # PDFの文字原点は符頭左端。音楽フォントの幅の半分だけ右へ寄せる。
        size=float(r.get("glyph_size") or 16)
        start,length=ticks(r["onset"]),ticks(r["corrected_duration"])
        if r.get("tuplet_ratio") and refs[i]["ticks"]:
            from .converter import event
            start,length=event(r)[:2]
        items.append(dict(row=i,page=int(r["page"]),measure=int(r["measure"] or 0),
                          x=float(r["x"])+.155*size,y=float(r["y"]),size=size,
                          pitch=int(r["sounding_pitch_candidate"] or 0),
                          hand=(int(r["staff"] or 1)-1)%2,staff=r["staff"],
                          start=start,length=length,
                          onset=r["onset"],duration=r["corrected_duration"],
                          shared=refs[i].get("sharedRow"),shift=int(r.get("octave_shift") or 0)))
    return dict(rows=items,order=load(out/"navigation.json")["playback_order"],
                measures=[dict(measure=int(b["measure"]),page=int(b["page"]),
                               system=int(b["system"]),left=float(b["left"]),right=float(b["right"]),
                               length=ticks(b["expected_quarters"])) for b in bars if int(b["staff"])==1],
                journal=journal(out))


def render(out, data, number):
    if sha256(data).hexdigest()!=load(out/"metadata.json")["sha256"]:
        raise Conflict("解析時と異なるPDFです。同じファイルを選んでください。")
    with fitz.open(stream=data,filetype="pdf") as doc:
        if not 1<=number<=doc.page_count:
            raise ValueError("指定ページがありません。")
        page=doc[number-1]
        page.set_rotation(0)
        w,h=page.rect.width,page.rect.height
        scale=min(4,3600/max(w,h))
        image=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
        return image.tobytes("png"), {"X-Score-Width":str(w),"X-Score-Height":str(h),
                                     "X-Score-Pages":str(doc.page_count)}


class Batch(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    version:int=Field(ge=0)
    rows:list[int]=Field(min_length=1,max_length=2000)


def record_batch(out,state,op,items):
    now=datetime.now(timezone.utc).isoformat()
    for item in items:
        key=str(item["row"])
        if item["after"] is None:
            state["changes"].pop(key,None)
        else:
            state["changes"][key]=item["after"]
    state["history"].append(dict(op=op,row=items[0]["row"],items=items,at=now))
    state["version"]+=1
    save(out/"corrections.json",state)
    return state


def apply_batch(out,report,request):
    with _lock:
        state=journal(out)
        if state["version"]!=request.version:
            raise Conflict("別画面で修正が保存されています。原譜を開き直してください。")
        ties=dict(report["ties"])
        hands={h["row"]:h["hand"] for h in report["hands"]}
        base=score(out)
        notes={n["row"]:n for n in base["rows"]}
        refs=load(out/"mapping.json")
        changes=state["changes"]
        used={v.get("tie") for v in changes.values()}
        voices={p["pdf"]["row"]:p["voiceCandidate"] for p in report["ledger"] if p.get("voiceCandidate")}
        pickup=load(out/"draft.json").get("pickup",0)
        items=[]
        if len(set(request.rows))!=len(request.rows):
            raise ValueError("候補が重複しています。")
        for i in request.rows:
            j=ties.get(i)
            if (i not in notes or not refs[i]["ticks"] or str(i) in changes or
                    (j is None and i not in hands) or (j is not None and
                    (j not in notes or str(j) in changes or j in used))):
                raise ValueError("変更済みまたは適用できない候補があります。")
            a=notes[i]
            if i in hands and i in used:
                raise ValueError("手動のタイに接続済みの手を変更できません。")
            if j is not None:
                b=notes[j]
                if (a["pitch"]!=b["pitch"] or a["hand"]!=b["hand"] or
                        len(refs[i]["ticks"])!=1 or refs[j]["ticks"]!=[refs[i]["ticks"][0]+a["length"]]):
                    raise ValueError("タイの接続条件を確認してください。")
                for key,v in changes.items():
                    if v.get("removed") or v["pitch"]!=a["pitch"]:
                        continue
                    for k,m in enumerate(base["order"]):
                        if m==v["measure"]:
                            x=k*48+v["start"]+(pickup if k==0 else 0)
                            if x<refs[j]["ticks"][0]+b["length"] and x+v["length"]>refs[i]["ticks"][0]:
                                raise ValueError("修正した同音とタイが重なります。")
            fields={k:a[k] for k in ("page","measure","x","y","pitch","start","length","hand")}
            if i in hands:
                fields["hand"]=hands[i]
            value=Note(**fields,voice=voices.get(i,"")[:20],tie=j).model_dump()
            items.append(dict(row=i,before=None,after=value,comparison=report["id"]))
        state["undo"].append(len(state["history"]))
        state["redo"]=[]
        return record_batch(out,state,"batch",items)


def apply(out, action):
    with _lock:
        state=journal(out)
        if action.version!=state["version"]:
            raise Conflict("別の画面で修正が保存されています。原譜を開き直してください。")
        changes=state["changes"]
        op=action.op
        if op in ("undo","redo"):
            if not state[op]:
                raise ValueError("戻せる変更がありません。")
            index=state[op].pop()
            state["redo" if op=="undo" else "undo"].append(index)
            old=state["history"][index]
            if "items" in old:
                items=old["items"]
                if op=="undo":
                    items=[dict(v,before=v["after"],after=v["before"]) for v in items]
                return record_batch(out,state,op,items)
            key=old["row"]
            after=old["before" if op=="undo" else "after"]
        else:
            key=action.row
            refs=load(out/"mapping.json")
            if key is None or key>=len(refs) or (key>=0 and "attackRow" in refs[key]):
                raise ValueError("対象の符頭を確認してください。")
            after=None
            if op=="set":
                note=action.note
                if note is None:
                    raise ValueError("修正する音を指定してください。")
                bars=read_table(out/"bars.csv")
                bar=next((b for b in bars if int(b["measure"])==note.measure),None)
                if not bar or int(bar["page"])!=note.page:
                    raise ValueError("原譜と同じページの小節を選んでください。")
                if key>=0 and int(refs[key]["page"])!=note.page:
                    raise ValueError("別のページに符頭を移動できません。")
                if note.start+note.length>ticks(bar["expected_quarters"]):
                    raise ValueError("音が小節を越えています。音価またはタイを確認してください。")
                if note.tie is not None and (note.tie==key or note.tie>=len(refs)):
                    raise ValueError("タイの接続先を確認してください。")
                after=note.model_dump()
            elif op=="remove" and key>=0:
                after={"removed":True}
            state["undo"].append(len(state["history"]))
            state["redo"]=[]
        before=changes.get(str(key))
        if before==after:
            raise ValueError("変更はありません。")
        if after is None:
            changes.pop(str(key),None)
        else:
            changes[str(key)]=after
        state["history"].append(dict(row=key,op=op,before=before,after=after,
                                     at=datetime.now(timezone.utc).isoformat()))
        state["version"]+=1
        save(out/"corrections.json",state)
        return state
