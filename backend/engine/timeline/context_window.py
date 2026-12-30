from fractions import Fraction as F
from collections import defaultdict

def pattern(events):
    # Match rhythmic structure, not pitches or absolute engraving width.
    return tuple((d,bool(ns)) for x,d,ns in events)

def known(events):
    out=[]
    for x,d,ns in events:
        ts={F(r['onset']) for r in ns if r['onset']!=''}
        if len(ts)!=1:return None
        out.append(ts.pop())
    return tuple(out)

def propose(events, before, after, meter):
    if not events or before is None or after is None:return None
    if any(not ns for x,d,ns in events):return None
    if pattern(events)!=pattern(before) or pattern(events)!=pattern(after):return None
    a,b=known(before),known(after)
    if a is None or a!=b:return None
    if any(t<0 or t+d>meter for (x,d,ns),t in zip(events,a)):return None
    if any(r['onset']!='' and F(r['onset'])!=t for (_,d,ns),t in zip(events,a) for r in ns):return None
    return a

def apply(windows):
    proposals=[]
    for (m,h),(events,meter,idx) in windows.items():
        if not any(r['onset']=='' for x,d,ns in events for r in ns):continue
        a=windows.get((m-1,h));b=windows.get((m+1,h))
        if not a or not b or a[1]!=meter or b[1]!=meter:continue
        times=propose(events,a[0],b[0],meter)
        if times is not None:proposals.append((events,times,idx))
    for events,times,idx in proposals:
        for (_,d,ns),t in zip(events,times):
            for r in ns:
                if r['onset']=='':r.update(onset=str(t),timeline_status='context_repeat_candidate')
    return [idx for _,_,idx in proposals]
