from fractions import Fraction as F

def solve_consensus(events,meter,limit=30000):
    # No forced grouping by x: nearby independent voices may be offset.
    # Enumerate contiguous voices, with known onsets as hard constraints.
    total=sum(e[1] for e in events)
    if not meter<total<=2*meter or len(events)>64:return None
    states={(F(0),F(0),F(-1),())}
    for x,d,ns in events:
        known={F(r['onset']) for r in ns if r.get('onset','')!=''}
        nxt=set()
        for a,b,last,h in states:
            for t,u in ((a,b),(b,a)):
                if t<last or t+d>meter or (known and known!={t}):continue
                nxt.add((*sorted((t+d,u)),t,h+(t,)))
        if not nxt or len(nxt)>limit:return None
        states=nxt
    answers=[h for a,b,t,h in states if b==meter]
    if not answers:return None
    return tuple(v[0] if len(set(v))==1 else None for v in zip(*answers))
