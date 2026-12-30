"""Recompute complete voices with explicit tuplet brackets, including sustained overlays."""
from fractions import Fraction as F
from bracket_tuplet import apply

def revalidate(windows,bars,doc,symbols,legacy):
 if legacy:return
 for (m,h),(events,meter,i) in windows.items():
  b=bars[i];p=doc[b['page']-1]
  # Full-measure whole-note chords are an independent sustained voice.
  overlay=[e for e in events if e[2] and e[1]==meter and all(r.get('head')=='whole' and r.get('onset')=='0' for r in e[2])]
  es=[e for e in events if e not in overlay]
  sy=[(c,x,y) for c,x,y in symbols(p,legacy) if b['left']<=x<b['right']]
  out,evidence=apply(es,sy,p.get_drawings())
  if not evidence or sum(d for x,d,ns in out)!=meter:continue
  if any(v[0]-u[0]<1.2 for u,v in zip(out,out[1:])):continue
  # Require explicit bracket to change an actual duration, not merely move attacks.
  if not any(r.get('corrected_duration') and F(r['corrected_duration'])!=d for x,d,ns in out for r in ns):continue
  t=F(0)
  for x,d,ns in out:
   for r in ns:r.update(onset=str(t),corrected_duration=str(d),timeline_status='bracket_complete_voice_revalidated')
   t+=d
  b.update(status='bracket_complete_voice_revalidated',sum_quarters=str(meter*(1+bool(overlay))),tuplet_groups=len(evidence))
