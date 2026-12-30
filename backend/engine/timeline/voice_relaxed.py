from fractions import Fraction as F

def solve_relaxed(events,meter):
    # Two independent contiguous voices; either may end early. No invented onset gaps.
    if not events or len(events)>64 or not meter<sum(e[1] for e in events)<=2*meter:return None
    groups=[]
    for i,e in enumerate(events):
        if groups and e[0]-events[groups[-1][0]][0]<=1.2:groups[-1].append(i)
        else:groups.append([i])
    if any(len(g)>2 for g in groups):return None
    states={(F(0),F(0),F(-1),())}
    for g in groups:
        nxt=set()
        for a,b,last,h in states:
            for v in (0,1):
                c=[a,b];t=c[v]
                if t<=last or (len(g)==2 and c[1-v]!=t):continue
                c[v]+=events[g[0]][1]
                if len(g)==2:c[1-v]+=events[g[1]][1]
                if max(c)<=meter:nxt.add((*sorted(c),t,h+(t,)*len(g)))
        states=nxt
        if not states or len(states)>20000:return None
    answers={h for a,b,t,h in states if b==meter}
    return next(iter(answers)) if len(answers)==1 else None
