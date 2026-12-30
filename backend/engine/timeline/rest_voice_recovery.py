from fractions import Fraction as F
from rest_dp import solve

def recover(windows,bars):
    for (m,h),(events,meter,idx) in windows.items():
        if not any(not r['onset'] for _,_,ns in events for r in ns): continue
        # Rebuild chords by actual stem, not horizontal coincidence.
        from collections import defaultdict
        stems=defaultdict(list); rebuilt=[]
        for x,d,ns in events:
            if not ns: rebuilt.append((x,d,ns));continue
            for r in ns:
                if r.get('stem','')=='': rebuilt.append((r['x'],d,[r]))
                else: stems[r['stem']].append((d,r))
        if any(len({d for d,r in g})!=1 for g in stems.values()):continue
        rebuilt.extend((min(r['x'] for d,r in g),g[0][0],[r for d,r in g]) for g in stems.values())
        voices=[[],[]]; rests=[]; valid=True
        for x,d,ns in rebuilt:
            if not ns: rests.append((x,d,ns)); continue
            dirs={r.get('stem_direction') for r in ns}
            if len(dirs)!=1 or not dirs <= {'up','down'}: valid=False;break
            voices[0 if 'up' in dirs else 1].append((x,d,ns))
        if not valid or not rests or not all(voices):continue
        if any(sum(bool(r['onset']) for _,_,ns in v for r in ns)<2 for v in voices):continue
        ans=solve([(x,d,i,ns) for i,v in enumerate(voices) for x,d,ns in v]+[(x,d,None,[]) for x,d,ns in rests],meter,voices=2)
        if not ans:continue
        for _,_,ns in events:
            for r in ns:
                ts=ans.get(id(r),set())
                if not r['onset'] and len(ts)==1:r.update(onset=str(next(iter(ts))),timeline_status='rest_voice_consensus_candidate')
