"""Identify detached parallel strokes joining two equal-valued stemmed events."""
from fractions import Fraction as F
from itertools import combinations

def recover(windows,bars,doc):
    for (m,h),(events,meter,i) in windows.items():
        if not any(not r['onset'] for x,d,ns in events for r in ns):continue
        if len(events)<2:continue
        p=doc[bars[i]['page']-1];drawings=p.get_drawings()
        for e,f in zip(events,events[1:]):
            x,d,a=e;y,u,b=f
            if not a or not b or d!=u or d<1 or not all(r.get('head')=='half' for r in a+b):continue
            if any(r.get('beams') for r in a+b):continue
            if not all(r['onset'] for r in a) or any(r['onset'] for r in b):continue
            ts={F(r['onset']) for r in a}
            if len(ts)!=1:continue
            t=ts.pop()
            if t+d!=meter or t+d+d<=meter:continue
            sp=float(a[0].get('glyph_size') or 20)/4
            # Strokes must be detached from both stems, and lie within their endpoint region.
            stems=[]
            for ns in (a,b):
                r=ns[0]
                lines=[g['rect'] for g in drawings if g['rect'].width<.3*sp and g['rect'].height>2*sp and abs(g['rect'].x0-r['x'])<1.6*sp and g['rect'].y0-sp<=r['y']<=g['rect'].y1+sp]
                if len(lines)!=1:break
                stems.append(lines[0])
            if len(stems)!=2:continue
            sx,sy=stems; ex=sx.y1 if a[0].get('stem_direction')=='down' else sx.y0;ey=sy.y1 if b[0].get('stem_direction')=='down' else sy.y0
            strokes=[]
            for g in drawings:
                if g['type']!='f' or len(g['items'])<4 or len(g['items'])%4:continue
                for j in range(0,len(g['items']),4):
                    part=g['items'][j:j+4]
                    if not all(k[0]=='l' for k in part):continue
                    points=[k[1] for k in part]+[k[2] for k in part]
                    l=min(k.x for k in points);r=max(k.x for k in points);top=min(k.y for k in points);bot=max(k.y for k in points)
                    if not sx.x0+.5*sp<l<r<sy.x0-.5*sp or r-l<2*sp:continue
                    if not min(ex,ey)-3*sp<=top<=bot<=max(ex,ey)+3*sp:continue
                    if not any(abs(k[1].x-k[2].x)<.1*sp and .25*sp<abs(k[1].y-k[2].y)<.8*sp for k in part):continue
                    strokes.append((l,r,top,bot))
            if not 1<=len(strokes)<=4:continue
            if max(z[0] for z in strokes)-min(z[0] for z in strokes)>.2*sp or max(z[1] for z in strokes)-min(z[1] for z in strokes)>.2*sp:continue
            for r in a+b:r.update(tremolo_role='start' if r in a else 'end',tremolo_strokes=len(strokes),tremolo_span=str(d),onset=str(t),timeline_status='detached_tremolo_span_candidate')
