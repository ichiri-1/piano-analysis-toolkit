from fractions import Fraction as F
from collections import defaultdict

def recover(windows,bars):
    for (m,h),(events,meter,idx) in windows.items():
        if h!=0 or (m,1) not in windows: continue
        other,om,_=windows[m,1]
        if om!=meter: continue
        groups=defaultdict(list)
        for x,d,ns in events+other:
            for r in ns:
                if r.get('stem','')!='':groups[r['stem']].append((d,r))
        if not groups or any(len({d for d,r in g})!=1 for g in groups.values()):continue
        seq=sorted([(min(r['x'] for d,r in g),g[0][0], [r for d,r in g]) for g in groups.values()],key=lambda e:e[0])
        # A full-measure continuous cross-staff beamed chain, with no other notes.
        if sum(d for x,d,ns in seq)!=meter:continue
        if sum(len(ns) for x,d,ns in seq)!=sum(len(ns) for x,d,ns in events+other):continue
        if not any(not r['onset'] for x,d,ns in seq for r in ns):continue
        def beams(ns):return set.intersection(*(set(str(r.get('beams','')).split(';'))-{''} for r in ns))
        if any(not (beams(a[2]) & beams(b[2])) for a,b in zip(seq,seq[1:])):continue
        t=F(0); proposed=[]
        for x,d,ns in seq:
            proposed.extend((r,t) for r in ns);t+=d
        if any(r['onset'] and F(r['onset'])!=t for r,t in proposed):continue
        for r,t in proposed:
            if not r['onset']:r.update(onset=str(t),timeline_status='cross_staff_full_chain_candidate')
