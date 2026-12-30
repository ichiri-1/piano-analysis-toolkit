"""両段の連桁をつないで1声部の拍を再構成。解が一意の小節だけを補正する。"""
from collections import defaultdict
from fractions import Fraction as F


def groups(rows, ids):
    stems=defaultdict(list)
    for i in ids:
        r=rows[i]
        stems[r["stem"] or "whole-"+r["x"]].append(i)
    result=[]
    for group in stems.values():
        durations={F(rows[i]["corrected_duration"]) for i in group}
        if len(durations)!=1:
            return []
        result.append((min(float(rows[i]["x"]) for i in group),durations.pop(),group))
    return sorted(result)


def sequence(events,meter,sp):
    t=F(0)
    starts={}
    for j,(x,d,ids) in enumerate(events):
        if d<=0 or (j and x-events[j-1][0]<.4*sp):
            return {}
        for i in ids:
            starts[i]=t
        t+=d
    return starts if t==meter else {}


def split(rows,ids,rests,sp,meter):
    beams=defaultdict(set)
    hand=lambda i:(int(rows[i]["staff"])-1)%2
    for i in ids:
        for b in filter(None,rows[i]["beams"].split(";")):
            beams[b].add(hand(i))
    shared={b for b,hands in beams.items() if len(hands)==2}
    if not shared:
        return
    bridge={i for i in ids if shared.intersection(rows[i]["beams"].split(";"))}
    # 挟まれた連桁に属する音符は同じリズム列として数える。
    for h in (0,1):
        lead=[i for i in ids if hand(i)==h or i in bridge]
        other=[i for i in ids if i not in lead]
        if not other:
            continue
        events=groups(rows,lead)
        if not events:
            continue
        pauses=lambda side:[(float(r["x"]),F(r["length"]),[]) for r in rests if int(r["staff"])==side+1]
        full=sorted(events+pauses(h))
        starts=sequence(full,meter,sp)
        if not starts:
            continue
        # 完全な対声部を優先。全音符は別声部として小節の先頭に固定する。
        sustained=[i for i in other if not rows[i]["stem"] and F(rows[i]["corrected_duration"])==meter]
        rem=groups(rows,[i for i in other if i not in sustained])
        if not rem:
            continue
        parallel=sequence(sorted(rem+pauses(1-h)),meter,sp)
        two_complete=bool(parallel)
        if not parallel:
            # 同じ横位置の音、または既知の拍と拍の間を過不足なく埋める連続音だけを許す。
            grid=[]
            t=F(0)
            for x,d,_ in full:
                grid.append((x,t))
                t+=d
            parallel={}
            pending=[]
            failed=False
            for x,d,group in sorted(rem+pauses(1-h))+[(float("inf"),0,[])]:
                anchors=[at for xx,at in grid if abs(x-xx)<.25*sp]
                if x==float("inf"):
                    anchors=[meter]
                if not anchors:
                    pending.append((x,d,group))
                    continue
                if len(anchors)!=1:
                    failed=True
                    break
                anchor=anchors[0]
                for xx,dd,gg in reversed(pending):
                    anchor-=dd
                    before=[t0 for x0,t0 in grid if x0<xx]
                    after=[t0 for x0,t0 in grid if x0>xx]
                    if not gg or not before or not before[-1]<anchor<(after[0] if after else meter):
                        failed=True
                        break
                    parallel.update(dict.fromkeys(gg,anchor))
                if failed:
                    break
                pending=[]
                parallel.update(dict.fromkeys(group,anchors[0]))
            if failed:
                continue
        proposed={**starts,**parallel,**dict.fromkeys(sustained,F(0))}
        if set(proposed)!=set(ids) or any(t<0 or t+F(rows[i]["corrected_duration"])>meter for i,t in proposed.items()):
            continue
        # 単声部・確定済みの時刻に反する解は採用しない。
        replaceable={"partial_cross_staff_candidate","cross_staff_anchor_candidate",
                     "exact_column_candidate","partial_voice_candidate"}
        # 両声部がそれぞれ全拍を満たし、旧時刻が連桁内で衝突している場合だけ再構成を優先。
        collision=any(a[2] and b[2] and rows[a[2][0]]["onset"] and rows[b[2][0]]["onset"]
                      and F(rows[a[2][0]]["onset"])+a[1]>F(rows[b[2][0]]["onset"])
                      for a,b in zip(full,full[1:]))
        if two_complete and collision:
            replaceable.update(("three_voice_candidate","beam_duration_recovery_candidate"))
        if any(rows[i]["onset"] and F(rows[i]["onset"])!=t and
               rows[i]["timeline_status"] not in replaceable
               for i,t in proposed.items()):
            continue
        yield proposed,lead,h


def directed(rows,ids,rests,sp,meter):
    # 反対向き声部の全休止が明示され、前後の発音位置をすべて保てる場合。
    for h in (0,1):
        part=[i for i in ids if (int(rows[i]["staff"])-1)%2==h]
        pauses=[(float(r["x"]),F(r["length"]),[]) for r in rests if int(r["staff"])==h+1]
        if not pauses or not part or not any(not rows[i]["onset"] for i in part):
            continue
        candidates=[]
        for direction in ("up","down"):
            line=[i for i in part if rows[i]["stem_direction"]==direction]
            if not line or any(not rows[i]["onset"] for i in part if i not in line):
                continue
            seq=groups(rows,line)
            if len(seq)<3:
                continue
            result=sequence(sorted(seq+pauses),meter,sp)
            if result and all(not rows[i]["onset"] or F(rows[i]["onset"])==t for i,t in result.items()):
                candidates.append(result)
        if len(candidates)==1:
            yield candidates[0]


def recover(rows,bars,rests,spacing):
    by_bar=defaultdict(list)
    pauses=defaultdict(list)
    info={int(b["measure"]):b for b in bars}
    for r in rests:
        pauses[int(r["measure"])].append(r)
    for i,r in enumerate(rows):
        if r["measure"] and r["staff"]:
            by_bar[int(r["measure"])].append(i)
    log=[]
    for m,ids in by_bar.items():
        if all(rows[i]["onset"] for i in ids) or any(not rows[i]["corrected_duration"] or
                rows[i].get("notation_kind") or rows[i].get("tremolo_role") for i in ids):
            continue
        page=int(info[m]["page"])
        sp=spacing.get((page,int(rows[ids[0]]["staff"])))
        if not sp or not info[m]["expected_quarters"]:
            continue
        args=rows,ids,pauses[m],sp,F(info[m]["expected_quarters"])
        solutions=list(split(*args))
        if len(solutions)==1:
            plan,line,h=solutions[0]
            for i in line:
                rows[i]["beam_voice_staff"]=str(h+1)
            kind="beam_voice"
        else:
            plan={i:t for candidate in directed(*args) for i,t in candidate.items()}
            kind="explicit_rest_voice"
        for i,t in plan.items():
            r=rows[i]
            if r["onset"]==str(t):
                continue
            d=r["corrected_duration"]
            log.append(dict(kind=kind,measure=m,page=page,hand=(int(r["staff"])-1)%2,
                            rows=[i],row=i,before=[r["onset"],d],after=[str(t),d]))
            r.update(onset=str(t),timeline_status=kind)
    return log
