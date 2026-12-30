from fractions import Fraction as F

def anchored(events, anchors, meter, tolerance):
    # A complete contiguous voice supplies exact time anchors, never x interpolation.
    # Other events are assigned only when every event has an unambiguous anchor.
    times=[]
    for x,d,ns in events:
        ts={t for u,t in anchors if abs(u-x)<=tolerance}
        if len(ts)!=1:return None
        t=ts.pop()
        if t+d>meter:return None
        times.append(t)
    if any(a>b for a,b in zip(times,times[1:])):return None
    return times
