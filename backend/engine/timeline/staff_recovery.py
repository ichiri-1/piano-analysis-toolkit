from fractions import Fraction as F

def recover(rows,bars):
    # A shared physical stem and matching base duration identify a chord.
    for r in rows:
        if r['staff'] or not r.get('stem') or r.get('notation_kind'):continue
        peers=[p for p in rows if p['page']==r['page'] and p.get('stem')==r['stem'] and p['staff'] and p['measure'] and abs(p['x']-r['x'])<6 and p.get('duration_candidate')==r.get('duration_candidate')]
        keys={(p['staff'],p['measure'],p['onset'],p['corrected_duration'],p.get('clef')) for p in peers}
        if len(keys)!=1:continue
        s,m,t,d,c=keys.pop()
        if not t or not d:continue
        p=peers[0]
        # Derive staff spacing from independent same-staff note positions.
        from statistics import median
        samples=[q for q in rows if q['page']==r['page'] and q['staff']==s and q.get('step','')!='' and q.get('clef')==c]
        slopes=[(p['y']-q['y'])/(int(q['step'])-int(p['step'])) for q in samples if p.get('step','')!='' and abs(int(q['step'])-int(p['step']))>=2]
        slopes=[v for v in slopes if 1.5<v<3.5]
        if not slopes:continue
        step=int(p['step'])+round((p['y']-r['y'])/median(slopes))
        if abs((p['y']-r['y'])/median(slopes)-(step-int(p['step'])))>.15:continue
        if c not in ('G','F'):continue
        k=(30 if c=='G' else 18)+step
        r.update(staff=s,measure=m,onset=t,corrected_duration=d,clef=c,step=step,natural_midi=12*(1+k//7)+[0,2,4,5,7,9,11][k%7],status='natural_pitch_candidate',timeline_status='shared_stem_staff_candidate')
        for b in bars:
            if b['measure']==m and b['page']==r['page'] and b['staff']==(int(s)-1)%2+1:b['notes']+=1

def recover_whole(rows,bars,doc):
    from boundaries import staff_bands
    for r in rows:
        if r.get('staff') or r.get('head')!='whole' or r.get('notation_kind'):continue
        ds=doc[int(r['page'])-1].get_drawings()
        bands=staff_bands(ds)
        for p in rows:
            if p['page']!=r['page'] or p.get('head')!='whole' or not p.get('staff') or not p.get('measure') or str(p.get('onset'))!='0' or str(p.get('corrected_duration'))!='4' or abs(p['x']-r['x'])>.15:continue
            s=int(p['staff']); c=p.get('clef')
            if not 0<s<=len(bands) or c not in ('G','F'):continue
            top,spacing,l,right=bands[s-1]
            delta=(p['y']-r['y'])/(spacing/2)
            if abs(delta-round(delta))>.12:continue
            step=int(p['step'])+round(delta)
            # Require every intervening ledger line, including the outermost one.
            bottom=top+4*spacing
            ys=[]
            if r['y']>bottom+spacing:
                ys=[bottom+i*spacing for i in range(1,int((r['y']-bottom)/spacing+.12)+1)]
            elif r['y']<top-spacing:
                ys=[top-i*spacing for i in range(1,int((top-r['y'])/spacing+.12)+1)]
            if not ys or not all(any(d['rect'].height<1 and spacing<d['rect'].width<4*spacing and d['rect'].x0<=r['x']<=d['rect'].x1 and abs((d['rect'].y0+d['rect'].y1)/2-y)<.5 for d in ds) for y in ys):continue
            k=(30 if c=='G' else 18)+step
            r.update(staff=p['staff'],measure=p['measure'],onset=p['onset'],corrected_duration=p['corrected_duration'],clef=c,step=step,natural_midi=12*(1+k//7)+[0,2,4,5,7,9,11][k%7],status='natural_pitch_candidate',timeline_status='ledger_whole_chord_candidate')
            for b in bars:
                if b['measure']==p['measure'] and b['page']==r['page'] and b['staff']==(s-1)%2+1:b['notes']+=1
            break
