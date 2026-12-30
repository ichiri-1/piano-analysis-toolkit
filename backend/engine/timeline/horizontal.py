'''Generic horizontal inventory and conservative rhythm reconstruction. No XML input to recognition.''' 
import fitz,sys,json,csv
from pathlib import Path
from collections import defaultdict,Counter
from fractions import Fraction as F
from generic import scan

def run(path):
 rows,_,_=scan(path); by=defaultdict(list)
 for r in rows:by[r['page']].append(r)
 result=[];stats=Counter()
 for p in fitz.open(path):
  ds=p.get_drawings(); chars=[(c,x,y,b[2]-b[0]) for s in p.get_texttrace() for c,g,(x,y),b in s['chars']]
  from boundaries import staff_bands,barlines
  from statistics import median
  bands=staff_bands(ds,False)
  K=median([b[1] for b in bands] or [5])/5
  stems=[d['rect'] for d in ds if d['rect'].width<1.5*K and 6*K<d['rect'].height<45*K and len(d['items'])<=6]
  beams=[d for d in ds if d['type']=='f' and len(d['items'])==4 and all(i[0]=='l' for i in d['items']) and d['rect'].width>4*K and d['rect'].height<25*K and any(abs(i[2].x-i[1].x)<.2*K and .9*K<abs(i[2].y-i[1].y)<5*K for i in d['items'])]
  cuts=[(x,bands[i][0],bands[i+1][0]+4*bands[i+1][1]) for i in range(0,len(bands)-1,2) for x in barlines(ds,bands[i],bands[i+1])]
  extra=[d["rect"] for d in ds if d["rect"].width<1.5*K and d["rect"].height>=45*K and len(d["items"])<=6 and not any(abs(d["rect"].x0-x)<1 and d["rect"].y0<=lo+2 and d["rect"].y1>=hi-2 for x,lo,hi in cuts)]
  old_count=len(stems); stems+=extra
  for r in by[p.number+1]:
   x,y=r['x'],r['y']; c=int(r['code'],16); w=min((abs(a-x)+abs(b-y),w) for g,a,b,w in chars if g==c)[1]
   cand=[(min(abs(s.y0-y),abs(s.y1-y)),i,s) for i,s in enumerate(stems) if s.y0-2*K<=y<=s.y1+2*K and min(abs(s.x0-x),abs(s.x0-x-w))<1.5*K]
   if any(i<old_count for _,i,_ in cand):cand=[v for v in cand if v[1]<old_count]
   else:cand=[v for v in cand if sum(1 for q in by[p.number+1] if v[2].y0-2*K<=q['y']<=v[2].y1+2*K and min(abs(v[2].x0-q['x']),abs(v[2].x0-q['x']-w))<1.5*K)>=2 or any(b['rect'].x0-.8*K<=v[2].x0<=b['rect'].x1+.8*K and min(abs(b['rect'].y0-v[2].y0),abs(b['rect'].y1-v[2].y1))<10*K for b in beams)]
   r.update(stem='',beams='',duration_candidate='',duration_status='unresolved')
   if r['head']=='whole':r.update(duration_candidate='4',duration_status='whole_head')
   elif cand:
    def connection(i,s):
     ids=[]
     for j,b in enumerate(beams):
      a,z=max(b['items'],key=lambda i:abs(i[2].x-i[1].x))[1:3]
      if abs(z.x-a.x)<.1 or not b['rect'].x0-.8*K<=s.x0<=b['rect'].x1+.8*K:continue
      yy=a.y+(s.x0-a.x)*(z.y-a.y)/(z.x-a.x)
      if s.y0-2*K<=yy<=s.y1+2*K and min(abs(yy-s.y0),abs(yy-s.y1))<10*K:ids.append(j)
     flags=[1+(g-0xe240)//2 for g,a,b,w in chars if 0xe240<=g<=0xe24f and abs(a-s.x0)<1 and min(abs(b-s.y0),abs(b-s.y1))<1.5*K]
     flags += [k for g,a,b,w in chars for k in [{0xe190:1,0xe194:1,0xe191:2,0xe197:2}.get(g,0)] if k and abs(a-s.x0)<1.5 and min(abs(b-s.y0),abs(b-s.y1))<2]
     levels=max([len(ids)]+flags); d=F(2) if r['head']=='half' else F(1,2**levels)
     return dict(stem_direction='up' if s.x0>x+1.5*K else 'down',stem=i,beams=';'.join(map(str,ids)),duration_candidate=str(d),duration_status='base_only')
    _,i,s=min(cand)
    primary=connection(i,s); r.update(primary)
    opposite=[(dist,j,t) for dist,j,t in cand if (t.x0>x+1.5*K)!=(s.x0>x+1.5*K) and dist<=2 and abs(t.x0-s.x0)>w*.5 and ((t.y1<=y+2 and s.y0>=y-2) or (s.y1<=y+2 and t.y0>=y-2))]
    if opposite:
     _,j,t=min(opposite); r["shared_stem_candidate"]=json.dumps(connection(j,t))
   stats[r['duration_status']]+=1;result.append(r)
 # Two coincident glyphs with identical primary and secondary connections
 # represent two candidate voice events; retain both glyphs, split stems.
 groups=defaultdict(list)
 for r in result:groups[(r['page'],r['x'],r['y'],r['code'],r['staff'])].append(r)
 for g in groups.values():
  if len(g)!=2 or not all(r.get('shared_stem_candidate') for r in g):continue
  a,b=g
  if a['stem']!=b['stem'] or a['shared_stem_candidate']!=b['shared_stem_candidate']:continue
  alt=json.loads(b['shared_stem_candidate'])
  if alt['stem_direction']==a['stem_direction']:continue
  b['original_stem']=b['stem']; b.update(alt); b['shared_stem_split']='candidate'
  a['shared_stem_split']='primary'
 return result,dict(stats)
if __name__=='__main__':
 out=Path('horizontal_results');out.mkdir(exist_ok=True); summary=[]
 for path in sys.argv[1:]:
  rows,s=run(path);summary.append(dict(file=Path(path).name,**s));
  with (out/(Path(path).stem+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False,indent=2))
