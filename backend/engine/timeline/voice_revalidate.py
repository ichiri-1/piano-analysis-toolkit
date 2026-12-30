"""Revalidate complete stem-direction voices against independent staff attacks."""
from fractions import Fraction as F
from collections import defaultdict,Counter
from statistics import median
from beam_temporal import attack_groups

def revalidate(rows,bars):
    meters={(b['page'],b['measure']):F(b['expected_quarters']) for b in bars}
    for key,es in attack_groups(rows).items():
        meter=meters[key]; groups=defaultdict(list)
        for e in es:
            g=e['g']; dirs=Counter(r.get('stem_direction') for r in g)
            if not g[0].get('stem') and g[0].get('stem')!=0:continue
            s,n=dirs.most_common(1)[0]
            if s not in ('up','down') or n<=len(g)/2:continue
            st={r['staff'] for r in g}
            if len(st)==1 and not any(r.get('tremolo_role') for r in g):groups[(next(iter(st)),s)].append(e)
        for (staff,s),seq in groups.items():
            seq.sort(key=lambda e:e['x'])
            if len(seq)<3 or sum(e['d'] for e in seq)!=meter:continue
            other=[e for e in es if all(r['staff']!=staff for r in e['g']) and not any(r.get('tremolo_role') for r in e['g'])]
            sp=median([float(r.get('glyph_size') or 20)/4 for e in seq for r in e['g']]);tol=.22*sp
            t=F(0); proposed=[];support=0;bad=False
            for e in seq:
                a={v['t'] for v in other if abs(v['x']-e['x'])<=tol}
                if a and a!={t}:bad=True;break
                if a:support+=1
                proposed.append((e,t));t+=e['d']
            if bad or support<2 or not any(e['t']!=t for e,t in proposed):continue
            # Require the whole reconstructed voice to fit independent attack order.
            if any((v['x']<e['x']-tol and v['t']>t) or (v['x']>e['x']+tol and v['t']<t) for e,t in proposed for v in other):continue
            for e,t in proposed:
                for r in e['g']:
                    if F(r['onset'])!=t:r.update(previous_onset=r['onset'],onset=str(t),timeline_status='complete_direction_revalidated')
