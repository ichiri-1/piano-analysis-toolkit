"""Dynamic programming over rest ownership, keeping consensus rather than all paths."""
from fractions import Fraction as F
from collections import defaultdict

def solve(seq,meter,voices=1,both=True):
    # Each event is (x, duration, voice index or None for rest, notes).
    # Optional rests in one-voice mode; exclusive assignment in two-voice mode.
    states={(F(0),)*voices:{}}
    for x,d,v,ns in sorted(seq,key=lambda e:e[0]):
        nxt={}
        for clocks,history in states.items():
            choices=range(voices) if v is None else (v,)
            choices=list(choices)+([-1] if v is None and voices==1 else [])
            for i in choices:
                if i<0:key=clocks;t=None
                else:
                    t=clocks[i]
                    if t+d>meter or any(r.get('onset','')!='' and F(r['onset'])!=t for r in ns):continue
                    key=clocks[:i]+(t+d,)+clocks[i+1:]
                dest=nxt.setdefault(key,{})
                for k,ts in history.items():dest.setdefault(k,set()).update(ts)
                for r in ns:dest.setdefault(id(r),set()).add(t)
        if not nxt:return None
        states=nxt
    result=states.get((meter,)*voices)
    return result
