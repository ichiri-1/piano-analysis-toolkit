"""Vector repeat / volta recognition and bounded playback-order expansion.

Physical measure ids are immutable. Navigation never rewrites note onsets or
durations. Geometry that cannot be mapped unambiguously stops playback export.
"""
from collections import defaultdict
from itertools import combinations
from fractions import Fraction
from collections import Counter
import re
import fitz
from boundaries import staff_bands, barlines

DOTS={'0xe044','0xe043','0xe1e7','0xe127','dots.dot'}

def _line_width(d):
    return max(d['rect'].width,float(d.get('width') or 0))

def _verticals(ds, bands):
    y,s,l,r=bands[0]; v,t,ll,rr=bands[1]
    out=[]
    for d in ds:
        q=d['rect']
        w=_line_width(d)
        if q.width<.65*s and w<.65*s and q.height>=3.5*s and min(l,ll)-s<=q.x0<=max(r,rr)+s and y-s<=q.y0 and q.y1<=v+5*t:
            out.append(((q.x0+q.x1)/2,q.y0,q.y1,w))
    # Some engravers split vertical bars into staff-local segments.
    groups=[]
    for x,a,b,w in sorted(out):
        if groups and abs(groups[-1][0]-x)<.15*s:
            groups[-1][1].append((a,b,w))
        else: groups.append((x,[(a,b,w)]))
    return [(x,max(w for a,b,w in seg)) for x,seg in groups
            if all(any(a<=top+.35*sp and b>=top+3.65*sp for a,b,w in seg) for top,sp,*_ in bands)]

def _dots(ds, symbols, s):
    result=[(x,y) for code,x,y in symbols if code in DOTS]
    for d in ds:
        q=d['rect']
        if d.get('fill') is not None and .13*s<=q.width<=.65*s and .13*s<=q.height<=.65*s and .7<=q.width/q.height<=1.4:
            # A filled curve is a circle/oval, not a square or stroke.
            if any(i[0]=='c' for i in d['items']):
                result.append(((q.x0+q.x1)/2,(q.y0+q.y1)/2))
    return result

def repeat_geometry(ds, symbols, upper, lower):
    """Return one record per pair of dots plus thick/thin bar evidence."""
    s=(upper[1]+lower[1])/2
    lines=_verticals(ds,(upper,lower))
    dots=_dots(ds,symbols,s)
    found=[]
    for (x1,w1),(x2,w2) in combinations(lines,2):
        if not .22*s<=x2-x1<=1.35*s:continue
        if min(w1,w2)<=0 or max(w1,w2)<1.5*min(w1,w2):continue
        # End repeat: dots left, thin then thick. Start: thick then thin, dots right.
        side=-1 if w2>w1 else 1
        outer=x1 if side==-1 else x2
        if any(x1+.1*s<x<x2-.1*s for x,_ in lines):continue
        matches=[]
        for y,sp,*_ in (upper,lower):
            a=[u for u,v in dots if .05*sp<side*(u-outer)<1.9*sp and abs(v-y-1.5*sp)<.32*sp]
            b=[u for u,v in dots if .05*sp<side*(u-outer)<1.9*sp and abs(v-y-2.5*sp)<.32*sp]
            matches.append(any(abs(u-v)<.45*sp for u in a for v in b))
        if any(matches):
            found.append(dict(x=x2,kind='start' if side==1 else 'end',status='candidate' if all(matches) else 'review_one_staff',evidence='thick_thin+aligned_dots',staff_matches=sum(matches)))
    # SMuFL full repeat-bar glyphs may encode strokes and dots together.
    # Require corroborating symbols in both staves; map to the same candidate.
    for code,kinds in [('0xe040',['start']),('0xe041',['end']),('0xe042',['end','start'])]:
        glyphs=[(x,y) for n,x,y in symbols if n==code]
        top=[x for x,y in glyphs if upper[2]-s<=x<=upper[3]+s and upper[0]-s<=y<=upper[0]+5*s]
        bottom=[x for x,y in glyphs if lower[2]-s<=x<=lower[3]+s and lower[0]-s<=y<=lower[0]+5*s]
        for x in sorted(set(top+bottom)):
            if any(abs(x-u)<.5*s and u<x for u in top+bottom):continue
            both=any(abs(x-u)<.5*s for u in top) and any(abs(x-u)<.5*s for u in bottom)
            for kind in kinds:
                if not any(m['kind']==kind and abs(m['x']-x)<=s for m in found):
                    found.append(dict(x=x,kind=kind,status='candidate' if both else 'review_one_staff',evidence='SMuFL_repeat_bar_glyph',staff_matches=2 if both else 1))
    return found

