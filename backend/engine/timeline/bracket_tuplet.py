from fractions import Fraction as F

def apply(events,sy,ds):
    # Filled polygon bracket halves: thin outline with vertical terminal hook.
    halves=[]
    for d in ds:
        r=d['rect']; items=d['items']
        if not (3<r.width<100 and 3<r.height<15 and len(items)>=6 and all(i[0]=='l' for i in items)):continue
        hooks=[(i[1].x,i[1].y,i[2].y) for i in items if abs(i[1].x-i[2].x)<.1 and abs(i[1].y-i[2].y)>2.5]
        for x,y,z in hooks:
            if abs(x-r.x0)<.8:halves.append(('L',r,y,z))
            if abs(x-r.x1)<.8:halves.append(('R',r,y,z))
    proposals=set()
    for c,x,y in sy:
        if c!='0x33':continue
        for side,l,_,_ in halves:
            if side!='L' or not (0<x-l.x1<9 and abs(y-l.y1)<8):continue
            for side,r,_,_ in halves:
                if side!='R' or not (0<r.x0-x<12 and abs(y-r.y1)<8):continue
                if abs(l.y1-r.y1)>8:continue
                ids=tuple(i for i,(xx,d,ns) in enumerate(events) if l.x0-6<=xx<=r.x1+2)
                if len(ids)<2 or any(not events[i][2] for i in ids):continue
                if any(abs(n['y']-y)>55 for i in ids for n in events[i][2]):continue
                vals=[events[i][1] for i in ids]
                if sum(vals)!=3*min(vals) or min(vals) not in (F(1,4),F(1,2),F(1),F(2)):continue
                proposals.add(ids)
    out=list(events); evidence=[]
    for ids in proposals:
        if any(set(ids)&set(j) for j in proposals if j!=ids):continue
        for i in ids:
            x,d,ns=out[i];out[i]=(x,d*F(2,3),ns)
        evidence.append(ids)
    return out,evidence
