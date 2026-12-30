"""Conservative pitch candidates from PDF glyphs and existing timeline CSV. No XML."""
import collections
from pathlib import Path
from fractions import Fraction
import fitz
from boundaries import staff_bands
A={0xe260:-1,0xe261:0,0xe262:1,0xe263:2,0xe264:-2,0xe10e:1,0xe114:-1,0xe113:0}
C={0xe050:30,0xe062:18,0xe19e:30,0xe19c:18}
N='CDEFGAB'; ORD={1:'FCGDAEB',-1:'BEADGCF'}
def letter(y,top,sp,clef):return N[(clef+round((top+4*sp-y)/(sp/2)))%7]
def classify_courtesies(keys, tails):
    """Confirm a system-end signature against the very next grand staff."""
    initial = {(r['page'], r['staff']): (r['key'], r['sign'])
               for r in keys if r['status'] == 'candidate'}
    systems = sorted({(r['page'], (r['staff'] + 1)//2) for r in keys})
    for (page, system), (next_page, following) in zip(systems, systems[1:]):
        pair = [(page, 2*system - hand) for hand in (1, 0)]
        signatures = [initial.get((next_page, 2*following - hand)) for hand in (1, 0)]
        if not signatures[0] or signatures[0] != signatures[1]:
            continue
        letters, sign = signatures[0]
        if not letters or any(key not in tails for key in pair):
            continue
        if any(tails[key][0] != (letters, sign) for key in pair):
            continue
        for key in pair:
            for mark in tails[key][1]:
                mark.update(status='courtesy_key', next_page=next_page,
                            next_system=following, key=letters)


def run(pdf, rows, bars):
 name=Path(pdf).stem
 audit=[]; keys=[]; stats=collections.Counter(); tails={}
 for p in fitz.open(pdf):
  page=p.number+1; bands=staff_bands(p.get_drawings()); chars=[(c,x,y) for s in p.get_texttrace() for c,g,(x,y),b in s['chars'] if c in A or c in C]; pr=[r for r in rows if int(r['page'])==page]; pb=[b for b in bars if int(b['page'])==page]
  for i,(top,sp,l,rr) in enumerate(bands,1):
   ns=[r for r in pr if r['staff']==str(i)]; ns.sort(key=lambda r:float(r['x'])); cs=sorted((x,C[c]) for c,x,y in chars if c in C and top-sp*.2<=y<=top+4.2*sp); marks=sorted((x,y,A[c],c) for c,x,y in chars if c in A and min(range(len(bands)),key=lambda j:abs(y-bands[j][0]-2*bands[j][1]))==i-1); used=set(); key=None; events=[]
   if not ns:continue
   if cs:
    cx,cl=cs[0]; prefix=[m for m in marks if cx<m[0]<float(ns[0]['x']) and m[0]-cx<12*sp and top-sp<=m[1]<=top+5*sp]; group=[]; prev=cx
    for m in prefix:
     if m[0]-prev>4*sp if not group else m[0]-prev>1.5*sp:break
     group.append(m);prev=m[0]
    if group:
     sign=group[0][2]; letters=''.join(letter(m[1],top,sp,cl) for m in group)
     if sign in ORD and all(m[2]==sign for m in group) and letters==ORD[sign][:len(group)]:key={a:sign for a in letters};used.update(group)
    elif not prefix:key={}
   keys.append(dict(song=name,page=page,staff=i,key=''.join(key or {}) if key is not None else '?',sign=next(iter(key.values()),0) if key is not None else '',status='candidate' if key is not None else 'unresolved'))
   # Match accidental to nearest following note on same staff step; retain ambiguous/unmatched marks.
   direct=collections.defaultdict(list); uncertain=set(); changes={}
   sb=[b for b in pb if int(b['system'])==(i+1)//2 and int(b['staff'])==(i-1)%2+1]
   for b in sb:
    mn=b['measure']; bn=[r for r in ns if r['measure']==mn]
    if not bn:continue
    left=float(b['left']); firstx=min(float(r['x']) for r in bn)
    group=[m for m in marks if m not in used and left-.2*sp<=m[0]<firstx and m[0]-left<10*sp and top-sp<=m[1]<=top+5*sp]
    if len(group)<2:continue
    cl=next((v for x,v in reversed(cs) if x<group[0][0]),None)
    if cl is None:continue
    sign=group[0][2]; letters=''.join(letter(m[1],top,sp,cl) for m in group)
    if sign in ORD and all(m[2]==sign for m in group) and letters==ORD[sign][:len(group)] and all(b[0]-a[0]<1.5*sp for a,b in zip(group,group[1:])):
     changes[mn]={a:sign for a in letters};used.update(group)
     keys.append(dict(song=name,page=page,staff=i,key=letters,sign=sign,status='inline_measure_'+mn))
   staff_start=len(audit)
   for m in marks:
    if m in used:continue
    x,y,a,c=m; cand=[r for r in ns if .1*sp<float(r['x'])-x<4*sp and abs(float(r['y'])-y)<.22*sp]; cand.sort(key=lambda r:float(r['x']))
    if cand:
     first=cand[0]; targets=[r for r in cand if abs(float(r['x'])-float(first['x']))<.12*sp and r['measure']==first['measure']];
     for r in targets:direct[id(r)].append(a)
     status='matched_candidate'
    else:
     status='unmatched';
     for b in sb:
      if float(b['left'])<=x<=float(b['right']):uncertain.add(b['measure'])
    audit.append(dict(song=name,page=page,staff=i,x=x,y=y,code=hex(c),alter=a,status=status,target_x=first['x'] if cand else '',measure=first['measure'] if cand else ''))
   if sb and cs:
    edge=max(float(b['right']) for b in sb)
    tail=[a for a in audit[staff_start:] if a['x']>edge]
    if tail and all(a['status']=='unmatched' for a in tail):
     sign=tail[0]['alter']
     letters=''.join(letter(a['y'],top,sp,cs[-1][1]) for a in tail)
     if (sign in ORD and letters==ORD[sign][:len(tail)] and
         tail[0]['x']>float(ns[-1]['x']) and tail[0]['x']-edge<4*sp and
         all(a['alter']==sign and top-sp<=a['y']<=top+5*sp for a in tail) and
         all(0<b['x']-a['x']<1.6*sp for a,b in zip(tail,tail[1:]))):
      tails[page,i]=((letters,sign),tail)
   state={};last=None
   from itertools import groupby
   def timekey(r):
    return (int(r['measure']) if r['measure'] else 99999, Fraction(r['onset']) if r['onset'] else Fraction(0), float(r['x']) if not r['onset'] else 0)
   for _, batch in groupby(sorted(ns,key=timekey),key=timekey):
    batch=list(batch); mn=batch[0]['measure']
    if mn!=last:state={};last=mn;key=changes.get(last,key)
    explicit=collections.defaultdict(set)
    for r in batch:
     if r['natural_midi']:explicit[int(r['natural_midi'])].update(direct.get(id(r),[]))
    for n, vals in explicit.items():
     if len(vals)==1:state[n]=next(iter(vals))
     elif len(vals)>1:state[n]=None
    for r in batch:
     n=int(r['natural_midi']) if r['natural_midi'] else None; a=direct.get(id(r),[])
     k=N[[0,2,4,5,7,9,11].index(n%12)] if n is not None and n%12 in [0,2,4,5,7,9,11] else None
     if n is None or k is None or key is None or mn in uncertain or len(set(a))>1:continue
     alter=a[0] if a else state.get(n,key.get(k,0))
     if alter is None:continue
     r['pitch_candidate']=n+alter;r['alter_candidate']=alter;r['pitch_source']='explicit' if a else 'measure_state' if n in state else 'key_signature';stats['assigned']+=1;stats['changed']+=bool(alter)

 for r in rows:
  for k in ('pitch_candidate','alter_candidate','pitch_source'):r.setdefault(k,'')
 classify_courtesies(keys,tails)
 return dict(song=name,heads=len(rows),assigned=stats['assigned'],changed=stats['changed'],unresolved=len(rows)-stats['assigned'],unmatched=sum(a['status']=='unmatched' for a in audit)),keys,audit
