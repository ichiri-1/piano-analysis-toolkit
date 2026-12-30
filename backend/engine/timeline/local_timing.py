"""Recover candidates from exact durations, beam links and independent time bounds."""
from fractions import Fraction as F
from collections import defaultdict
from statistics import median

def recover(windows,bars):
    for (m,h),(events,meter,_) in windows.items():
        groups=defaultdict(list)
        for x,d,ns in events:
            for r in ns:
                if r.get('stem','')!='':groups[r['stem']].append(r)
        def event(g):
            ds={r['corrected_duration'] for r in g}
            dirs={r.get('stem_direction') for r in g}
            ts={F(r['onset']) for r in g if r['onset']!=''}
            if len(ds)!=1 or '' in ds or len(dirs)!=1 or len(ts)>1:return None
            return (min(r['x'] for r in g),F(next(iter(ds))),next(iter(dirs)),next(iter(ts)) if ts else None,g)
        seq=sorted([v for g in groups.values() if (v:=event(g)) is not None],key=lambda e:e[0])
        if not any(t is None for x,d,s,t,g in seq):continue
        other=windows.get((m,1-h))
        if not other:continue
        anchors=[(r['x'],F(r['onset'])) for x,d,ns in other[0] for r in ns if r['onset']!='']
        if not anchors:continue
        known=[e for e in seq if e[3] is not None]
        sp=median([float(r['glyph_size'])/4 for e in seq for r in e[4] if r.get('glyph_size')] or [5])
        # Build runs of still-unassigned connected stems, and isolated stems.
        unknown=[e for e in seq if e[3] is None]
        runs=[]
        def beams(e):return set.intersection(*(set(r.get('beams','').split(';'))-{''} for r in e[4]))
        for e in unknown:
            if runs and e[2]==runs[-1][-1][2] and beams(e)&beams(runs[-1][-1]):runs[-1].append(e)
            else:runs.append([e])
        proposals=[]
        for run in runs:
            x,d,s,_,g=run[0];last=run[-1][0];D=sum(e[1] for e in run)
            same=[e for e in known if e[2]==s]
            left=[e for e in same if e[0]<x];right=[e for e in same if e[0]>last]
            p=left[-1] if left else None;q=right[0] if right else None
            rest_x=[a for a,b,ns in events if not ns]
            opts=set()
            if p and not any(p[0]<a<x for a in rest_x):opts.add(p[3]+p[1])
            if q and not any(last<a<q[0] for a in rest_x):opts.add(q[3]-D)
            # Independent vertical alignment with scale-relative tolerance.
            exact={t for a,t in anchors if abs(a-x)<.5*sp}
            if len(exact)==1:opts|=exact
            # Reject if known note of this direction intervenes in the run.
            if any(x<e[0]<last for e in same):continue
            valid=set()
            for t in opts:
                if t<0 or t+D>meter:continue
                if p and p[3]+p[1]>t:continue
                if q and t+D>q[3]:continue
                lt=[b for a,b in anchors if a<x-.5*sp]
                rt=[b for a,b in anchors if a>last+.5*sp]
                if (lt and max(lt)>t) or (rt and min(rt)<t+D-run[-1][1]):continue
                if exact and t not in exact:continue
                # Require corroboration: opposite staff alignment, bar end, or exact ending at next same-direction note.
                if not(exact or t+D==meter or (q and t+D==q[3])):continue
                valid.add(t)
            if len(valid)==1:proposals.append((run,valid.pop()))
        for run,t in proposals:
            for x,d,s,_,g in run:
                for r in g:
                    if not r['onset']:r.update(onset=str(t),timeline_status='local_duration_bounds_candidate')
                t+=d

def revalidate(windows,bars):
    """Revisit contradictory short beam attacks with independently confirmed start."""
    for (m,h),(events,meter,_) in windows.items():
        other=windows.get((m,1-h))
        if not other:continue
        heads=[r for x,d,ns in events for r in ns]
        anchors=[r for x,d,ns in other[0] for r in ns if r['onset']!='']
        groups=defaultdict(lambda:defaultdict(list))
        for r in heads:
            if r.get('beams') and r.get('stem','')!='':groups[r['beams'].split(';')[0]][r['stem']].append(r)
        for group in groups.values():
            if len(group)!=2:continue
            a,b=sorted(group.values(),key=lambda g:min(r['x'] for r in g))
            if not all(r['onset']!='' and r.get('head')=='black' for r in a+b):continue
            if len({r['stem_direction'] for r in a+b})!=1:continue
            if len({r['corrected_duration'] for r in a})!=1 or len({r['corrected_duration'] for r in b})!=1:continue
            d=F(a[0]['corrected_duration']);e=F(b[0]['corrected_duration'])
            if not 0<d<=F(3,4) or not 0<e<=F(3,4):continue
            if {r['onset'] for r in a+b}!={'0'}:continue
            x=min(r['x'] for r in a);y=min(r['x'] for r in b);sp=float(a[0].get('glyph_size') or 20)/4
            if x>min(r['x'] for r in heads)+.25*sp or y-x<sp:continue
            if not any(r['onset']=='0' and abs(r['x']-x)<.25*sp for r in anchors):continue
            if any(x+.25*sp<r['x']<y-.25*sp for r in heads):continue
            if any(r['x']>y+.25*sp and r['onset']!='' and F(r['onset'])<d for r in heads+anchors):continue
            if d+e>meter:continue
            for r in b:r.update(previous_onset=r['onset'],onset=str(d),timeline_status='beam_revalidated_candidate')
