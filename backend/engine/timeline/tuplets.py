from fractions import Fraction as F

def beam_tuplets(events, symbols, spacing=5):
    '''Only isolated, equally valued, three-event shared-beam groups with a centered 3.
    Ambiguous groups remain unchanged. Returns evidence for audit.'''
    digits={hex(0xe880+n):hex(ord(str(n))) for n in (3,5,6,7)}
    symbols=[(digits.get(c,c),x,y) for c,x,y in symbols]
    groups={}
    for i,(x,d,ns) in enumerate(events):
        if not ns:continue
        ids=set.intersection(*(set(str(n.get('beams','')).split(';'))-{''} for n in ns))
        for b in ids:groups.setdefault(b,[]).append(i)
    proposals={}
    for ids in groups.values():
        ids=tuple(sorted(ids,key=lambda i:events[i][0]))
        for count in (3,5,6,7):
         for start in range(len(ids)-count+1):
          sub=ids[start:start+count]; es=[events[i] for i in sub]
          if len(ids)!=count and any(events[ids[j]][1]==es[0][1] for j in (start-1,start+count) if 0<=j<len(ids)):continue
          if len({e[1] for e in es})!=1 or es[0][1] not in (F(1,2),F(1,4),F(1,8)):continue
          if any(es[0][0]<e[0]<es[-1][0] and i not in sub for i,e in enumerate(events)):continue
          mid=(es[0][0]+es[-1][0])/2; ys=[n['y'] for e in es for n in e[2]]
          matches=[(x,y) for c,x,y in symbols if c==hex(ord(str(count))) and abs(x-mid)<spacing and 0.6*spacing<min(abs(y-v) for v in ys)<9*spacing]
          if len(matches)==1:proposals[sub]=(matches[0],F(4 if count in (5,6,7) else 2,count))
    # Mixed written values: count denotes units, not number of attacks.
    # Require the complete shared beam and a unique centered numeral.
    for ids in groups.values():
        ids=tuple(sorted(set(ids)))
        if len(ids)<2 or len({events[i][1] for i in ids})<2:continue
        if ids!=tuple(range(ids[0],ids[-1]+1)):continue
        es=[events[i] for i in ids]; unit=min(e[1] for e in es)
        if unit not in (F(1,2),F(1,4),F(1,8)):continue
        count=sum(e[1] for e in es)/unit
        if count not in (3,5,6,7):continue
        mid=(es[0][0]+es[-1][0])/2; ys=[n['y'] for e in es for n in e[2]]
        # A printed 3 can count three eighth-note units even when the
        # shortest written subdivision is a sixteenth (six units).
        numerals={int(count)}
        if count==6:numerals.add(3)
        matches=[(x,y,int(chr(int(c,16)))) for c,x,y in symbols if c in {hex(ord(str(n))) for n in numerals} and abs(x-mid)<spacing and .6*spacing<min(abs(y-v) for v in ys)<9*spacing]
        if len(matches)==1 and not any(set(ids)&set(k) for k in proposals):
            x,y,n=matches[0];proposals[ids]=((x,y),F(4 if n in (5,6,7) else 2,n))
    out=list(events); evidence=[]
    for ids,(xy,ratio) in proposals.items():
        if any(set(ids)&set(other) for other in proposals if other!=ids):continue
        for i in ids:
            x,d,ns=out[i];out[i]=(x,d*ratio,ns)
            if ratio.denominator in (5,7):
                for r in ns:r["tuplet_ratio"]=str(ratio)
        evidence.append((ids,xy))
    return out,evidence
