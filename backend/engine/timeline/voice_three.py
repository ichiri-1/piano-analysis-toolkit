from fractions import Fraction as F

def solve_three(events,meter,limit=30000):
    total=sum(e[1] for e in events)
    if not 2*meter<total<=3*meter or len(events)>64:return None
    states={((F(0),)*3,F(-1),())}
    for x,d,ns in events:
        known={F(r['onset']) for r in ns if r.get('onset','')!=''}
        nxt=set()
        for ends,last,h in states:
            for i,t in enumerate(ends):
                if t<last or t+d>meter or (known and known!={t}):continue
                nxt.add((tuple(sorted(ends[:i]+(t+d,)+ends[i+1:])),t,h+(t,)))
                if len(nxt)>limit:return None
        if not nxt:return None
        states=nxt
    answers=[h for ends,t,h in states if ends[-1]==meter]
    if not answers:return None
    return tuple(v[0] if len(set(v))==1 else None for v in zip(*answers))
