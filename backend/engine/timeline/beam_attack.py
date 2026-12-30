from collections import defaultdict
from fractions import Fraction as F

def recover(rows,bars):
    # A long-duration head can participate in a beam attack sequence.
    # Preserve its sustain; infer missing attacks only from consecutive short
    # events with independent anchors, never from the long head's duration.
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:
        if not r.get('measure') or not r.get('staff') or not r.get('beams') or r.get('stem','')=='':continue
        for b in r['beams'].split(';'):
            groups[(r['page'],r['measure'],r['staff'],b,r.get('stem_direction'))][r['stem']].append(r)
    proposals=defaultdict(set)
    for key,stems in groups.items():
        seq=sorted(stems.values(),key=lambda ns:min(r['x'] for r in ns))
        if len(seq)<2:continue
        # Work on runs of ordinary short events, bounded by any long head.
        runs=[];run=[]
        for ns in seq:
            ds={F(r['corrected_duration']) for r in ns if r.get('corrected_duration')}
            if len(ds)!=1 or not 0<next(iter(ds))<=F(3,4):
                if run:runs.append(run);run=[]
            else:run.append((ns,next(iter(ds))))
        if run:runs.append(run)
        for run in runs:
            off=F(0); anchors=[]; positions=[]
            for ns,d in run:
                positions.append(off)
                anchors.extend((off,F(r['onset'])-off) for r in ns if r.get('onset')!='')
                off+=d
            if len({a for a,t in anchors})<1 or len({t for a,t in anchors})!=1:continue
            start=anchors[0][1]
            meters={F(b['expected_quarters']) for b in bars if b['measure']==key[1] and b['page']==key[0]}
            if len(meters)!=1 or start<0 or start+off>next(iter(meters)):continue
            for (ns,d),o in zip(run,positions):
                for r in ns:
                    if r['onset']=='':proposals[id(r)].add(start+o)
    for r in rows:
        ts=proposals.get(id(r),set())
        if len(ts)==1:r.update(onset=str(next(iter(ts))),timeline_status='beam_short_run_candidate')
