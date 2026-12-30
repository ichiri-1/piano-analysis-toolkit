from collections import defaultdict
from fractions import Fraction as F

def recover(windows,bars):
    for m in {k[0] for k in windows}:
        pair=[windows[k] for k in [(m,0),(m,1)] if k in windows]
        if not pair:continue
        meter=pair[0][1]; heads=[r for es,_,_ in pair for x,d,ns in es for r in ns]
        groups=defaultdict(lambda:defaultdict(list))
        for r in heads:
            if r.get('beams') and r.get('stem','')!='':groups[str(r['beams']).split(';')[0]][r['stem']].append(r)
        proposals=defaultdict(set)
        for stems in groups.values():
            seq=sorted(stems.values(),key=lambda ns:min(r['x'] for r in ns))
            if len(seq)<3:continue
            if any(len({r['corrected_duration'] for r in ns})!=1 for ns in seq):continue
            ds=[F(ns[0]['corrected_duration']) for ns in seq]
            if any(d<=0 or d>F(1,2) for d in ds):continue
            offsets=[sum(ds[:j],F(0)) for j in range(len(ds))]
            anchors=[(j,F(r['onset'])-offsets[j]) for j,ns in enumerate(seq) for r in ns if r['onset']!='']
            if len({j for j,t in anchors})<2 or len({t for j,t in anchors})!=1:continue
            start=anchors[0][1]
            if start<0 or start+sum(ds)>meter:continue
            for ns,off in zip(seq,offsets):
                for r in ns:
                    if r['onset']=='':proposals[id(r)].add(start+off)
        for r in heads:
            ts=proposals[id(r)]
            if len(ts)==1:r.update(onset=str(next(iter(ts))),timeline_status='beam_duration_recovery_candidate')
