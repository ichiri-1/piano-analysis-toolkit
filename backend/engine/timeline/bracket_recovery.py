from fractions import Fraction as F
from bracket_tuplet import apply

def recover(windows,bars,doc,symbols,legacy):
 if legacy:return
 for (m,h),(events,meter,i) in windows.items():
  if not any(not r['onset'] for x,d,ns in events for r in ns):continue
  b=bars[i]; p=doc[b['page']-1]; sy=symbols(p,legacy)
  es,evidence=apply(events,[(c,x,y) for c,x,y in sy if b['left']<=x<b['right']],p.get_drawings())
  if not evidence or sum(d for x,d,ns in es)!=meter:continue
  if any(es[j+1][0]-es[j][0]<=1.2 for j in range(len(es)-1)):continue
  t=F(0); plan=[]
  for x,d,ns in es:
   plan.extend((r,t,d) for r in ns);t+=d
  if any(r['onset'] and F(r['onset'])!=t for r,t,d in plan):continue
  for r,t,d in plan:r.update(onset=str(t),corrected_duration=str(d),timeline_status='bracket_tuplet_candidate')
  b.update(sum_quarters=str(meter),status='bracket_tuplet_candidate',tuplet_groups=b['tuplet_groups']+len(evidence))
