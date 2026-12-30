from collections import defaultdict, Counter
from fractions import Fraction as F

def repair(rows):
    groups=defaultdict(list)
    for r in rows:
        if all(r.get(k,'')!='' for k in ('page','measure','stem','onset','corrected_duration')) and r.get('notation_kind')!='grace_candidate':
            groups[(r['page'],r['measure'],r['stem'])].append(r)
    changes=[]; unresolved=[]
    for key,g in groups.items():
        times=Counter(F(r['onset']) for r in g)
        if len(times)<2:continue
        # Only repair a shared-head outlier with unanimous independent chord peers
        # and a coincident opposite-stem copy at that same time.
        out=[r for r in g if r.get('shared_stem_split') in ('primary','candidate')]
        peers=[r for r in g if r not in out]
        if len(out)!=1 or len(peers)<2 or len({F(r['onset']) for r in peers})!=1:
            unresolved.append(key);continue
        r=out[0]; t=F(peers[0]['onset'])
        copies=[s for s in rows if s.get('page')==r['page'] and s.get('measure')==r['measure'] and s.get('x')==r['x'] and s.get('y')==r['y'] and s.get('stem')!=r['stem'] and s.get('shared_stem_split') in ('primary','candidate') and s.get('onset')!='' and F(s['onset'])==t]
        if len(copies)!=1 or len({F(s['corrected_duration']) for s in g})!=1 or F(r['onset'])==t:
            unresolved.append(key);continue
        changes.append(dict(page=r['page'],measure=r['measure'],x=r['x'],y=r['y'],stem=r['stem'],old=r['onset'],new=str(t)))
        r.update(previous_onset=r['onset'],onset=str(t),timeline_status='shared_head_stem_consistency')
    return changes,unresolved
