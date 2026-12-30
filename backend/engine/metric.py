"""Recover missing time anchors from cross-staff beams and printed triplets."""
from collections import defaultdict
from fractions import Fraction as F

import fitz


def evidence(pdf):
    marks = defaultdict(list)
    with fitz.open(pdf) as doc:
        for page in doc:
            for s in page.get_texttrace():
                for c, _, (x,y), _ in s["chars"]:
                    if c in (51,0xe883,0xe4e5):
                        marks[page.number+1].append((c,x,y))
    return marks


def beam_ids(r):
    return set(filter(None,str(r.get("beams","")).split(";")))


def columns(rows, ids, tolerance):
    groups = []
    for i in sorted(ids, key=lambda i:float(rows[i]["x"])):
        if not groups or float(rows[i]["x"])-float(rows[groups[-1][0]]["x"])>tolerance:
            groups.append([])
        groups[-1].append(i)
    return groups


def cross_beam(rows, ids, sp, meter, marks):
    beams = defaultdict(set)
    for i in ids:
        for beam in beam_ids(rows[i]):
            beams[beam].add(rows[i]["staff"])
    if not any(len(staves)==2 for staves in beams.values()):
        return {}
    cols = columns(rows,ids,sp*.15)
    steps = [min(F(rows[i]["corrected_duration"]) for i in col) for col in cols]
    leading = meter-sum(steps)
    if leading:
        # A missing first beat must have an explicit rest and an independent later anchor.
        first = rows[cols[0][0]]
        if (leading!=1 or not any(rows[i]["onset"] for i in ids)
            or not any(c==0xe4e5 and x<float(first["x"]) and abs(y-float(first["y"]))<4*sp
                       for c,x,y in marks)):
            return {}
    times, t = {}, leading
    for col, step in zip(cols,steps):
        for i in col:
            if rows[i]["onset"] and F(rows[i]["onset"])!=t:
                return {}
            times[i]=t
        t+=step
    grid=set(times.values())|{meter}
    if any(times[i]+F(rows[i]["corrected_duration"]) not in grid for i in ids):
        return {}
    # The same beam must not jump over a column or share two distinct attack times.
    for beam,staves in beams.items():
        if len(staves)<2:
            continue
        slots = [j for j,col in enumerate(cols) if any(beam in beam_ids(rows[i]) for i in col)]
        if len(slots)!=slots[-1]-slots[0]+1:
            return {}
    return {i:(times[i],F(rows[i]["corrected_duration"])) for i in ids}


def triplets(rows, ids, sp, meter, marks, anchors):
    # Require a three-stem secondary beam, a digit 3, full measure and other-hand alignment.
    if not anchors or not all(beam_ids(rows[i]) for i in ids):
        return {}
    cols = columns(rows,ids,sp*.15)
    groups = defaultdict(list)
    for j,col in enumerate(cols):
        if len({rows[i]["stem"] for i in col})!=1:
            return {}
        for beam in beam_ids(rows[col[0]]):
            groups[beam].append(j)
    triplet = set()
    for slots in groups.values():
        if len(slots)!=3 or slots[-1]-slots[0]!=2:
            continue
        ns=[rows[i] for j in slots for i in cols[j]]
        if not all(len(beam_ids(n))==2 and n["duration_candidate"]=="1/4" for n in ns):
            continue
        mid = float(rows[cols[slots[1]][0]]["x"])
        if any(c in (51,0xe883) and abs(x-mid)<sp and min(abs(y-float(n["y"])) for n in ns)<11*sp
               for c,x,y in marks):
            triplet.update(slots)
    if not triplet:
        return {}
    t=F(0)
    result={}
    matches=set()
    for j,col in enumerate(cols):
        lengths={F(rows[i]["corrected_duration"]) for i in col}
        if len(lengths)!=1:
            return {}
        length=F(1,6) if j in triplet else lengths.pop()
        for i in col:
            for ref in anchors:
                if abs(float(ref["x"])-float(rows[i]["x"]))<sp*.15 and ref["onset"]:
                    if F(ref["onset"])!=t:
                        return {}
                    matches.add(t)
            result[i]=t,length
        t+=length
    return result if len(matches)>=4 and t==meter else {}


def recover(rows, bars, spacings, symbols):
    groups=defaultdict(list)
    for i,r in enumerate(rows):
        if r.get("measure") and r.get("staff"):
            groups[int(r["measure"])].append(i)
    info={int(b["measure"]):b for b in bars}
    changes=[]
    for m,ids in groups.items():
        if all(rows[i]["onset"] for i in ids):
            continue
        if any(not rows[i]["corrected_duration"] or rows[i].get("notation_kind")
               or rows[i].get("shared_stem_split") or rows[i].get("tremolo_role") for i in ids):
            continue
        bar=info[m]
        page=int(bar["page"])
        sp=spacings.get((page,int(rows[ids[0]]["staff"])))
        if not sp or not bar["expected_quarters"]:
            continue
        meter=F(bar["expected_quarters"])
        marks=[mark for mark in symbols.get(page,[]) if float(bar["left"])<=mark[1]<float(bar["right"])]
        proposal=cross_beam(rows,ids,sp,meter,marks)
        kind="cross_beam"
        if not proposal:
            for hand in (0,1):
                part=[i for i in ids if (int(rows[i]["staff"])-1)%2==hand]
                if all(rows[i]["onset"] for i in part):
                    continue
                anchors=[rows[i] for i in ids if i not in part and rows[i]["timeline_status"]=="single_voice_meter_candidate"]
                proposal=triplets(rows,part,sp,meter,marks,anchors)
                if proposal:
                    kind="triplet_beam"
                    break
        for i,(start,length) in proposal.items():
            r=rows[i]
            before=[r["onset"],r["corrected_duration"]]
            after=[str(start),str(length)]
            if before!=after:
                changes.append(dict(kind=kind,measure=m,page=page,hand=(int(r["staff"])-1)%2,
                                    row=i,rows=[i],before=before,after=after))
                r.update(onset=after[0],corrected_duration=after[1],timeline_status=kind)
    return changes
