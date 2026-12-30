from fractions import Fraction as F
from collections import defaultdict

def recover(windows,bars):
    for (m,h),(events,meter,idx) in windows.items():
        groups=defaultdict(list)
        for x,d,ns in events:
            for r in ns:
                if r.get('stem','')!='':groups[r['stem']].append(r)
        known=[]; missing=[]
        for g in groups.values():
            ds={r.get('stem_direction') for r in g}; ts={F(r['onset']) for r in g if r['onset']}; dur={F(r['corrected_duration']) for r in g if r.get('corrected_duration')}
            if len(ds)!=1 or len(dur)!=1 or len(ts)>1:continue
            e=(min(r['x'] for r in g),next(iter(ds)),next(iter(dur)),g)
            if ts:known.append((*e,next(iter(ts))))
            else:missing.append(e)
        # Repeated collision displacement, opposite stems, distinct anchors.
        singles=defaultdict(set)
        hypotheses=defaultdict(list)
        for x,s,d,g in missing:
            for a,ss,dd,gg,t in known:
                if s not in ('up','down') or ss==s or ss not in ('up','down'):continue
                dx=x-a; size=float(g[0].get('glyph_size') or 16)
                if not .20*size<=abs(dx)<=.45*size or t+d>meter:continue
                # An adjacent diatonic second forces horizontal displacement.
                # Require a unique opposite-stem anchor and a metrical endpoint.
                if dx>0 and .25*size<=dx<=.32*size and any(
                    str(u.get('step','')) and str(v.get('step','')) and
                    abs(int(u['step'])-int(v['step']))==1 for u in g for v in gg):
                    if t+d<=meter:
                        singles[id(g)].add(t)
                hypotheses[(s,round(dx/size,3))].append((g,t,d))
        candidates=defaultdict(set)
        for (s,dx),items in hypotheses.items():
            if len({id(g[0]) for g,t,d in items})<2 or len({t for g,t,d in items})<2:continue
            if len({id(g[0]) for g,t,d in items})!=len(items):continue
            seq=sorted([(t,d) for g,t,d in items]+[(t,d) for x,ss,d,g,t in known if ss==s])
            if any(t+d>u for (t,d),(u,e) in zip(seq,seq[1:])):continue
            # A repeated displacement is evidence, not a proof of voice identity.
            for g,t,d in items:
                for r in g:candidates[id(r)].add(t)
        for x,s,d,g in missing:
            if len(singles[id(g)])!=1 or any(candidates[id(r)] for r in g):continue
            t=next(iter(singles[id(g)]))
            if any(ss==s and t<u+dd and u<t+d for a,ss,dd,gg,u in known):continue
            if any(ss==s and gg is not g and any(t<u+dd and u<t+d for u in singles[id(gg)]) for a,ss,dd,gg in missing):continue
            for r in g:r.update(onset=str(t),timeline_status='adjacent_second_offset_candidate')
        for g in groups.values():
            for r in g:
                ts=candidates[id(r)]
                if not r['onset'] and len(ts)==1:r.update(onset=str(next(iter(ts))),timeline_status='repeated_collision_offset_candidate')
