def solve_partial(events, anchors, meter, tolerance=.8):
    out=[]
    for x,d,ns in events:
        ts={t for u,t in anchors if abs(u-x)<=tolerance and t+d<=meter}
        out.append(next(iter(ts)) if len(ts)==1 else None)
    known=[t for t in out if t is not None]
    return out if known==sorted(known) else [None]*len(events)
