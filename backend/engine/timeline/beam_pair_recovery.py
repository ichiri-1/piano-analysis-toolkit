from fractions import Fraction as F
from collections import defaultdict

def recover(windows,bars):
    for m in {k[0] for k in windows}:
        pair=[windows[k] for k in ((m,0),(m,1)) if k in windows]
        if not pair: continue
        meter=pair[0][1]
        heads=[r for es,_,_ in pair for _,_,ns in es for r in ns]
        groups=defaultdict(lambda:defaultdict(list))
        for r in heads:
            if r.get('stem','')!='' and r.get('beams'):
                for b in str(r['beams']).split(';'): groups[b][r['stem']].append(r)
        proposals=defaultdict(set)
        for stems in groups.values():
            if len(stems)!=2: continue
            a,b=sorted(stems.values(),key=lambda ns:min(r['x'] for r in ns))
            if any(len({r['corrected_duration'] for r in ns})!=1 for ns in (a,b)):continue
            if not set(str(a[0]['beams']).split(';'))==set(str(b[0]['beams']).split(';')):continue
            if a[0].get('stem_direction')!=b[0].get('stem_direction'):continue
            d,e=F(a[0]['corrected_duration']),F(b[0]['corrected_duration'])
            if not 0<d<=F(1,2) or not 0<e<=F(1,2):continue
            # Only fill a pair bracketed by independent known time columns.
            for src,dst,offset in ((a,b,d),(b,a,-d)):
                ts={F(r['onset']) for r in src if r['onset']}
                if len(ts)!=1 or any(r['onset'] for r in dst):continue
                t=next(iter(ts))+offset; x=min(r['x'] for r in dst); dur=F(dst[0]['corrected_duration'])
                if t<0 or t+dur>meter:continue
                left=[F(r['onset']) for r in heads if r['onset'] and r['x']<x-1.2]
                right=[F(r['onset']) for r in heads if r['onset'] and r['x']>x+1.2]
                if not left or not right or not max(left)<=t<=min(right):continue
                for r in dst:proposals[id(r)].add(t)
        for r in heads:
            if not r['onset'] and len(proposals[id(r)])==1:r.update(onset=str(next(iter(proposals[id(r)]))),timeline_status='beam_pair_candidate')
