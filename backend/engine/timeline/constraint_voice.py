from fractions import Fraction as F
from collections import defaultdict

def solve(events,meter,limit=150000):
    # Rebuild chords by stem, retaining recognized rests and exact durations.
    groups=defaultdict(list); es=[]
    for x,d,ns in events:
        if not ns: es.append((x,d,ns)); continue
        for r in ns:
            if r.get('stem','')!='': groups[r['stem']].append((d,r))
            else: es.append((r['x'],d,[r]))
    for g in groups.values():
        if len({d for d,r in g})!=1:return None
        es.append((min(r['x'] for d,r in g),g[0][0],[r for d,r in g]))
    es.sort(key=lambda e:e[0]); total=sum(d for x,d,ns in es)
    if not meter<=total<=3*meter:return None
    if sum(bool(r.get('onset')) for x,d,ns in es for r in ns)<2:return None
    answers=[]; visits=0; aborted=False
    # Beam membership constrains voice identity and consecutive timing.
    beamsets=[set.intersection(*(set(str(r.get('beams','')).split(';'))- {''} for r in ns)) if ns else set() for x,d,ns in es]
    prev={}; links={}
    for i,bs in enumerate(beamsets):
        ps={prev[b] for b in bs if b in prev}
        if len(ps)==1:links[i]=next(iter(ps))
        for b in bs:prev[b]=i
    def dfs(i,ends,hist,vs):
        nonlocal visits,aborted
        visits+=1
        if visits>limit:aborted=True;return
        if i==len(es):
            if max(ends)==meter:answers.append(tuple(hist))
            return
        x,d,ns=es[i]; known={F(r['onset']) for r in ns if r.get('onset')!=''}
        for v,t in enumerate(ends):
            if t+d>meter or (known and known!={t}):continue
            if i and x-es[i-1][0]>1.2 and t<hist[-1]:continue
            if any(es[j][0]<x-1.2 and hist[j]>t for j in range(i)):continue
            if i in links:
                j=links[i]
                if vs[j]!=v or t!=hist[j]+es[j][1]:continue
            dfs(i+1,ends[:v]+(t+d,)+ends[v+1:],hist+[t],vs+[v])
            if aborted:return
    for n in (1,2,3):
        if total>n*meter:continue
        dfs(0,(F(0),)*n,[],[])
        if aborted:return None
    if not answers:return None
    return [(ns,ts[0]) for (x,d,ns),ts in zip(es,zip(*answers)) if len(set(ts))==1]

def recover(windows,bars):
    for key,(events,meter,idx) in windows.items():
        if not any(not r['onset'] for x,d,ns in events for r in ns):continue
        result=solve(events,meter)
        if result is None:continue
        for ns,t in result:
            for r in ns:
                if not r['onset']:r.update(onset=str(t),timeline_status='constraint_voice_candidate')
