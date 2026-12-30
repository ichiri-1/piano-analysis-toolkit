from collections import defaultdict
from fractions import Fraction as F

def recover(rows,bars):
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:
        if r.get('measure') and r.get('staff') and r.get('stem','')!='':
            groups[(r['page'],r['measure'],r['staff'],r.get('stem_direction'))][r['stem']].append(r)
    for key, stems in groups.items():
        seq=sorted(stems.values(),key=lambda ns:min(r['x'] for r in ns))
        for a,b,c in zip(seq,seq[1:],seq[2:]):
            if not all(r.get('onset','')=='' for r in b):continue
            def duration(ns):
                ds={r.get('corrected_duration','') for r in ns}
                return F(next(iter(ds))) if len(ds)==1 and '' not in ds else None
            def onset(ns):
                ts={r.get('onset','') for r in ns}
                return F(next(iter(ts))) if len(ts)==1 and '' not in ts else None
            da,db=duration(a),duration(b)
            ta,tc=onset(a),onset(c)
            if None in (da,db,ta,tc) or not (0<da<=F(3,4) and 0<db<=F(3,4)):continue
            if not set(a[0].get('beams','').split(';')).intersection(b[0].get('beams','').split(';'))- {''}:continue
            if ta+da+db!=tc:continue
            # Require a separately established onset in the opposite staff at the right anchor.
            if not any(r.get('measure')==key[1] and r['page']==key[0] and r.get('staff')!=key[2] and r.get('staff') and r.get('onset','')!='' and F(r['onset'])==tc and abs(r['x']-c[0]['x'])<1 for r in rows):continue
            for r in b:r.update(onset=str(ta+da),timeline_status='two_sided_beam_boundary_candidate')
