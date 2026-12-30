from fractions import Fraction as F
from itertools import product

def solve_directed(events,meter):
    # Stem side is evidence for two voices only when both directions occur.
    dirs=[]
    for x,d,ns in events:
        v={r.get('stem_direction') for r in ns}-{None,''}
        if len(v)>1:return None
        dirs.append(next(iter(v)) if v else '')
    if not {'up','down'}<=set(dirs) or not meter<sum(e[1] for e in events)<=2*meter:return None
    groups=[]
    for i,e in enumerate(events):
        if groups and e[0]-events[groups[-1][0]][0]<=1.2:groups[-1].append(i)
        else:groups.append([i])
    if any(len(g)>2 for g in groups):return None
    states={(F(0),F(0),F(-1),())}
    for g in groups:
        nxt=set()
        choices=[(0,) if dirs[i]=='up' else (1,) if dirs[i]=='down' else (0,1) for i in g]
        for a,b,last,h in states:
            for vs in product(*choices):
                if len(set(vs))!=len(vs):continue
                c=[a,b];t=c[vs[0]]
                if t<last or any(c[v]!=t for v in vs):continue
                if any(r.get('onset','')!='' and F(r['onset'])!=t for i in g for r in events[i][2]):continue
                for i,v in zip(g,vs):c[v]+=events[i][1]
                if max(c)<=meter:nxt.add((*c,t,h+(t,)*len(g)))
        states=nxt
        if not states or len(states)>20000:return None
    answers={h for a,b,t,h in states if max(a,b)==meter}
    return next(iter(answers)) if len(answers)==1 else None
