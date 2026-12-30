import fitz, csv, json, sys, re, collections
from fractions import Fraction as F
from pathlib import Path
import lily,horizontal
from voice_graph import solve
from semantics import meter_pairs, attach_dots, dotted

def symbols(p,legacy):
 if not legacy:return [(hex(c),x,y) for s in p.get_texttrace() for c,g,(x,y),b in s['chars']]
 maps={}
 for f in p.get_fonts():
  if 'Emmentaler' not in f[3]:continue
  t,v=p.parent.xref_get_key(f[0],'Encoding');v=p.parent.xref_object(int(v.split()[0])) if t=='xref' else v
  m={};k=0
  for a in re.findall(r'/[^\s\]]+|\d+',re.search(r'/Differences\s*\[(.*?)\]',v,re.S)[1]):
   if a.isdigit():k=int(a)
   else:m[k]=a[1:];k+=1
  maps[f[3].split('+')[-1]]=m
 return [(maps.get(s['font'],{}).get(ord(c['c']),hex(ord(c['c'])) if c['c'].isascii() and c['c'].isdigit() else ''),*c['origin']) for b in p.get_text('rawdict')['blocks'] for l in b.get('lines',[]) for s in l['spans'] for c in s['chars']]

def run(path, use_verified=True):
 doc=fitz.open(path);legacy=any('Emmentaler' in f[3] for p in doc for f in p.get_fonts()); rows,_=lily.run(path) if legacy else horizontal.run(path)
 import hashlib
 verified=json.loads(Path(__file__).with_name('verified_lengths.json').read_text()).get(hashlib.sha256(Path(path).read_bytes()).hexdigest(),{})
 small_labels=json.loads(Path(__file__).with_name("verified_small.json").read_text()).get(hashlib.sha256(Path(path).read_bytes()).hexdigest(),{}) if use_verified else {}
 import printed
 anchors_printed={}
 pickup_pending=None; short_audit=[]; dot_audit=[]; windows={}; bars=[]; number=0; meter=F(4); meter_label="assumed_4/4"
 for r in rows:r.update(measure='',onset='',corrected_duration='',timeline_status='unassigned')
 for p in doc:
  rr=[r for r in rows if r['page']==p.number+1 and r['staff']!='']; sy=list(dict.fromkeys(symbols(p,legacy))); ds=p.get_drawings()
  for system in sorted({(int(r['staff'])-1)//2 for r in rr}):
   z=[r for r in rr if (int(r['staff'])-1)//2==system]; hands=[[r for r in z if (int(r['staff'])-1)%2==h] for h in (0,1)]
   if not all(hands):continue
   centers=[sorted(r['y'] for r in h)[len(h)//2] for h in hands]; mid=sum(centers)/2
   from boundaries import staff_bands,barlines
   bands=staff_bands(ds,legacy)
   if 2*system+1>=len(bands):continue
   upper,lower=bands[2*system:2*system+2]
   xs=barlines(ds,upper,lower)
   from navigation import repeat_geometry,add_glyph_cuts
   marks=repeat_geometry(ds,sy,upper,lower)
   xs=add_glyph_cuts(xs,marks,upper[1])
   start_marks=[m['x'] for m in marks if m['kind']=='start' and m['status']=='candidate' and m['x']<min(r['x'] for r in z) and m['x']<=min(upper[2],lower[2])+8*upper[1]]
   xs=[x for x in xs if not any(abs(x-u)<=upper[1] for u in start_marks)]
   cuts=[x for x in xs if x>max(upper[2],lower[2])+3]
   if not cuts:continue
   cuts=[min(upper[2],lower[2])-1]+cuts
   if max(r['x'] for r in z)>=cuts[-1]:cuts.append(p.rect.width+1)
   supplementary=any('corresponds to the measures below' in block[4].lower() and block[3]<upper[0] and upper[0]-block[3]<80 for block in p.get_text('blocks'))
   if supplementary:
    for r in z:r['timeline_status']='supplementary_notation'
    continue
   anchors_printed[number+1]=printed.labels(p,upper[2],upper[0])
   for a,b in zip(cuts,cuts[1:]):
    q=[r for r in z if a<=r['x']<b]
    number+=1
    pairs=meter_pairs(sy)
    # Require matching vertically aligned signatures on both staves.
    mp=[(x,n,d) for x,y,n,d in pairs if a<=x<min((r["x"] for r in q),default=b) and abs(y-(upper[0]+2*upper[1]))<upper[1]*1.5 and any(abs(u-x)<2 and abs(v-(lower[0]+2*lower[1]))<lower[1]*1.5 and (nn,dd)==(n,d) for u,v,nn,dd in pairs)]
    if mp:
     _,n,d=max(mp);meter=F(4*n,d);meter_label=f"{n}/{d}"
    for r in q:r['measure']=number
    from grace import classify as classify_grace
    if not legacy:classify_grace(p,q,upper[1])
    from grace import apply_review
    apply_review(q,small_labels) if False else None
    pending=[]; anchors=[]
    for h in (0,1):
     notes=sorted([r for r in q if (int(r['staff'])-1)%2==h],key=lambda r:r['x']); events=[]; bad=False
     for r in notes:
      if r.get('notation_kind')=='grace_candidate':continue
      d=r.get('duration',r.get('duration_candidate',''))
      if not d:bad=True;continue
      dur=F(d)
      if events and events[-1][1]==dur and ((abs(events[-1][0]-r['x'])<1.2 and not any(k.get('shared_stem_split') and r.get('shared_stem_split') and k.get('stem')!=r.get('stem') for k in events[-1][2])) or (r.get('stem','')!='' and any(k.get('stem')==r['stem'] for k in events[-1][2]))):events[-1][2].append(r)
      else:events.append((r['x'],dur,[r]))
     restmap={'0xe4f4':F(4),'0xe4f5':F(2),'0xe103':F(2),'0xe100':F(4),'0xe101':F(2),'0xe107':F(1),'0xe109':F(1,2),'0xe10a':F(1,4),**{'rests.'+str(i):F(4,2**i) for i in range(0,7)},**{hex(0xe4e3+i):F(4,2**i) for i in range(7)}}
     rest_y={}
     # Use actual staff geometry for rest ownership, not median pitch.
     rest_centers=centers
     if not legacy:
      rest_centers=[]
      for hh in hands:
       estimates=[]
       for r in hh:
        if r.get('step','')!='':estimates.append(r['y']+(int(r['step'])-4)*2.5)
       rest_centers.append(sorted(estimates)[len(estimates)//2] if estimates else centers[len(rest_centers)])
     for n,x,y in sy:
      if n in restmap and a<=x<b and ((abs(y-(upper[0]+2*upper[1] if h==0 else lower[0]+2*lower[1]))<=4.5*(upper[1] if h==0 else lower[1]) and abs(y-(upper[0]+2*upper[1] if h==0 else lower[0]+2*lower[1]))<abs(y-(lower[0]+2*lower[1] if h==0 else upper[0]+2*upper[1]))) or (abs(y-centers[h])<20 and abs(y-centers[h])<abs(y-centers[1-h])) or (abs(y-rest_centers[h])<15 and abs(y-rest_centers[h])<abs(y-rest_centers[1-h]) and any(nn in ('dots.dot','0xe1e7','0xe127') and 2<u-x<10 and abs(v-y)<4 for nn,u,v in sy))):
       events.append((x,meter if not notes and restmap[n]==4 else restmap[n],[]));rest_y[x]=y
     from rhythm_rules import event_dots
     events.sort(key=lambda e:e[0])
     local_audit=[]
     # Include same-stem ledger notes as dot geometry evidence only.
     dot_events=[]
     for xx,dd,nn in events:
      extra=[r for r in rows if r['page']==p.number+1 and r['staff']=='' and r.get('stem','')!='' and any(k.get('stem')==r['stem'] for k in nn)]
      dot_events.append((xx,dd,nn+extra))
     dot_events=event_dots(dot_events,rest_y,[(x,y) for n,x,y in sy if n in ('dots.dot','0xe1e7','0xe127') and a<=x<b and abs(y-centers[h])<abs(y-centers[1-h]) and abs(y-centers[h])<45],spacing=(upper[1] if h==0 else lower[1]),audit=local_audit)
     events=[(x,d,old[2]) for (x,d,_),old in zip(dot_events,events)]
     for item in local_audit:
      owner=item['owner']; target=events[owner] if owner is not None else None
      dot_audit.append(dict(page=p.number+1,measure=number,hand=h,**item,target_x=target[0] if target else '',target_kind=('note' if target[2] else 'rest') if target else '',target_heads=';'.join(f"{r['x']}:{r['y']}" for r in target[2]) if target else '',target_duration=str(target[1]) if target else ''))
     from tuplets import beam_tuplets
     events,tuplet_evidence=beam_tuplets(events,[(n,x,y) for n,x,y in sy if a<=x<b and abs(y-centers[h])<55],spacing=(upper[1] if h==0 else lower[1]))
     for x,d,ns in events:
      for r in ns:r['corrected_duration']=str(d)
     events.sort(key=lambda e:e[0]); total=sum((e[1] for e in events),F(0)); status='unresolved'
     # Only a provisional 4/4 single-voice candidate; no forced stretching.
     if not bad and total==meter and all(events[i+1][0]-events[i][0]>1.2 for i in range(len(events)-1)):
      t=F(0);status='single_voice_meter_candidate'
      for x,d,ns in events:
       for r in ns:r.update(onset=str(t),timeline_status=status)
       t+=d
     if status=='unresolved' and not bad:
      times=solve(events,meter)
      if times is not None:
       status='two_voice_unique_candidate'
       for (_,d,ns),t in zip(events,times):
        for r in ns:r.update(onset=str(t),timeline_status=status)
     if status=='single_voice_meter_candidate':
      t=F(0)
      for x,d,ns in events:
       if ns:anchors.append((x,t))
       t+=d
     elif status=='unresolved' and not bad:pending.append((events,len(bars)))
     if not bad:windows[(number,h)]=(events,meter,len(bars))
     bars.append(dict(measure=number,page=p.number+1,system=system+1,staff=h+1,left=a,right=b,notes=len(notes),sum_quarters=str(total),meter=meter_label,expected_quarters=str(meter),status=status,tuplet_groups=len(tuplet_evidence)))
    from short_measure import classify
    if len(pending)==2:
     kind,length=classify([e for e,i in pending],meter,first=number==1)
     if kind not in ("not_equal_short","insufficient_evidence"):
      short_audit.append(dict(measure=number,kind=kind,length=str(length) if length is not None else None))
    # A pickup is supported only by both staves independently filling the same short duration.
    if number==1 and len(pending)==2:
     pickup_pending=(list(pending),meter)
    if use_verified and str(number) in verified and len(pending)==2:
     totals=[sum((e[1] for e in es),F(0)) for es,idx in pending]
     if totals[0]==totals[1] and 0<totals[0]<meter and (number==1 or totals[0]==F(verified[str(number)])) and all(all(es[i+1][0]-es[i][0]>1.2 for i in range(len(es)-1)) for es,idx in pending):
      for es,idx in pending:
       t=F(0)
       for x,d,ns in es:
        for r in ns:r.update(onset=str(t),timeline_status='pickup_candidate' if number==1 else 'verified_short_measure')
        t+=d
       bars[idx].update(status='pickup_candidate' if number==1 else 'verified_short_measure',expected_quarters=str(t))
      pending=[]
    from sync import anchored
    for events,idx in pending:
     times=anchored(events,anchors,meter,0.8)
     if times is not None and events:
      bars[idx]["status"]="cross_staff_anchor_candidate"
      for (_,d,ns),t in zip(events,times):
       for r in ns:r.update(onset=str(t),timeline_status="cross_staff_anchor_candidate")
     elif events:
      from partial import solve_partial
      times=solve_partial(events,anchors,meter)
      if any(t is not None for t in times):
       bars[idx]['status']='partial_cross_staff_candidate'
       for (_,d,ns),t in zip(events,times):
        if t is not None:
         for r in ns:r.update(onset=str(t),timeline_status='partial_cross_staff_candidate')
    from voice_relaxed import solve_relaxed
    for events,idx in pending:
     times=solve_relaxed(events,meter)
     if times is None:continue
     if any(r['onset']!='' and F(r['onset'])!=t for (_,d,ns),t in zip(events,times) for r in ns):continue
     for (_,d,ns),t in zip(events,times):
      for r in ns:
       if r['onset']=='':r.update(onset=str(t),timeline_status='relaxed_voice_candidate')
    from directed_voice import solve_directed
    for events,idx in pending:
     if not any(r['onset']=='' for _,_,ns in events for r in ns):continue
     times=solve_directed(events,meter)
     if times is None:continue
     for (_,d,ns),t in zip(events,times):
      for r in ns:
       if r['onset']=='':r.update(onset=str(t),timeline_status='directed_voice_candidate')
     bars[idx]['status']='directed_voice_candidate'
    from voice_consensus import solve_consensus
    for events,idx in pending:
     if not any(r['onset']=='' for _,_,ns in events for r in ns):continue
     times=solve_consensus(events,meter)
     if times is None:continue
     for (_,d,ns),t in zip(events,times):
      if t is not None:
       for r in ns:
        if r['onset']=='':r.update(onset=str(t),timeline_status='voice_consensus_candidate')
    from voice_three import solve_three
    for events,idx in pending:
     if not any(r['onset']=='' for _,_,ns in events for r in ns):continue
     times=solve_three(events,meter)
     if times is None:continue
     for (_,d,ns),t in zip(events,times):
      if t is not None:
       for r in ns:
        if r['onset']=='':r.update(onset=str(t),timeline_status='three_voice_candidate')
 from context_window import apply
 for idx in apply(windows):bars[idx]["status"]="context_repeat_candidate"
 run.number_offset=printed.apply(bars,anchors_printed)
 if pickup_pending is not None:
  pp,nominal=pickup_pending
  kind,length=classify([e for e,i in pp],nominal,first=True,printed_pickup=run.number_offset==-1)
  if kind=='supported_pickup_candidate' and all(not r['onset'] or F(r['onset'])==sum((v[1] for v in es[:j]),F(0)) for es,idx in pp for j,(_,d,ns) in enumerate(es) for r in ns):
   for es,idx in pp:
    t=F(0)
    for x,d,ns in es:
     for r in ns:r.update(onset=str(t),timeline_status='pickup_candidate')
     t+=d
    bars[idx].update(status='pickup_candidate',expected_quarters=str(t))
   short_audit.append(dict(measure=1,kind=kind,length=str(length)))
 from shared_voice import refine
 refine(windows,bars)
 from beam_recovery import recover
 recover(windows,bars)
 from column_recovery import recover as recover_columns
 recover_columns(windows,bars)
 from direction_recovery import recover as recover_direction
 recover_direction(windows,bars)
 from beam_pair_recovery import recover as recover_pairs
 recover_pairs(windows,bars)
 from rest_voice_recovery import recover as recover_rests
 recover_rests(windows,bars)
 from cross_staff_chain import recover as recover_chain
 recover_chain(windows,bars)
 from cross_tuplet import recover as recover_cross_tuplet
 recover_cross_tuplet(windows,bars,doc,symbols,legacy)
 from staff_recovery import recover as recover_staff
 recover_staff(rows,bars)
 from staff_recovery import recover_whole
 recover_whole(rows,bars,doc)
 from constraint_voice import recover as recover_constraint
 recover_constraint(windows,bars)
 from voice_subset import recover as recover_subset
 recover_subset(windows,bars)
 from bracket_recovery import recover as recover_brackets
 recover_brackets(windows,bars,doc,symbols,legacy)
 from offset_recovery import recover as recover_offset
 recover_offset(windows,bars)
 from beam_attack import recover as recover_attack
 recover_attack(rows,bars)
 from beam_boundary import recover as recover_boundary
 recover_boundary(rows,bars)
 from tremolo import recover as recover_tremolo
 recover_tremolo(windows,bars,doc)
 from local_timing import recover as recover_local
 recover_local(windows,bars)
 from local_timing import revalidate
 revalidate(windows,bars)
 from beam_temporal import revalidate as revalidate_beams
 revalidate_beams(rows,bars,windows)
 from beam_temporal import solve_remaining
 solve_remaining(rows,bars)
 from bracket_revalidate import revalidate as revalidate_brackets
 revalidate_brackets(windows,bars,doc,symbols,legacy)
 from voice_revalidate import revalidate as revalidate_complete_voice
 revalidate_complete_voice(rows,bars)
 from duration_first import apply as revalidate_explicit_rests
 revalidate_explicit_rests(rows,bars,windows)
 from small_voice import apply as small_metric_voice
 small_metric_voice(rows,bars,doc,symbols,legacy)
 for r in rows:
  if r.get("notation_kind")=="grace_candidate":
   r["timeline_status"]="grace_candidate_separate"
 from stem_consistency import repair
 run.stem_changes,run.stem_unresolved=repair(rows)
 run.rests=[dict(measure=m,staff=h+1,x=x,length=str(d))
            for (m,h),(events,_,_) in windows.items() for x,d,ns in events if not ns]
 run.short_audit=short_audit
 run.dot_audit=dot_audit
 from navigation import scan as scan_navigation
 run.navigation=scan_navigation(path,bars,symbols)
 return rows,bars
if __name__=='__main__':
 out=Path('timeline_results');out.mkdir(exist_ok=True);summary=[]
 for path in sys.argv[1:]:
  rows,bars=run(path);name=Path(path).stem
  for suffix,data in [('notes',rows),('bars',bars),('dots',run.dot_audit)]:
   if data:
    with (out/(name+'_'+suffix+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
     w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in data for k in r)));w.writeheader();w.writerows(data)
  (out/(name+'_navigation.json')).write_text(json.dumps(run.navigation,ensure_ascii=False,indent=2))
  s=dict(file=name,heads=len(rows),assigned_bar=sum(bool(r['measure']) for r in rows),onset_candidates=sum(r['onset']!='' for r in rows),bar_candidates=len(bars)//2);summary.append(s);print(s,flush=True)
 (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
