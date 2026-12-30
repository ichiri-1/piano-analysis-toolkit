from collections import defaultdict
def groups(ns,h,meta):
 g=defaultdict(list)
 for e in ns:
  if e['track']==h and not e['small']:
   g[('s',e['stem']) if e['stem']>=0 else ('w',e['x'])].append(e)
 out=[]
 for z in g.values():
  x=min(e['x'] for e in z)
  dur=max(e['dur'] for e in z)
  direction=sum(1 if e['up'] else -1 for e in z if e['up']!=None)
  out.append((x,dur,z,direction))
 for hand,x,dur in meta['rests']:
  if hand==h:out.append((x,dur,[],0))
 return sorted(out,key=lambda z:z[0])

def solve(seq,span):
 total=sum(d for x,d,g,v in seq)
 if not seq:return [],'空'
 if total==span:
  t=0;z=[]
  for x,d,g,v in seq:
   if g and z and z[-1][2] and abs(x-z[-1][2][0]['x'])<1:return [],'同時列衝突'
   z.append((t,0,g));t+=d
  return z,'単声'
 if total!=span*2 or len(seq)>21:return [],'拍数不整合'
 solutions=[]
 def visit(i,times,lines,trace,cost):
  if solutions and cost>solutions[0][0]:return
  if i==len(seq):
   if solutions and cost<solutions[0][0]:solutions.clear()
   solutions.append((cost,trace));return
  x,d,g,v=seq[i]
  for voice,t in enumerate(times):
   if t+d>span:continue
   if any((abs(x-seq[j][0])<1 and t!=a)or (x-seq[j][0]>7 and t<=a) for j,(a,k,q)in enumerate(trace) if q and g):continue
   beams={bi for e in g for bi in e['beamids']}
   if any(lines.get(bi,voice)!=voice for bi in beams):continue
   nt=list(times);nt[voice]+=d
   visit(i+1,nt,{**lines,**dict.fromkeys(beams,voice)},trace+[(t,voice,g)],cost+int((v<0 and voice==0)or(v>0 and voice==1)))
 visit(0,[0,0],{},[],0)
 if not solutions:return [],'声部不整合'
 agreed=[]
 for i,(t,v,g)in enumerate(solutions[0][1]):
  if all(opt[i][0]==t for _,opt in solutions):
   agreed.append((t,v if all(opt[i][1]==v for _,opt in solutions) else 2,g))
 return agreed,('二声' if len(agreed)==len(seq)else '二声一部')
