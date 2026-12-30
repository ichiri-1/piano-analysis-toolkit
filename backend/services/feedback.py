"""保存中の差分だけを集計。別の曲や曖昧な座標への転用は行わない。"""
from collections import Counter, defaultdict
from . import proof
from .storage import load, read_table

FIELDS=("measure","pitch","start","length","hand")


def indexed(out):
    raw=out/"performance.csv"
    rows=read_table(raw if raw.exists() else out/"sounding.csv")
    notes={}
    ids=defaultdict(list)
    for item in proof.score(out)["rows"]:
        i=item["row"]
        r=rows[i]
        key=(item["page"],round(float(r["x"]),3),round(float(r["y"]),3),
             r.get("staff"),r.get("code"),r.get("stem_direction"))
        notes[i]=(key,item,r.get("timeline_status",""))
        ids[key].append(i)
    return notes,ids


def report(out,data):
    sha=load(out/"metadata.json")["sha256"]
    current=proof.journal(out)["changes"]
    totals,reasons=Counter(),Counter()
    examples=defaultdict(list)
    files=changes=0
    for path in data.glob("*/corrections.json"):
        source=path.parent
        active=proof.journal(source)["changes"]
        if not active:
            continue
        meta=load(source/"metadata.json")
        if meta["status"]!="complete":
            continue
        files+=1
        changes+=len(active)
        old,ids=indexed(source)
        for k,change in active.items():
            i=int(k)
            if i<0 or change.get("removed"):
                totals["added" if i<0 else "removed"]+=1
                continue
            if i not in old:
                continue
            key,base,status=old[i]
            diff={f:change[f] for f in FIELDS if change[f]!=base[f]}
            totals.update(diff.keys())
            if change.get("tie") is not None:
                totals["tie"]+=1
            if change.get("voice"):
                totals["voice"]+=1
            if diff:
                reasons[status]+=1
            if source!=out and sha==meta["sha256"] and len(ids[key])==1 and diff:
                examples[key].append((source.name,change,diff))
    suggestions=[]
    conflicts=matched=0
    if examples:
        now,ids=indexed(out)
        for key,items in examples.items():
            if len(ids[key])!=1:
                continue
            row=ids[key][0]
            if str(row) in current:
                continue
            _,base,status=now[row]
            if len({tuple(note[f] for f in FIELDS) for _,note,_ in items})!=1:
                conflicts+=1
                continue
            patch={field:v for _,_,diff in items for field,v in diff.items() if v!=base[field]}
            if not patch:
                matched+=1
                continue
            suggestions.append(dict(row=row,page=base["page"],measure=base["measure"],
                                    patch=patch,sources=sorted(name for name,_,_ in items)))
    return dict(files=files,changes=changes,fields=dict(totals),statuses=dict(reasons),
                conflicts=conflicts,matched=matched,suggestions=sorted(suggestions,key=lambda e:(e["measure"],e["row"])))