def _ending_labels(page, upper, next_top=None):
    y,s,l,r=upper
    labels=[]
    # Require an ending label, not an arbitrary digit. Single integer without
    # punctuation is allowed only with a nearby vertical bracket hook.
    for b in page.get_text('dict')['blocks']:
        for ln in b.get('lines',[]):
            for sp in ln['spans']:
                txt=sp['text'].strip()
                if not re.fullmatch(r'\d+(?:\s*[,–-]\s*\d+)*\.?',txt):continue
                x0,y0,x1,y1=sp['bbox']
                if l-s<=x0<=r and y-7*s<=y0<y and y1<=y-.1*s:
                    nums=set()
                    for token in txt.rstrip('.').split(','):
                        token=token.strip()
                        if '–' in token or '-' in token:
                            a,b=map(int,re.split('[-–]',token));nums.update(range(a,b+1))
                        else:nums.add(int(token))
                    if nums and min(nums)>0 and max(nums)<=16:
                        labels.append((x0,y0,x1,y1,nums))
    return labels

def ending_geometry(page, ds, upper, continuation=None):
    y,s,l,r=upper
    horizontals=[]; verticals=[]
    for d in ds:
        for i in d['items']:
            if i[0]!='l':continue
            a,b=i[1:3]
            if abs(a.y-b.y)<.12*s and abs(a.x-b.x)>2*s and y-8*s<=a.y<y-.4*s:
                horizontals.append((min(a.x,b.x),max(a.x,b.x),a.y))
            if abs(a.x-b.x)<.12*s and .5*s<=abs(a.y-b.y)<=3*s:
                verticals.append((a.x,min(a.y,b.y),max(a.y,b.y)))
    result=[]
    for x0,y0,x1,y1,nums in _ending_labels(page,upper):
        eligible=[]
        for a,b,h in horizontals:
            if not -.3*s<=x0-a<=2*s or not -.4*s<=y0-h<=2*s:continue
            if not any(abs(x-a)<.3*s and abs(top-h)<.3*s and bot>h+.35*s for x,top,bot in verticals):continue
            eligible.append((a,b,h))
        if len(eligible)==1:
            a,b,h=eligible[0]
            result.append(dict(left=a,right=b,passes=sorted(nums),closed=any(abs(x-b)<.3*s and abs(top-h)<.3*s and bot>h+.35*s for x,top,bot in verticals)))
        elif eligible: result.append(dict(left=x0,right=x1,passes=sorted(nums),status='review_ambiguous_bracket'))
    if continuation:
        candidates=[]
        for a,b,h in horizontals:
            if not l-s<=a<=l+8*s:continue
            if any(abs(x-a)<.3*s and abs(top-h)<.3*s and bot>h+.35*s for x,top,bot in verticals):continue
            if any(abs(a-z['left'])<s for z in result):continue
            # Continuation line is unlabeled and at the left of the next system.
            if any(a-.3*s<=x0<=a+2*s and -.4*s<=y0-h<=2*s for x0,y0,*_ in _ending_labels(page,upper)):continue
            candidates.append(dict(left=a,right=b,passes=continuation,continued=True,closed=any(abs(x-b)<.3*s and abs(top-h)<.3*s and bot>h+.35*s for x,top,bot in verticals)))
        if len(candidates)==1:result.insert(0,candidates[0])
        elif len(candidates)>1:result.insert(0,dict(left=l,right=l,passes=continuation,status='review_ambiguous_continuation'))
    return result

