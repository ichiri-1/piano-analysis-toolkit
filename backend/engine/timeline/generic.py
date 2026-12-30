"""Song-independent vector inventory. No score-specific overrides."""
import fitz,glob,csv,json,sys
from collections import Counter,defaultdict
from pathlib import Path
HEAD={0xe0a2:'whole',0xe0a3:'half',0xe0a4:'black',0xe12b:'whole',0xe12c:'half',0xe12d:'black'}
CLEF={0xe050:'G',0xe062:'F',0xe19e:'G',0xe19c:'F'}
def scan(path):
 rows=[];stats=Counter(); details=[]
 for p in fitz.open(path):
  chars=[(c,x,y,s['font']) for s in p.get_texttrace() for c,g,(x,y),b in s['chars']]; lines=[]
  drawings=p.get_drawings()
  for d in drawings:
   r=d['rect'];it=d['items']
   if len(it)==5 and all(i[0]=='l' and abs(i[1].y-i[2].y)<.1 for i in it) and r.width>15 and 10<r.height<30:
    lines.append((r.x0,r.x1,r.y0,r.height/4))
   elif r.width>20 and r.height<1 and d['type']=='f':
    lines.append((r.x0,r.x1,(r.y0+r.y1)/2,0))
  # Reconstruct staff fragments drawn as five separate filled rectangles.
  raw=defaultdict(list);staff=[]
  for l,r,y,s in lines:
   if s:staff.append((l,r,y,s))
   else:raw[round(l,1),round(r,1)].append(y)
  for (l,r),ys in raw.items():
   ys=sorted(set(ys))
   for i in range(len(ys)-4):
    z=ys[i:i+5];s=(z[-1]-z[0])/4
    if 3<s<7 and max(abs(z[j]-z[0]-j*s) for j in range(5))<.2:staff.append((l,r,z[0],s))
  # group fragments into staff rows, then pair adjacent rows into systems
  bands=[]
  for l,r,y,s in sorted(staff,key=lambda a:a[2]):
   if bands and abs(bands[-1][0]-y)<.3:bands[-1][2].append((l,r))
   else:bands.append([y,s,[(l,r)]])
  stats['staff_rows']+=len(bands)
  for c,x,y,font in chars:
   if c not in HEAD:continue
   stats['heads']+=1
   candidates=[(abs(y-(b[0]+2*b[1])),i,b) for i,b in enumerate(bands) if any(l-1<=x<=r+1 for l,r in b[2]) and abs(y-(b[0]+2*b[1]))<8*b[1]]
   # Outside normal range, require the entire ledger stack on a unique staff.
   if not candidates:
    for i,b in enumerate(bands):
     top,sp,fr=b
     if not any(l<=x<=r for l,r in fr):continue
     edge=top if y<top else top+4*sp
     sign=1 if y>edge else -1
     dist=abs(y-edge)/sp
     if dist<6 or abs(dist*2-round(dist*2))>.2:continue
     lines2=[d['rect'] for d in drawings if d['rect'].height<.2*sp and sp<d['rect'].width<4*sp and d['rect'].x0<x+.5*sp<d['rect'].x1]
     if all(any(abs((z.y0+z.y1)/2-edge-sign*j*sp)<.15*sp for z in lines2) for j in range(1,int(dist+.1)+1)):candidates.append((dist,i,b))
    if len(candidates)!=1:candidates=[]
   row=dict(page=p.number+1,x=round(x,3),y=round(y,3),font=font,code=hex(c),head=HEAD[c],staff='',step='',clef='',natural_midi='',status='staff_unresolved')
   if candidates:
    _,i,b=min(candidates);top,s,fr=b;step=round((top+4*s-y)/(s/2));row.update(staff=i+1,step=step,status='clef_unresolved');stats['staff_assigned']+=1
    cs=[(u,CLEF[g]) for g,u,v,f in chars if g in CLEF and u<=x and top-1<=v<=top+4*s+1]
    if cs:
     clef=max(cs)[1];k=(30 if clef=='G' else 18)+step;row.update(clef=clef,natural_midi=12*(1+k//7)+[0,2,4,5,7,9,11][k%7],status='natural_pitch_candidate');stats['clef_assigned']+=1
   rows.append(row)
  details.append(dict(page=p.number+1,staff_rows=len(bands),heads=sum(c in HEAD for c,*_ in chars)))
 return rows,dict(stats),details
if __name__=='__main__':
 out=Path('generic_results');out.mkdir(exist_ok=True);summary=[]
 for f in sys.argv[1:]:
  rows,s,p=scan(f);name=Path(f).stem;summary.append(dict(file=name,**s));
  with (out/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as h:
   w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
  (out/(name+'.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2))
 print(json.dumps(summary,ensure_ascii=False,indent=2));(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
