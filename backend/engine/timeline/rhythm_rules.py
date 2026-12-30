from fractions import Fraction as F
from semantics import dotted
from collections import defaultdict

def event_dots(events,rest_y,dots,spacing=4.5,audit=None):
    assigned=defaultdict(list)
    pending=[]
    for x,y in dots:
        candidates=[]
        for i,(xx,d,ns) in enumerate(events):
            positions=[(n['x'],n['y']) for n in ns] or [(xx,rest_y[xx])]
            scores=[x-u+2*abs(y-v) for u,v in positions if .35*spacing<x-u<2.6*spacing and abs(y-v)<.7*spacing]
            if scores:candidates.append((min(scores),i))
        candidates.sort()
        owner=None
        if candidates and (len(candidates)==1 or candidates[1][0]-candidates[0][0]>.15*spacing):
            owner=candidates[0][1];assigned[owner].append(x)
        if owner is None:pending.append((x,y))
        if audit is not None:audit.append(dict(x=x,y=y,owner=owner,status='candidate' if owner is not None else 'ambiguous' if candidates else 'unmatched',options=len(candidates)))
    # A chord may displace dots vertically to avoid collisions. A confirmed
    # column is stronger evidence than distance to an individual head.
    for x,y in pending:
        options=[]
        for i,(xx,d,ns) in enumerate(events):
            if len(ns)<2 or not any(abs(x-u)<.15*spacing for u in assigned[i]):continue
            if min(n['y'] for n in ns)-spacing<=y<=max(n['y'] for n in ns)+spacing and 0<x-xx<4*spacing:options.append(i)
        if len(options)==1:
            i=options[0];assigned[i].append(x)
            if audit is not None:
                for row in audit:
                    if row['x']==x and row['y']==y:row.update(owner=i,status='chord_column_candidate')
    out=[]
    for i,(x,d,ns) in enumerate(events):
        columns=[]
        for u in sorted(assigned[i]):
            if not columns or u-columns[-1]>.25*spacing:columns.append(u)
        # Do not silently truncate triple dots or larger ambiguous groups.
        count=len(columns)
        if count>3:
            if audit is not None:
                for row in audit:
                    if row['owner']==i:row['status']='column_conflict'
            count=0
        out.append((x,dotted(d,count),ns))
    return out
