"""Revalidate timing by whole-measure connected beam/column constraints.
No song-specific rules. Never stretch durations or assign a midpoint by x alone.
"""
from collections import defaultdict
from fractions import Fraction as F
from statistics import median

def attack_groups(rows):
    stems=defaultdict(list)
    for r in rows:
        if r.get('measure') and r.get('staff') and r.get('onset')!='' and r.get('corrected_duration') and r.get('notation_kind')!='grace_candidate':
            key=(r['page'],r['measure'],r.get('stem') if r.get('stem','')!='' else ('head',r['x'],r['y']))
            stems[key].append(r)
    bybar=defaultdict(list)
    for (p,m,_),g in stems.items():
        if len({F(r['onset']) for r in g})!=1 or len({F(r['corrected_duration']) for r in g})!=1:continue
        # A beam may span either staff; a displaced chord head is not a new attack.
        x=median([r['x'] for r in g]); d=F(g[0]['corrected_duration']);t=F(g[0]['onset'])
        bs=set.intersection(*(set(r.get('beams','').split(';'))-{''} for r in g))
        bybar[(p,m)].append(dict(x=x,d=d,t=t,bs=bs,g=g))
    return bybar

def beam_edges(es):
    groups=defaultdict(list);edges=set()
    for i,e in enumerate(es):
        for b in e['bs']:groups[b].append(i)
    for ids in groups.values():
        ids.sort(key=lambda i:es[i]['x'])
        for a,b in zip(ids,ids[1:]):
            if 0<es[a]['d']<=F(3,4) and 0<es[b]['d']<=F(3,4) and es[a]['x']<es[b]['x']:
                edges.add((a,b,es[a]['d']))
    return edges

def revalidate(rows,bars,windows):
    meters={(b['page'],b['measure']):F(b['expected_quarters']) for b in bars}
    for key,es in attack_groups(rows).items():
        edges=beam_edges(es)
        broken={(a,b) for a,b,d in edges if es[a]['t']+d!=es[b]['t']}
        if not broken:continue
        sp=median([float(r.get('glyph_size') or 20)/4 for e in es for r in e['g']])
        tol=.22*sp
        graph=defaultdict(list)
        def link(a,b,d):
            graph[a].append((b,d));graph[b].append((a,-d))
        for a,b,d in edges:link(a,b,d)
        # Exact vertical alignment across voices/staves (not approximate horizontal rhythm).
        for a,e in enumerate(es):
            for b in range(a+1,len(es)):
                f=es[b]
                if abs(e['x']-f['x'])<=tol:link(a,b,F(0))
        seen=set()
        for root,_ in sorted(broken):
            if root in seen:continue
            offs={root:F(0)};todo=[root];conflict=False
            while todo:
                a=todo.pop()
                for b,d in graph[a]:
                    if b in offs:
                        if offs[b]!=offs[a]+d:conflict=True
                    else:offs[b]=offs[a]+d;todo.append(b)
            seen.update(offs)
            if conflict:continue
            meter=meters[key]
            others=[e for i,e in enumerate(es) if i not in offs]
            # Group votes by written attack column, not chord-note count.
            votes=defaultdict(set)
            for i,o in offs.items():votes[es[i]['t']-o].add(round(es[i]['x']/tol))
            starts=set(votes)
            valid=[]
            for start in starts:
                ts={i:start+o for i,o in offs.items()}
                if any(t<0 or t+es[i]['d']>meter for i,t in ts.items()):continue
                # All visible attacks must retain left-to-right time order.
                if any((e['x']<es[i]['x']-tol and e['t']>t) or (e['x']>es[i]['x']+tol and e['t']<t) for i,t in ts.items() for e in others):continue
                # A physically aligned rest on either staff provides an exact lower
                # bound for the next beamed attack on its own staff.
                blocked=False
                for h in (0,1):
                    win=windows.get((key[1],h))
                    if not win:continue
                    for x,d,ns in win[0]:
                        if ns:continue
                        at={ts.get(i,e['t']) for i,e in enumerate(es) if abs(e['x']-x)<tol}
                        if len(at)!=1:continue
                        t0=next(iter(at))
                        for i,t in ts.items():
                            if not es[i]['bs'] or not any((int(r['staff'])-1)%2==h for r in es[i]['g']):continue
                            if x+tol<es[i]['x'] and t<t0+d:blocked=True
                if blocked:continue
                # Prefer independently supported bar start/end only when the
                # endpoint is already present at the outermost attack.
                lo=min(es[i]['x'] for i in offs);hi=max(es[i]['x'] for i in offs)
                boundary= int(lo<=min(e['x'] for e in es)+tol and any(es[i]['t']==ts[i]==0 for i in offs if es[i]['x']<=lo+tol))
                boundary+=int(hi>=max(e['x'] for e in es)-tol and any(es[i]['t']==ts[i] and ts[i]+es[i]['d']==meter for i in offs if es[i]['x']>=hi-tol))
                valid.append(((boundary,len(votes[start])),start,ts))
            valid.sort(key=lambda v:v[0],reverse=True)
            if not valid or (len(valid)>1 and valid[0][0]==valid[1][0]) or (valid[0][0][0]==0 and valid[0][0][1]<2):continue
            _,_,ts=valid[0]
            for i,t in ts.items():
                for r in es[i]['g']:
                    if F(r['onset'])!=t:r.update(previous_onset=r['onset'],onset=str(t),timeline_status='beam_measure_revalidated_candidate')
                es[i]['t']=t

