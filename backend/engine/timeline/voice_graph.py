from fractions import Fraction as F

def solve(events, meter=F(4)):
    '''Conservative two-voice solver: simultaneous geometric columns, independent clocks.
    Require both voices to fill the bar, no implicit gaps, unique onset vector.
    Events: (x, duration, notes). No proportional x-to-time conversion.'''
    if not events or len(events)>32 or sum(e[1] for e in events)!=2*meter:return None
    groups=[]
    for i,e in enumerate(events):
        if groups and e[0]-events[groups[-1][0]][0]<=1.2:groups[-1].append(i)
        else:groups.append([i])
    if any(len(g)>2 for g in groups):return None
    states={(F(0),F(0),F(0),())};
    for g in groups:
        nxt=set()
        for a,b,last,history in states:
            for v in (0,1):
                clocks=[a,b]; t=clocks[v]
                if t<last or (len(g)==2 and clocks[1-v]!=t):continue
                if len(g)==1 and history and t==last:continue
                clocks[v]+=events[g[0]][1]
                if len(g)==2:clocks[1-v]+=events[g[1]][1]
                if max(clocks)<=meter:nxt.add((clocks[0],clocks[1],t,history+(t,)*len(g)))
        states=nxt
        if not states or len(states)>20000:return None
    answers={h for a,b,t,h in states if a==b==meter}
    return next(iter(answers)) if len(answers)==1 else None
