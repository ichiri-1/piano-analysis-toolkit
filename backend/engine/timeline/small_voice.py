"""Metric small-note cross-staff layer, with explicit rest and full-bar sustain evidence."""
from fractions import Fraction as F
from collections import defaultdict
from statistics import median

def apply(rows,bars,doc,symbols,legacy=False):
    by=defaultdict(list); bb=defaultdict(list)
    for r in rows:
        if r.get('measure') and r.get('staff'):by[int(r['measure'])].append(r)
    for b in bars:bb[int(b['measure'])].append(b)
    for m,rr in by.items():
        bs=bb[m]
        if len(bs)!=2:continue
        meter=F(bs[0]['expected_quarters']); small=[r for r in rr if r.get('notation_kind')=='small_unclassified']
        if not small or len({r['staff'] for r in small})!=2:continue
        if any(not r.get('stem') or not r.get('corrected_duration') for r in small):continue
        normal=[r for r in rr if r.get('notation_kind')!='grace_candidate' and r not in small]
        if not normal or any(r.get('head')!='whole' or F(r.get('corrected_duration') or 0)!=meter or F(r.get('onset') or -1)!=0 for r in normal):continue
        groups=defaultdict(list)
        for r in small:groups[(r['page'],r['stem'])].append(r)
        seq=[]
        for g in groups.values():
            ds={F(r['corrected_duration']) for r in g}
            if len(ds)!=1:break
            seq.append((median(float(r['x']) for r in g),next(iter(ds)),g))
        else:
            seq.sort(key=lambda e:e[0]); missing=meter-sum(e[1] for e in seq)
            if missing<=0:continue
            # Only an explicit, unique rest before the small layer can establish its offset.
            pg=int(bs[0]['page']); left=float(bs[0]['left']); first=seq[0][0]
            from boundaries import staff_bands
            bands=staff_bands(doc[pg-1].get_drawings(),legacy); j=(int(bs[0]['system'])-1)*2
            if j+1>=len(bands):continue
            rm={hex(0xe4e3+k):F(4,2**k) for k in range(7)}
            rests=[(n,x,y) for n,x,y in set(symbols(doc[pg-1],legacy)) if n in rm and left<=x<first and bands[j][0]-bands[j][1]<=y<=bands[j+1][0]+5*bands[j+1][1]]
            if len(rests)!=1 or rm[rests[0][0]]!=missing:continue
            # Rest must align with the sustained chord's attack; no other rest in the layer.
            if min(abs(rests[0][1]-float(r['x'])) for r in normal)>bands[j][1]:continue
            t=missing
            for x,d,g in seq:
                for r in g:
                    if F(r.get('onset') or -1)!=t:r.update(previous_onset=r.get('onset'),onset=str(t),timeline_status='small_cross_staff_metric_voice')
                t+=d