def add_glyph_cuts(cuts,marks,spacing):
    cuts=list(cuts)
    for m in marks:
        if m['status']=='candidate' and m['evidence']=='SMuFL_repeat_bar_glyph' and not any(abs(x-m['x'])<=spacing for x in cuts):
            cuts.append(m['x'])
    return sorted(cuts)

def measure_layout(path, symbols):
    """Geometry-only audit. Also works for vector fixtures without music fonts."""
    layouts=[]
    with fitz.open(path) as doc:
        legacy=any('Emmentaler' in f[3] for p in doc for f in p.get_fonts())
        number=0
        for p in doc:
            ds=p.get_drawings();bands=staff_bands(ds,legacy);sy=symbols(p,legacy)
            for j in range(0,len(bands)-1,2):
                upper,lower=bands[j:j+2]
                left=min(upper[2],lower[2])-1
                marks=repeat_geometry(ds,sy,upper,lower)
                start_marks=[m['x'] for m in marks
                             if m['kind']=='start' and m['status']=='candidate' and m['x']<=left+8*upper[1]]
                xs=add_glyph_cuts(barlines(ds,upper,lower),marks,upper[1])
                cuts=[left]+[x for x in xs if x>max(upper[2],lower[2])+3
                             and not any(abs(x-u)<=upper[1] for u in start_marks)]
                for a,b in zip(cuts,cuts[1:]):
                    number+=1
                    layouts.append(dict(measure=number,page=p.number+1,system=j//2+1,staff=1,left=a,right=b))
    return layouts

def expand(n, starts, ends, endings=None):
    """Expand well-formed nested repeats and alternate ending membership.
    The ending's owner is the repeat containing its first region, including
    immediately following alternate regions. Raise for ambiguous structure.
    """
    endings=endings or {}
    starts=set(starts);ends=dict(ends)
    if any(not 1<=i<=n for i in starts|set(ends)|set(endings)):
        raise ValueError('measure outside score')
    if any(not 2<=v<=16 for v in ends.values()):raise ValueError('invalid repeat count')
    stack=[]; pairs={}
    for i in range(1,n+1):
        if i in starts:stack.append(i)
        if i in ends:
            if stack:a=stack.pop()
            elif not pairs:a=1
            else:raise ValueError('unpaired end repeat')
            if a in pairs:raise ValueError('ambiguous repeat start')
            pairs[a]=(i,ends[i])
    if stack:raise ValueError('unclosed start repeat')
    owners={}
    for m,p in sorted(endings.items()):
        if not p or min(p)<1:raise ValueError('invalid ending label')
        eligible=[a for a,(b,k) in pairs.items() if a<=m<=b]
        if eligible:owners[m]=max(eligible)
        elif m-1 in owners:owners[m]=owners[m-1]
        else:raise ValueError('ending without associated repeat')
        if max(p)>pairs[owners[m]][1]:raise ValueError('ending exceeds repeat count')
    # Assign each repeat a tail of alternate endings after its end bar.
    tails={a:max([b]+[m for m,owner in owners.items() if owner==a]) for a,(b,k) in pairs.items()}
    # Repeats inside one another may not extend outside the parent.
    for a,(b,k) in pairs.items():
        for aa,(bb,kk) in pairs.items():
            if aa<a<=bb and tails[a]>bb:raise ValueError('crossing repeat regions')
    out=[]
    def section(a,b,active,skip_start=None):
        i=a
        while i<=b:
            if len(out)>max(1024,n*256):raise ValueError('repeat expansion limit')
            owner=owners.get(i)
            if owner is not None and owner in active and active[owner] not in endings[i]:
                i+=1;continue
            if i in pairs and i!=skip_start:
                end,count=pairs[i]
                if tails[i]>b:raise ValueError('repeat outside enclosing region')
                for p in range(1,count+1):
                    section(i,tails[i],{**active,i:p},i)
                i=tails[i]+1
            else:
                out.append(i);i+=1
    section(1,n,{})
    return out

def scan(path,bars,symbols):
    """Map score symbols to physical measure bounds from the rhythm engine."""
    by=defaultdict(list)
    for b in bars:
        if b['staff']==1:by[b['page'],b['system']].append(b)
    starts=set();ends={};members={};marks=[];warnings=[];continuation=None
    with fitz.open(path) as doc:
        legacy=any('Emmentaler' in f[3] for p in doc for f in p.get_fonts())
        for p in doc:
            ds=p.get_drawings();bands=staff_bands(ds,legacy);sy=symbols(p,legacy)
            for j in range(0,len(bands)-1,2):
                upper,lower=bands[j:j+2];s=upper[1]
                local=by.get((p.number+1,j//2+1),[])
                if not local:continue
                local=sorted(local,key=lambda b:b['measure'])
                for mark in repeat_geometry(ds,sy,upper,lower):
                    x=mark['x'];kind=mark['kind']
                    # At a system start, a repeat bar may be after clef/key and
                    # before the first note, not at the left staff edge.
                    edges=[(abs(x-b['right']),b['measure']) for b in local]
                    dist,prev=min(edges)
                    if kind=='start' and x<local[0]['right']-2*s and x<=local[0]['left']+8*s:
                        m=local[0]['measure']
                    elif dist<=1.5*s:m=prev+(kind=='start')
                    else:m=None
                    mark.update(page=p.number+1,system=j//2+1,measure=m)
                    marks.append(mark)
                    if mark['status']!='candidate' or m is None:
                        warnings.append('unresolved repeat at page %s system %s x=%.1f'%(p.number+1,j//2+1,x));continue
                    if kind=='start':starts.add(m)
                    else:ends[m]=2
                regions=ending_geometry(p,ds,upper,continuation)
                if continuation and not any(r.get('continued') for r in regions):
                    warnings.append('open first ending lacks continuation at page %s system %s'%(p.number+1,j//2+1))
                continuation=None
                for region in regions:
                    region.update(page=p.number+1,system=j//2+1,kind='ending')
                    # A bracket should start/end at measure boundaries. A
                    # system-start bracket is allowed after clef/key.
                    left,right=region['left'],region['right']
                    selected=[b for b in local if b['right']>left+.6*s and b['left']<right-.6*s]
                    region['measures']=[b['measure'] for b in selected];marks.append(region)
                    if not selected or region.get('status') or abs(selected[-1]['right']-right)>1.5*s:
                        warnings.append('unresolved ending at page %s system %s'%(p.number+1,j//2+1));continue
                    if any(m in members and members[m]!=set(region['passes']) for m in region['measures']):
                        warnings.append('overlapping ending labels');continue
                    for m in region['measures']:members[m]=set(region['passes'])
                    # An open first ending reaching a system edge normally
                    # continues unless it already reached its repeat end.
                    if not region['closed'] and selected[-1]==local[-1] and selected[-1]['measure'] not in ends and min(region['passes'])==1:
                        continuation=region['passes']
    if continuation:warnings.append('open first ending at score end')
    n=max((b['measure'] for b in bars),default=0)
    if not n:warnings.append('no physical measures identified')
    if not warnings:
        try:order=expand(n,starts,ends,members)
        except ValueError as e:warnings.append(str(e))
    status='review_required' if warnings else ('repeat_order_candidate' if marks else 'linear_no_repeat_detected')
    order=None if warnings else order
    return dict(status=status,physical_measures=n,markers=marks,warnings=warnings,playback_order=order,
                playback_measure_timeline=measure_timeline(bars,order),
                starts=sorted(starts),ends=ends,ending_passes={m:sorted(v) for m,v in members.items()})


def measure_timeline(bars,order):
    """Provisional absolute quarter offsets. Never invent missing lengths."""
    if order is None:return None
    lengths=defaultdict(set);occ=Counter();out=[];t=Fraction(0)
    for b in bars:
        if b.get('expected_quarters'):
            lengths[b['measure']].add(Fraction(b['expected_quarters']))
    for i,m in enumerate(order,1):
        occ[m]+=1;values=lengths[m];d=next(iter(values)) if len(values)==1 else None
        out.append(dict(sequence=i,source_measure=m,occurrence=occ[m],
                        start_quarters=str(t) if t is not None else None,
                        duration_quarters=str(d) if d is not None else None))
        t=t+d if t is not None and d is not None else None
    return out
