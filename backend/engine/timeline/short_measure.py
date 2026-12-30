"""Conservative short-measure diagnostics; never infer a duration from spacing."""
from fractions import Fraction as F

def classify(events, meter, first=False, last=False, printed_pickup=False, tolerance=1.2):
    if len(events)!=2 or any(not e for e in events): return 'insufficient_evidence',None
    totals=[sum((d for x,d,n in e),F(0)) for e in events]
    if totals[0]!=totals[1] or not 0<totals[0]<meter:return 'not_equal_short',None
    if any(any(b[0]-a[0]<=tolerance for a,b in zip(e,e[1:])) for e in events):return 'ambiguous_voice',None
    # Coincident graphical attacks must agree in musical time. Noncoincident attacks
    # must preserve order across staves; no horizontal distance-to-duration mapping.
    attacks=[]
    for h,e in enumerate(events):
        t=F(0)
        for x,d,n in e:
            if n:attacks.append((x,t,h))
            t+=d
    for x,t,h in attacks:
        for y,u,k in attacks:
            if h==k:continue
            if abs(x-y)<=tolerance and t!=u:return 'cross_staff_conflict',None
            if x+tolerance<y and t>u:return 'cross_staff_conflict',None
    if first and printed_pickup:return 'supported_pickup_candidate',totals[0]
    return ('terminal_short_review' if last else 'interior_short_review'),totals[0]
