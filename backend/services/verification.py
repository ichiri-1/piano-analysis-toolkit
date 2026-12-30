"""比較時の台帳を保持し、保存済みの修正だけを記譜順で再照合する。"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction as F
from hashlib import sha256
import json
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from . import proof
from .comparison import match
from .storage import load, read_table, save


class Decision(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid")
    version:int=Field(ge=0)
    revision:int=Field(ge=0)
    measure:int=Field(ge=1)
    status:Literal["checked","hold","open"]
    memo:str=Field(max_length=300,default="")


def progress(folder):
    p=folder/"checks.json"
    return load(p) if p.exists() else dict(revision=0,items={},history=[])


def fingerprints(out,journal):
    refs=load(out/"mapping.json")
    by_bar=defaultdict(dict)
    for key,change in journal["changes"].items():
        i=int(key)
        old=refs[i].get("measure") if i>=0 else None
        for m in (old,change.get("measure")):
            if m:
                by_bar[int(m)][key]=change
    # 連結先の変更も直前小節の確認に影響する。
    def digest(m):
        raw=json.dumps([by_bar.get(m,{}),by_bar.get(m+1,{})],sort_keys=True)
        return sha256(raw.encode()).hexdigest()
    return digest


def decide(out,folder,request):
    with proof._lock:
        state=proof.journal(out)
        current=progress(folder)
        if request.version!=state["version"] or request.revision!=current["revision"]:
            raise proof.Conflict("別画面で変更がありました。原譜を開き直してください。")
        m=request.measure
        if not any(int(b["measure"])==m for b in read_table(out/"bars.csv")):
            raise ValueError("原譜の小節を選択してください。")
        row=dict(status=request.status,memo=request.memo.strip(),version=state["version"],
                 at=datetime.now(timezone.utc).isoformat(),fingerprint=fingerprints(out,state)(m))
        current["items"][str(m)]=row
        current["history"].append(dict(row,measure=m))
        current["revision"]+=1
        save(folder/"checks.json",current)
        return dict(item=row,revision=current["revision"])


def mark_counts(out):
    result=defaultdict(Counter)
    path=out/"expression.json"
    if not path.exists():
        return result
    nav=load(out/"navigation.json")
    order=nav["playback_order"]
    first={}
    for j,m in enumerate(order):
        first.setdefault(m,j)
    for e in load(path)["events"]:
        kind=e["kind"]
        for t,key in ([(e["tick"],"pedal:start"),(e["end"]-1,"pedal:stop")] if kind=="pedal"
                      else [(e["tick"],"dynamic:"+e["value"] if kind=="dynamic" else kind)]):
            i=t//48
            if 0<=i<len(order) and first[order[i]]==i:
                result[order[i]][key]+=1
    for m in nav.get("starts",[]):
        result[int(m)]["repeat:forward"]+=1
    for m in nav.get("ends",{}):
        result[int(m)]["repeat:backward"]+=1
    return result


def rest_counts(rests):
    return Counter((int(r["staff"]),str(F(r["length"]))) for r in rests)


def corrected(a,change):
    return dict(a,pitch=change["pitch"],start=str(F(change["start"],12)),
                length=str(F(change["length"],12)),hand=change["hand"],voice=change["voice"])


def compare_symbols(a,b,raw,dotted,curves,change):
    codes=[]
    if not a or not b:
        return codes
    i=a["row"]
    if a["pitch"]!=b["pitch"]:
        if a["pitch"] and abs(a["pitch"]-b["pitch"])%12==0:
            codes.append("octave")
        elif raw.get("pitch_source")=="explicit" or b.get("accidental") or abs(a["pitch"]-b["pitch"])<=2:
            codes.append("accidental")
    if "dots" in b and raw:
        if ((raw.get("pitch_source")=="explicit")!=bool(b["accidental"]) or
                raw.get("alter_candidate") and F(raw["alter_candidate"])!=F(b["alter"])):
            codes.append("accidental")
        if dotted!=b["dots"]:
            codes.append("dots")
        d=F(raw["corrected_duration"] or 0)
        if bool(b["tuplet"])!=bool(raw.get("tuplet_ratio") or d.denominator%3==0):
            codes.append("tuplet")
    if a.get("voice") and a["voice"]!=b["voice"]:
        codes.append("voice")
    if a.get("hand") is not None and a["hand"]+1!=b["staff"]:
        codes.append("hand")
    if ("slur" in curves[i])!=b["slur"]:
        codes.append("slur")
    begin=change.get("tie") is not None if change else "begin" in curves[i]
    if begin!=b["begin"] or ("end" in curves[i])!=b["end"]:
        codes.append("tie")
    return list(dict.fromkeys(codes))


def audit(out,folder):
    report=load(folder/"report.json")
    with proof._lock:
        journal=proof.journal(out)
        saved=progress(folder)
    fingerprint=fingerprints(out,journal)
    changes=journal["changes"]
    extra=load(folder/"notation.json") if (folder/"notation.json").exists() else {}
    if extra.get("sha256")!=report["sha256"]:
        extra={}
    xml_marks=report.get("marks",extra.get("marks"))
    marks=mark_counts(out)
    rows=read_table(out/"performance.csv")
    mapping=load(out/"mapping.json")
    bars={int(b["measure"]):b for b in read_table(out/"bars.csv")}
    dots=Counter()
    for dot in read_table(out/"dots.csv") if (out/"dots.csv").exists() else []:
        if dot.get("status")=="candidate":
            for xy in set(dot.get("target_heads","").split(";")):
                dots[int(dot["measure"]),xy]+=1
    curves=defaultdict(set)
    for edge in read_table(out/"curves.csv"):
        if edge["flags"] or edge["kind"] not in ("tie","slur"):
            continue
        i,j=int(edge["source"]),int(edge["target"])
        if edge["kind"]=="slur":
            curves[i].add("slur")
            curves[j].add("slur")
        elif str(i) not in changes:
            curves[i].add("begin")
            curves[j].add("end")
    for key,v in changes.items():
        if v.get("tie") is not None:
            curves[v["tie"]].add("end")
    before={}
    pdf=defaultdict(list)
    xml=defaultdict(list)
    original=Counter()
    touched=set()
    for pair in report["ledger"]:
        m=pair["measure"]
        a,b=pair["pdf"],pair["xml"]
        if b:
            xml[m].append(dict(b,**extra.get("notes",{}).get(str(b["index"]),{})))
        original[m]+=bool(pair["diff"])
        if not a:
            continue
        i=a["row"]
        before[i]=pair
        if str(i) in changes:
            touched.add(m)
        else:
            pdf[m].append(a)
    for k,v in changes.items():
        if v.get("removed"):
            continue
        i=int(k)
        base=before[i]["pdf"] if i in before else dict(row=i,staff=None,grace=False)
        pdf[v["measure"]].append(corrected(base,v))
        touched.add(v["measure"])
    proposals={i:j for i,j in report["ties"] if str(i) not in changes and str(j) not in changes}
    hands={v["row"]:v["hand"] for v in report["hands"]}
    result=[]
    for group in report["measures"]:
        m,k=group["measure"],group["xmlMeasure"]
        if not m:
            continue
        state=saved["items"].get(str(m),{})
        status=state.get("status","open")
        if status!="open" and state.get("fingerprint")!=fingerprint(m):
            status="stale"
        reasons=set()
        detail=[]
        if group["alignment"] or group["pdfProblems"] or group["xmlProblems"]:
            reasons.add("structure")
        if group.get("voiceConflicts"):
            reasons.add("voice")
        if rest_counts(group["rests"])!=rest_counts(group["xmlRests"]):
            reasons.add("rest")
        evidence=[]
        if xml_marks is not None and k and (out/"expression.json").exists():
            left,right=marks[m].copy(),Counter(xml_marks[k-1])
            for name in ("slur","tempo","rit","reset","accel","repeat"):
                left.pop(name,None)
            for key in sorted(left.keys()|right.keys()):
                if left[key]!=right[key]:
                    reasons.add({"dynamic":"dynamic","pedal":"pedal","repeat":"repeat",
                                 "crescendo":"dynamic","diminuendo":"dynamic"}.get(key.split(":")[0],"art"))
                    evidence.append([key,left[key],right[key]])
        diffs=0
        introduced=0
        unpaired={p["xml"]["index"] for p in report["ledger"][group["fromRow"]:group["toRow"]] if not p["pdf"]}
        for a,b,diff in match(pdf[m],xml[m]):
            i=a["row"] if a else None
            raw=rows[i] if i is not None and i>=0 else {}
            change=changes.get(str(i))
            flags=compare_symbols(a,b,raw,dots[m,raw.get("x","")+":"+raw.get("y","")],curves,change)
            diffs+=bool(diff)
            if i in hands and (not change or change["hand"]!=hands[i]):
                flags.append("hand")
            codes=list(dict.fromkeys(diff+flags))
            reasons.update(codes)
            previous=before.get(i,{})
            prior=previous.get("diff",[]) if a else (["xml"] if b["index"] in unpaired else [])
            new=[key for key in diff if key not in prior]
            introduced+=bool(new)
            if b and a and not codes and not a["grace"] and not group["alignment"] and not group["xmlProblems"]:
                confidence="高信頼"
            elif not a or not b or not a["start"] or not a["length"] or not a["pitch"]:
                confidence="未確認"
            elif codes:
                confidence="複数解釈"
            else:
                confidence="推定"
            automatic=confidence
            if status=="checked":
                confidence="確認済み"
            ref=mapping[i] if i is not None and i>=0 else {}
            detail.append(dict(row=i,primary=ref.get("attackRow",i),xml=b["index"] if b else None,
                               diff=codes,introduced=new,automatic=automatic,original=previous.get("diff",[]),confidence=confidence,
                               hand=hands.get(i),tie=proposals.get(i)))
        for i,pair in before.items() if m in touched else []:
            if pair["measure"]==m and str(i) in changes and changes[str(i)].get("measure")!=m:
                detail.append(dict(row=i,primary=i,xml=None,automatic="未確認",diff=["removed"],original=pair["diff"],
                                   confidence="確認済み" if status=="checked" else "未確認"))
                reasons.add("removed")
        result.append(dict(measure=m,page=int(bars[m]["page"]),status=status,memo=state.get("memo",""),
                           before=original[m],after=diffs,introduced=introduced,reasons=sorted(reasons),marks=evidence,entries=detail,
                           edited=m in touched))
    return dict(version=journal["version"],revision=saved["revision"],measures=result,
                history=saved["history"],extended=xml_marks is not None,
                xmlOnlyBars=[g["xmlMeasure"] for g in report["measures"] if not g["measure"]],
                pdf=report["pdfSha256"],xml=report["sha256"],comparison=report["id"])