def solve_remaining(rows,bars):
    """Jointly solve remaining contradicted measures; keep ambiguous optima unresolved.
    Use a lattice derived from actual written durations, not a fixed quantizer.
    """
    from math import lcm
    meters={(b['page'],b['measure']):F(b['expected_quarters']) for b in bars}
    for key,es in attack_groups(rows).items():
        edges=beam_edges(es)
        if not any(es[a]['t']+d!=es[b]['t'] for a,b,d in edges):continue
        sp=median([float(r.get('glyph_size') or 20)/4 for e in es for r in e['g']])
        tol=.22*sp
        graph=defaultdict(list)
        def link(a,b,d):
            graph[a].append((b,d));graph[b].append((a,-d))
        for a,b,d in edges:link(a,b,d)
        for a,e in enumerate(es):
            for b in range(a+1,len(es)):
                if abs(e['x']-es[b]['x'])<=tol:link(a,b,F(0))
        seen=set();comps=[];conflict=False
        for root in range(len(es)):
            if root in seen:continue
            offs={root:F(0)};todo=[root]
            while todo:
                a=todo.pop()
                for b,d in graph[a]:
                    if b in offs:
                        if offs[b]!=offs[a]+d:conflict=True
                    else:offs[b]=offs[a]+d;todo.append(b)
            seen.update(offs);comps.append(offs)
        if conflict:continue
        meter=meters[key];den=lcm(meter.denominator,*(e['d'].denominator for e in es),*(e['t'].denominator for e in es))
        if meter*den>192:continue
        options=[]
        for comp in comps:
            lo=-min(comp.values());hi=min(meter-es[i]['d']-o for i,o in comp.items())
            candidates=[]
            for k in range(int(lo*den),int(hi*den)+1):
                times={i:F(k,den)+o for i,o in comp.items()}
                if any(t<0 or t+es[i]['d']>meter for i,t in times.items()):continue
                # Minimize altered written attack columns, not number of chord heads.
                cost=len({round(es[i]['x']/tol) for i,t in times.items() if t!=es[i]['t']})
                candidates.append((cost,times))
            if not candidates:break
            options.append(sorted(candidates,key=lambda q:q[0]))
        if len(options)!=len(comps):continue
        options.sort(key=len)
        best=10**9;solutions=[];steps=0;aborted=False
        def dfs(k,assigned,cost):
            nonlocal best,steps,aborted,solutions
            steps+=1
            if steps>200000:aborted=True;return
            if cost>best:return
            if k==len(options):
                if cost<best:best=cost;solutions=[]
                if len(solutions)<2:solutions.append(dict(assigned))
                return
            for c,times in options[k]:
                if c+cost>best:break
                # Distinct, clearly separated columns must progress in time;
                # offset chord heads closer than 2 staff spaces may coincide.
                if any((es[i]['x']+2*sp<es[j]['x'] and t>=v) or (es[j]['x']+2*sp<es[i]['x'] and v>=t)
                       for i,t in times.items() for j,v in assigned.items()):continue
                if any((es[i]['x']+2*sp<es[j]['x'] and t>=v) for i,t in times.items() for j,v in times.items()):continue
                dfs(k+1,{**assigned,**times},cost+c)
                if aborted:return
        dfs(0,{},0)
        if aborted or len(solutions)!=1:continue
        for i,t in solutions[0].items():
            for r in es[i]['g']:
                if F(r['onset'])!=t:r.update(previous_onset=r['onset'],onset=str(t),timeline_status='joint_measure_beam_candidate')
