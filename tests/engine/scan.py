"""White Notes 藍二乗 PDF 専用の検証用プロトタイプ。1拍=12。"""
from collections import defaultdict,Counter
from pathlib import Path
import fitz,json,csv,sys
def dotted(base,n):return base*(2-2**(-n))
def scan(pdf):
 doc=fitz.open(pdf)
 bars={};ped=[];m=0;meter=(4,4);meta={}
 for p in doc:
  ds=p.get_drawings()
  chars=sorted((x,y,c,b[2]-b[0]) for s in p.get_texttrace() for c,_,(x,y),b in s['chars'])
  nums=[(x+w*.5,y,int(chr(c))) for s in p.get_texttrace() if 'Italic' in s['font'] for c,_,(x,y),bb in s['chars'] for w in [bb[2]-bb[0]] if x>95 and 50<=c<=57]
  stems=[r for d in ds if d['type']=='s' and len(d['items'])==1 and (r:=d['rect']).width<.01 and 6<r.height<56]
  beams=[d for d in ds if d['type']=='f' and len(d['items'])==4 and all(it[0]=='l' for it in d['items'])]
  flags=[(x,y,c)for x,y,c,w in chars if 0xe240<=c<=0xe24f]
  lines=defaultdict(list)
  for d in ds:
   r=d['rect']
   if 56.7<r.height<57 and r.width<2: lines[round(r.y0,2)].append(r.x0)
  for base,xs in sorted(lines.items()):
   xs.sort()
   for left,right in zip(xs,xs[1:]):
    m+=1
    if m>213:continue
    ns=[];acc={};rests=[];used=set()
    digits=[(x,y,c-0xe080)for x,y,c,w in chars if left<=x<right and base<y<base+17 and 0xe080<=c<=0xe089]
    if len(digits)==2:
     digits.sort(key=lambda z:z[1]);meter=digits[0][2],digits[1][2]
    info=dict(meter=meter,span=48*meter[0]/meter[1],rests=rests,tuplets=[],page=p.number+1)
    meta[m]=info
    labels=[(x,y,k)for x,y,k in nums if left<=x<right and -35<y-base<109]
    dotmarks=[(u,v)for u,v,g,_ in chars if g==0xe1e7 and left<u<right and -35<v-base<109]
    def dots(x,y):
     marks=sorted(set(round(u,1)for u,v in dotmarks if abs(y-v)<2.4 and 4.7<u-x<17))
     if not marks or marks[0]-x>11.7:return 0
     return 2 if len(marks)>1 and 1.2<marks[1]-marks[0]<5 else 1
    for x,y,c,w in chars:
     if not left<=x<right:continue
     if 73<y-base<130 and c in [0xe650,0xe655]:ped.append((m,round(x,2),int(c==0xe650)))
     if not -35<y-base<109:continue
     h=int(y>base+37)
     if 0xe4e3<=c<=0xe4ea:
      rests.append((int(y-base>49),x,info["span"] if c==0xe4e3 else dotted(48/2**(c-0xe4e3),dots(x,y))));continue
     if c not in [0xe0a2,0xe0a3,0xe0a4]:continue
     # This edition changes clefs mid-system. Cross-staff notation at 48,158.
     staff=h
     if m==158 and y<base+47:staff=0
     treble=not staff or (m in (98,100,159,160))
     k=round((base+16.866+staff*56.785-y)/2.10825)+(30 if treble else 18)
     for u,v,g,_ in chars:
      if g in [0xe261,0xe262,0xe263] and 0<x-u<16 and abs(y-v)<.45 and u>left and (left>100 or u>108):acc[staff,k]=g-0xe261
     n=12*(1+k//7)+[0,2,4,5,7,9,11][k%7]+acc.get((staff,k),int(k%7!=6))
     if (m==48 and x>535) or (m==158 and x<240):h=1
     cand=[]
     if c!=0xe0a2:
      for i,r in enumerate(stems):
       if r.y0-1.6<=y<=r.y1+1.6 and min(abs(r.x0-x),abs(r.x0-(x+w-.27)))<1:
        cand.append((min(abs(r.y0-y),abs(r.y1-y)),i))
     dot=dots(x,y);beamids=[]
     count=0;sid=-1
     if cand:
      _,sid=min(cand,key=lambda q:((x,y,q[1])in used,q[0]));used.add((x,y,sid));r=stems[sid]
      for bi,b in enumerate(beams):
       a,z=b['items'][0][1:3]
       if abs(z.x-a.x)<.1 or not b['rect'].x0-.6<=r.x0<=b['rect'].x1+.6:continue
       yy=a.y+(r.x0-a.x)*(z.y-a.y)/(z.x-a.x)
       if r.y0-2.5<=yy<=r.y1+1.2 and min(abs(yy-r.y0),abs(yy-r.y1))<9:count+=1;beamids.append(bi)
      for u,v,g in flags:
       if abs(u-r.x0)<.5 and min(abs(v-r.y0),abs(v-r.y1))<.5:count=max(count,1+(g-0xe240)//2)
     length={0xe0a2:48,0xe0a3:24,0xe0a4:12/(2**count)}[c]*(2-2**(-dot))
     ns.append(dict(m=m,page=p.number+1,x=round(x,2),y=round(y,2),hand=h,pitch=n,stem=sid,candidates=len(cand),levels=count,dot=dot,dur=length,start=None,up=(None if sid==-1 else y-r.y0>r.y1-y),rest=rests,small=w<4.5,beamids=beamids,ratio=""))
    # Preserve assigned hand but follow cross-staff beams for rhythm.
    for e in ns:
     neighbours=[q['hand']for q in ns if set(q['beamids'])&set(e['beamids'])]
     e['track']=e['hand']
     if neighbours and neighbours.count(1-e['hand'])>len(neighbours)/2:e['track']=1-e['hand']
    info["tremolo"]=[(d["rect"].x0,d["rect"].x1,int(d["rect"].y0>base+37),len(d["items"])//4) for d in ds if d["type"]=="f" and len(d["items"]) in (8,12,16) and left<d["rect"].x0<right and -35<d["rect"].y0-base<109]
    bars[m]=ns

    for xx,yy,k in labels:
     possible=[]
     for bi,bm in enumerate(beams):
      r=bm['rect'];g=[e for e in ns if bi in e['beamids']]
      if len(set(e['stem']for e in g))==k and r.x0<=xx<=r.x1 and abs(yy-(r.y0+r.y1)/2)<22:
       possible.append((abs(xx-(r.x0+r.x1)/2)+abs(yy-(r.y0+r.y1)/2),bi,g))
     if possible:
      _,bi,g=min(possible)
      normal={3:2,5:4,6:4,7:4,9:8}.get(k)
      if normal and not any(e['ratio'] for e in g):
       for e in g:e['dur']=e['dur']*normal/k;e['ratio']=f'{k}/{normal}'
       info['tuplets'].append(k)
 if len(bars)!=213 or sum(map(len,bars.values()))!=4078:raise ValueError('対象の12ページ版と一致しません')
 return bars,meta


def read_app(file):
 s=Path(file).read_text(encoding='utf8');a=s.index('id="scoreCollection">')+len('id="scoreCollection">')
 arr,l=json.JSONDecoder().raw_decode(s[a:])
 return next(d for d in arr if d['title']=='藍二乗')