def analyze(ns,meta):
 meta['states']=[]
 for e in ns:e.update(source='',voice='未定')
 cue=[e for e in ns if e['small']]
 # A cue-size sequence continuing after a rest may cross staves.
 if cue:
  dur=sum(e['dur']for e in cue)
  offset=sum(d for h,x,d in meta['rests'] if x<cue[-1]['x'])
  for i,e in enumerate(cue):
   if sum(q['dur']for q in cue[i:])+offset==meta['span'] and len(cue[i:])>=2:
    for q in cue[i:]:
     q.update(start=offset,source='小音符積算',voice='小音符');offset+=q['dur']
    break
 for h in [0,1]:
  seq=groups(ns,h,meta);sol,status=solve(seq,meta['span'])
  meta['states'].append(status)
  for t,v,g in sol:
   for e in g:e.update(start=t,voice='単声' if status=='単声' else ['上声','下声','二声未分離'][v],source='音価積算' if status=='単声' else '二声積算')
 anchors=[e for e in ns if e['start']!=None]
 for e in ns:
  if e['start']!=None or e['small']:continue
  times={a['start'] for a in anchors if abs(a['x']-e['x'])<1.4}
  if len(times)==1:e.update(start=times.pop(),source='同時列照合')
 # Find a complete running voice even when another voice starts later.
 for h in [0,1]:
  seq=groups(ns,h,meta)
  if not any(e['start']==None for x,d,g,v in seq for e in g):continue
  paths=[]
  def walk(i,t,path):
   if t>meta['span'] or len(paths)>500:return
   if t==meta['span']:
    paths.append(path);return
   if i==len(seq):return
   if t==0 and seq[i][0]>seq[0][0]+7:return
   x,d,g,v=seq[i]
   if all(e['start'] in (None,t) for e in g) and not any(
    (e['x']<x-7 and e['start']>=t) or(e['x']>x+7 and e['start']<=t)
    for e in ns if e['start']!=None and not e['small']):
    walk(i+1,t+d,path+[(i,t)])
   walk(i+1,t,path)
  if len(seq)<=18:walk(0,0,[])
  if not paths or len(paths)>500:continue
  def rank(path):
   beam={};dirs=set();same=0
   for i,t in path:
    x,d,g,v=seq[i]
    if v:dirs.add(v>0)
    if any(e['start']==t for e in g):same+=1
    for e in g:
     for bi in e['beamids']:beam[bi]=beam.get(bi,0)+1
   split=sum(1 for bi,n in beam.items() if n!=sum(bi in e['beamids']for e in ns))
   return (-split,len(path),same,-len(dirs))
  best=max(map(rank,paths))
  fits=[dict(p)for p in paths if rank(p)==best]
  for i,(x,d,g,v)in enumerate(seq):
   tt={p.get(i)for p in fits}
   if len(tt)==1 and None not in tt:
    for e in g:
     if e['start']==None:e.update(start=next(iter(tt)),source='声部候補積算',voice='通し声部候補')
 # Group displaced heads using exact anchors only.
 for e in ns:
  if e['start']!=None or e['small']:continue
  times={a['start']for a in ns if a['start']!=None and abs(a['x']-e['x'])<=6.9 and a['source']!='近接列推定'}
  if len(times)==1:e.update(start=times.pop(),source='近接列推定')
 # Cue-size melody followed by a normal-size final note.
 for h in (0,1):
  z=[e for e in ns if e['hand']==h]
  if any(e['small'] for e in z) and sum(e['dur']for e in z)==meta['span']:
   t=0
   for e in z:
    e.update(start=t,source='小音符積算',voice='小音符列');t+=e['dur']
 # Two-note tremolo: both notated values share one time interval.
 for a,b,h,k in meta['tremolo']:
  left=[e for e in ns if e['hand']==h and e['x']<a]
  right=[e for e in ns if e['hand']==h and e['x']>b]
  if left and right:
   l,r=left[-1],right[0]
   if l['dur']==r['dur'] and l['start']!=None and l['start']+l['dur']==meta['span']:
    for e in (l,r):e.update(start=l['start'],source='トレモロ'+str(k)+'本',voice='交互打鍵')
 # Follow the shortest moving line when all boundaries agree.
 for h in (0,1):
  seq=groups(ns,h,meta)
  if not seq:continue
  cols=[]
  for item in seq:
   if not cols or item[0]-cols[-1][0][0]>6.9:cols.append([])
   cols[-1].append(item)
  t=0;proposals=[];ok=True
  for col in cols:
   for x,d,g,v in col:
    for e in g:
     if e['start'] not in (None,t):ok=False
     proposals.append((e,t))
   t+=min(z[1]for z in col)
  if ok and t==meta['span']:
   for e,t in proposals:
    if e['start']==None:e.update(start=t,source='短音価列推定')
 for e in ns:
  if e['small'] or e['start']!=None:continue
  times={q['start']for q in ns if q['start']!=None and abs(q['x']-e['x'])<1.4}
  if len(times)==1:e.update(start=times.pop(),source='同時列照合')
 for e in ns:
  if e['small'] or e['start']!=None:continue
  group=[q for q in ns if set(q['beamids'])&set(e['beamids'])]
  left=max((q for q in group if q['x']<e['x']-1),key=lambda q:q['x'],default=None)
  right=min((q for q in group if q['x']>e['x']+1),key=lambda q:q['x'],default=None)
  if left and right and None not in (left['start'],right['start']):
   t=right['start']-e['dur']
   if t-left['start']==e['dur']==right['dur']:e.update(start=t,source='連桁逆算')
