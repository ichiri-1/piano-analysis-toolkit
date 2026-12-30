from fractions import Fraction as F
from collections import defaultdict

def recover(windows,bars):
    for (m,h),(events,meter,idx) in windows.items():
        heads=[r for _,_,ns in events for r in ns]
        if not any(not r['onset'] for r in heads):continue
        if {r.get('stem_direction') for r in heads} < {'up','down'}:continue
        for direction in ('up','down'):
            stems=defaultdict(list)
            for r in heads:
                if r.get('stem_direction')==direction and r.get('stem','')!='':stems[r['stem']].append(r)
            seq=sorted(stems.values(),key=lambda ns:min(r['x'] for r in ns))
            if len(seq)<3 or any(len({r['corrected_duration'] for r in ns})!=1 for ns in seq):continue
            ds=[F(ns[0]['corrected_duration']) for ns in seq]
            if any(d<=0 for d in ds) or sum(ds)!=meter:continue
            ts=[sum(ds[:j],F(0)) for j in range(len(ds))]
            anchors=[j for j,ns in enumerate(seq) if any(r['onset'] for r in ns)]
            if len(anchors)<2 or any(F(r['onset'])!=t for ns,t in zip(seq,ts) for r in ns if r['onset']):continue
            for ns,t in zip(seq,ts):
                for r in ns:
                    if not r['onset']:r.update(onset=str(t),timeline_status='full_direction_voice_candidate')
