from fractions import Fraction as F
from collections import defaultdict
from rest_dp import solve

def recover(windows,bars):
    for (m,h),(events,meter,idx) in windows.items():
        if not any(not r['onset'] for x,d,ns in events for r in ns):continue
        stems=defaultdict(list); rests=[]
        for x,d,ns in events:
            if not ns:rests.append((x,d,[]));continue
            for r in ns:
                if r.get('stem','')!='':stems[r['stem']].append((d,r))
        if any(len({d for d,r in g})!=1 for g in stems.values()):continue
        groups=[(min(r['x'] for d,r in g),g[0][0],[r for d,r in g]) for g in stems.values()]
        for direction in ('up','down'):
            seq=[e for e in groups if all(r.get('stem_direction')==direction for r in e[2])]
            if len({F(r['onset']) for x,d,ns in seq for r in ns if r['onset']})<2:continue
            if not any(not r['onset'] for x,d,ns in seq for r in ns):continue
            ans=solve([(x,d,0,ns) for x,d,ns in seq]+[(x,d,None,[]) for x,d,ns in rests],meter)
            if not ans:continue
            for x,d,ns in seq:
                for r in ns:
                    ts=ans.get(id(r),set())
                    if not r['onset'] and len(ts)==1:r.update(onset=str(next(iter(ts))),timeline_status='direction_rest_subset_candidate')
