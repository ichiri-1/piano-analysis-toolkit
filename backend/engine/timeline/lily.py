import fitz,re,collections
from fractions import Fraction as F

def run(path):
 rows=[]; checks=[]
 for p in fitz.open(path):
  # raw character codes are preserved by rawdict for this legacy Type1 font.
  fontmaps={}
  for f in p.get_fonts():
   if 'Emmentaler' not in f[3]:continue
   typ,val=p.parent.xref_get_key(f[0],'Encoding'); obj=p.parent.xref_object(int(val.split()[0])) if typ=='xref' else val
   diff=re.search(r'/Differences\s*\[(.*?)\]',obj,re.S)
   if not diff:continue
   m={}; k=0
   for t in re.findall(r'/[^\s\]]+|\d+',diff[1]):
    if t.isdigit():k=int(t)
    else:m[k]=t[1:];k+=1
   fontmaps[f[3].split('+')[-1]]=m
  chars=[]
  for b in p.get_text('rawdict')['blocks']:
   for l in b.get('lines',[]):
    for s in l['spans']:
     m=fontmaps.get(s['font'],{})
     for c in s['chars']:
      name=m.get(ord(c['c']),'');x,y=c['origin'];w=c['bbox'][2]-c['bbox'][0]
      if name:chars.append((name,x,y,w))
  ds=p.get_drawings(); lines=collections.defaultdict(list)
  for d in ds:
   r=d['rect']
   if r.width>100 and r.height<.1:lines[round(r.x0,1),round(r.x1,1)].append(r.y0)
  bands=[]
  for (l,r),ys in lines.items():
   ys=sorted(set(round(y,3) for y in ys))
   for i in range(len(ys)-4):
    z=ys[i:i+5];s=(z[-1]-z[0])/4
    if 3<s<8 and max(abs(z[j]-z[0]-j*s) for j in range(5))<.1:bands.append((z[0],s,l,r))
  bands.sort(); stems=[d['rect'] for d in ds if d['type'] in ('f','fs') and d['rect'].width<1.5 and 6<d['rect'].height<45]
  beams=[]
  for d in ds:
   r=d['rect']
   if d['type']=='s' and len(d['items'])==1 and d['items'][0][0]=='re' and r.width>4 and 1<r.height<4:
    beams.append((r.tl,r.tr));continue
   if d['type']!='s' or len(d['items'])!=4 or not all(i[0]=='l' for i in d['items']):continue
   edges=[(i[1],i[2]) for i in d['items']]; long=[(a,b) for a,b in edges if abs(a.x-b.x)>4];short=[(a,b) for a,b in edges if abs(a.x-b.x)<.1 and 1<abs(a.y-b.y)<4]
   if len(long)==2 and len(short)==2:beams.append(long[0])
  for name,x,y,w in chars:
   if name not in ('noteheads.s0','noteheads.s1','noteheads.s2'):continue
   cand=[(abs(y-top-2*s),i,top,s) for i,(top,s,l,r) in enumerate(bands) if l-2<=x<=r+2 and abs(y-top-2*s)<8*s]
   if not cand:rows.append(dict(page=p.number+1,x=x,y=y,staff='',pitch='',duration='',status='staff_missing'));continue
   _,i,top,s=min(cand); clefs=[(a,n) for n,a,b,_ in chars if n.startswith('clefs.') and a<=x and top-1<=b<=top+4*s+1]
   clef=max(clefs)[1] if clefs else '';step=round((top+4*s-y)/(s/2));k=(30 if '.G' in clef else 18)+step; pitch=12*(1+k//7)+[0,2,4,5,7,9,11][k%7] if clef else ''
   st=[(min(abs(t.y0-y),abs(t.y1-y)),t) for t in stems if t.y0-2<=y<=t.y1+2 and min(abs(t.x0-x),abs(t.x1-x-w))<1.6];st.sort(key=lambda a:a[0]); dur='';levels=0;direction='';ids=[];stem_id=''
   if name.endswith('s0'):dur='4'
   elif st:
    t=st[0][1];stem_id=stems.index(t);direction='up' if t.x0>x+1.5 else 'down';xx=(t.x0+t.x1)/2
    for j,(a,b) in enumerate(beams):
     if min(a.x,b.x)-1<=xx<=max(a.x,b.x)+1:
      yy=a.y+(xx-a.x)*(b.y-a.y)/(b.x-a.x)
      if t.y0-3<=yy<=t.y1+3 and min(abs(yy-t.y0),abs(yy-t.y1))<9:levels+=1;ids.append(j)
    flags=[int(n[-1])-2 for n,a,b,_ in chars if re.fullmatch(r'flags\.[ud][3-6]',n) and abs(a-xx)<2 and min(abs(b-t.y0),abs(b-t.y1))<3]
    dur=str(F(2) if name.endswith('s1') else F(1,2**max([levels]+flags)))
   rows.append(dict(page=p.number+1,x=round(x,3),y=round(y,3),staff=i+1,pitch=pitch,stem_direction=direction,stem=stem_id,beams=';'.join(map(str,ids)),duration=dur,status='base_candidate' if dur else 'duration_missing'))
  checks.append(dict(page=p.number+1,staff_rows=len(bands),beams=len(beams)))
 return rows,checks
