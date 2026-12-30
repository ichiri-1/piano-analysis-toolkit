"""Reconstruct explicit rest-led secondary voices, independent of other staff timing."""
from fractions import Fraction as F
from collections import defaultdict,Counter
from statistics import median

def reconstruct(events,meter):
    # Events: x, duration, kind, direction, payload. Rest ownership must be unique.
    notes=[e for e in events if e[2]=='note']; rests=[e for e in events if e[2]=='rest']
    if not notes or not rests:return None
    by=defaultdict(list)
    for e in notes:by[e[3]].append(e)
    if set(by)!={'up','down'}:return None
    out=[]
    for direction,seq in by.items():
        if len(seq)<2:continue
        other=by['down' if direction=='up' else 'up']
        if sum(e[1] for e in other)!=meter:continue
        # Complete other voice; explicit rests must all belong to secondary voice.
        seq=sorted(seq+rests,key=lambda e:e[0]); first=seq[0]
        if first[2]!='rest':continue
        # Shared initial attack may serve both voices; only accept a unique prefix.
        prefix=[e for e in other if e[0]<first[0]]
        if len(prefix)!=1:continue
        t=prefix[0][1]; proposed=[]
        for e in seq:
            if e[2]=='note':proposed.append((e[4],t))
            t+=e[1]
        if t>meter:continue
        # Secondary voice may merge into primary voice at its final attack.
        out.append(proposed)
    return out[0] if len(out)==1 else None

def apply(rows,bars,windows):
    for (m,h),(events,meter,idx) in windows.items():
        groups=defaultdict(list); seq=[]
        for x,d,ns in events:
            if not ns:seq.append((x,d,'rest',None,None));continue
            for r in ns:
                if r.get('stem','')=='':continue
                groups[r['stem']].append(r)
        for g in groups.values():
            ds={F(r['corrected_duration']) for r in g if r.get('corrected_duration')}
            dirs=Counter(r.get('stem_direction') for r in g)
            if len(ds)!=1 or not dirs:continue
            direction,n=dirs.most_common(1)[0]
            if n<=len(g)/2:continue
            # Use dominant stem-side head column rather than displaced seconds.
            x=median([r['x'] for r in g if r.get('stem_direction')==direction])
            seq.append((x,next(iter(ds)),'note',direction,g))
        proposal=reconstruct(seq,meter)
        if not proposal:continue
        # Require independent alignment confirmation, never move the reference staff.
        other=[r for r in rows if r.get('measure')==m and r.get('staff')!='' and (int(r['staff'])-1)%2!=h and r.get('onset')!='']
        if not all(any(abs(r['x']-median([k['x'] for k in g]))<max(float(g[0].get('glyph_size') or 20)/4,.5) and F(r['onset'])==t for r in other) for g,t in proposal):continue
        for g,t in proposal:
            for r in g:
                if r.get('onset')!='' and F(r['onset'])!=t:r.update(previous_onset=r['onset'],onset=str(t),timeline_status='explicit_rest_voice_revalidated')
