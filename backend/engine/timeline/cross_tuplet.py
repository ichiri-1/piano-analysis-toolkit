from fractions import Fraction as F
from collections import defaultdict

def recover(windows,bars,doc,symbols,legacy):
 for (m,h),(es,meter,i) in windows.items():
  if h!=0 or (m,1) not in windows:continue
  other,om,j=windows[m,1]
  if om!=meter or any(not ns for x,d,ns in es+other):continue
  groups=defaultdict(list)
  for x,d,ns in es+other:
   for r in ns:groups[r.get('stem','')].append(r)
  if '' in groups or not groups:continue
  seq=sorted(groups.values(),key=lambda ns:min(r['x'] for r in ns))
  if not any(not r['onset'] for ns in seq for r in ns):continue
  if any(len({r['corrected_duration'] for r in ns})!=1 for ns in seq):continue
  ds=[F(ns[0]['corrected_duration']) for ns in seq]
  bs=[set.intersection(*(set(r.get('beams','').split(';'))-{''} for r in ns)) for ns in seq]
  # Entire measure must consist of disjoint, contiguous beam groups.
  if any(len(b)!=1 for b in bs):continue
  chunks=[]
  for k,b in enumerate(bs):
   if chunks and bs[chunks[-1][-1]]==b:chunks[-1].append(k)
   else:chunks.append([k])
  if len({next(iter(bs[c[0]])) for c in chunks})!=len(chunks):continue
  sy=symbols(doc[int(seq[0][0]['page'])-1],legacy); changed=[]
  for c in chunks:
   if len(c)!=3 or any(ds[k]!=F(1,2) for k in c):continue
   if len({r['staff'] for k in c for r in seq[k]})<2:continue
   xs=[min(r['x'] for r in seq[k]) for k in c]; ys=[r['y'] for k in c for r in seq[k]]
   hits=[(x,y) for code,x,y in sy if code=='0x33' and abs(x-xs[1])<6 and min(ys)-35<y<max(ys)+35]
   if len(hits)!=1:continue
   for k in c:ds[k]=F(1,3);changed.append(k)
  if not changed or sum(ds)!=meter:continue
  t=F(0); plan=[]
  for ns,d in zip(seq,ds):
   plan.extend((r,t,d) for r in ns);t+=d
  if any(r['onset'] and F(r['onset'])!=t for r,t,d in plan):continue
  for r,t,d in plan:r.update(onset=str(t),corrected_duration=str(d),timeline_status='cross_staff_tuplet_candidate')
