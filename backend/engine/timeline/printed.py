"""Read printed numbers near system starts, infer the index offset by consensus."""
from collections import Counter
def labels(page,x,y):
    hits=[(y-w[3],int(w[4])) for w in page.get_text('words') if w[4].isdigit() and abs(w[0]-x)<14 and 2<y-w[3]<34]
    if not hits:return []
    return [n for d,n in hits if d<=min(hits)[0]+2]
def apply(rows,anchors):
    offsets=Counter(a[0]-i for i,a in anchors.items() if len(a)==1)
    off=None
    if offsets:
        k,v=offsets.most_common(1)[0]
        if v>=2 and v*2>sum(offsets.values()):off=k
    for r in rows:
        i=r['measure']; value=None if off is None else i+off
        if i in anchors and anchors[i] and anchors[i]!=[value]:value=None
        r['printed_number_candidate']=value
        r['number_source']='unknown' if value is None else ('printed' if anchors.get(i) else 'inferred')
    return off
