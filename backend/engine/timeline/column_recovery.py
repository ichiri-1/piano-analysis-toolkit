from fractions import Fraction as F

def recover(windows,bars):
    # Exact engraving alignment across staves; propagate to all heads on a stem.
    for (m,h),(events,meter,i) in windows.items():
        other=windows.get((m,1-h))
        if not other or other[1]!=meter:continue
        anchors=[r for _,_,ns in other[0] for r in ns if r['onset']!='']
        for _,d,ns in events:
            if not ns or any(r['onset']!='' for r in ns):continue
            if any(r.get('stem','')=='' for r in ns):continue
            if len({r['stem'] for r in ns})!=1:continue
            ts={F(a['onset']) for a in anchors for r in ns if abs(a['x']-r['x'])<.001}
            if len(ts)!=1:continue
            t=next(iter(ts))
            if t<0 or t+d>meter:continue
            # Reject conflict with already assigned notes on the same stem.
            if any(r['stem']==q.get('stem') and q['onset']!='' and F(q['onset'])!=t for r in ns for _,_,qs in events for q in qs):continue
            for r in ns:r.update(onset=str(t),timeline_status='exact_column_candidate')
