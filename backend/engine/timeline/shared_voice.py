"""Conservative onset candidates for intermittent polyphony. Units are quarters."""
from fractions import Fraction as F
from itertools import combinations

def resolve(events,meter,anchors):
    voices={'up':{},'down':{}}
    rests=[]
    heads=[]
    for x,d,ns in events:
        if not ns:
            rests.append((x,d))
        for r in ns:
            heads.append(r)
            direction=r.get('stem_direction')
            if direction not in voices or r.get('stem','')=='':return {}
            chord=voices[direction].setdefault(r['stem'],(r['x'],d,[]))
            if chord[1]!=d:return {}
            chord[2].append(r)
    if not all(voices.values()) or len(rests)>8:return {}
    solutions=[]
    for voice in voices.values():
        notes=list(voice.values())
        if len(notes)<2:continue
        for k in range(len(rests)+1):
            for subset in combinations(rests,k):
                seq=sorted(notes+[(x,d,[]) for x,d in subset],key=lambda v:v[0])
                if sum(d for x,d,n in seq)!=meter:continue
                if any(b[0]-a[0]<1.2 for a,b in zip(seq,seq[1:])):continue
                t=F(0)
                grid=list(anchors)
                for x,d,ns in seq:
                    grid.extend((r['x'],t) for r in ns)
                    t+=d
                times={}
                for r in heads:
                    match={t for x,t in grid if abs(x-r['x'])<0.65}
                    if len(match)!=1:break
                    times[id(r)]=match.pop()
                else:
                    if any(times[id(ns[0])]+d>meter or any(times[id(r)]!=times[id(ns[0])] for r in ns)
                           for v in voices.values() for x,d,ns in v.values()):continue
                    if any(times[id(a[2][0])]+a[1]>times[id(b[2][0])]
                           for v in voices.values() for s in [sorted(v.values(),key=lambda z:z[0])] for a,b in zip(s,s[1:])):continue
                    if any(r.get('onset','')!='' and F(r['onset'])!=times[id(r)] and not r.get('shared_stem_split') for r in heads):continue
                    solutions.append(times)
    return solutions[0] if solutions and all(s==solutions[0] for s in solutions) else {}

def refine(windows,bars):
    for (m,h),(events,meter,i) in windows.items():
        heads=[r for x,d,ns in events for r in ns]
        if not any(r['onset']=='' or r.get('shared_stem_split') for r in heads):continue
        other=windows.get((m,1-h))
        anchors=[]
        if other and other[1]==meter:
            anchors=[(r['x'],F(r['onset'])) for x,d,ns in other[0] for r in ns if r['timeline_status']=='single_voice_meter_candidate']
        times=shared_columns(events,meter) or resolve(events,meter,anchors)
        if times:
            for r in heads:
                if r['onset']!=str(times[id(r)]):
                    r.update(previous_onset=r['onset'],onset=str(times[id(r)]),timeline_status='stem_meter_candidate')
                    bars[i]['status']='stem_meter_candidate'

    synchronize(windows,bars)

def shared_columns(events,meter):
    # Unison duplicates with identical rhythm count once even across direction changes.
    seq=[]
    for x,d,ns in events:
        if seq and abs(x-seq[-1][0])<1.2:
            if not any(a['stem']==b['stem'] for a in ns for b in seq[-1][2]) and not any(a.get('shared_stem_split') and b.get('shared_stem_split') and a['x']==b['x'] and a['y']==b['y'] for a in ns for b in seq[-1][2]):return {}
            seq[-1][2].extend(ns)
            seq[-1]=(seq[-1][0],max(d,seq[-1][1]),seq[-1][2])
        else:seq.append((x,d,list(ns)))
    if len(seq)==len(events) or sum(d for x,d,ns in seq)!=meter:return {}
    t=F(0)
    result={}
    for x,d,ns in seq:
        for r in ns:result[id(r)]=t
        t+=d
    return result

def synchronize(windows,bars):
    from collections import defaultdict
    for (m,h),(es,meter,i) in windows.items():
        if h or (m,1) not in windows:continue
        pair=[windows[m,k] for k in (0,1)]
        heads=[r for events,_,_ in pair for x,d,ns in events for r in ns]
        if not any(r.get('shared_stem_split') for r in heads):continue
        def put(r,t,label):
            if t>=0 and t+F(r['corrected_duration'])<=meter and r['onset']!=str(t):
                r.setdefault('previous_onset',r['onset'])
                r.update(onset=str(t),timeline_status=label)
        for events,_,idx in pair:
            for direction in ('up','down'):
                stems=defaultdict(list)
                for x,d,ns in events:
                    for r in ns:
                        if r.get('stem_direction')==direction:stems[r['stem']].append(r)
                seq=sorted(stems.values(),key=lambda ns:ns[0]['x'])
                if len(seq)<4 or not any(r.get('shared_stem_split') for ns in seq for r in ns):continue
                t=F(0)
                grid={}
                for ns in seq:
                    if any(r['onset']!=str(t) for r in ns):break
                    grid[ns[0]['x']]=t
                    t+=F(ns[0]['corrected_duration'])
                else:
                    if t==meter and len(grid)==len(seq):
                        for r in heads:
                            if r['x'] in grid:put(r,grid[r['x']],'aligned_voice_candidate')
        beams=defaultdict(lambda:defaultdict(list))
        for r in heads:
            if r.get('beams'):beams[str(r['beams']).split(';')[0]][r['stem']].append(r)
        for group in beams.values():
            seq=sorted(group.values(),key=lambda ns:ns[0]['x'])
            if len(seq)<3 or any(r['corrected_duration']!='1/2' for ns in seq for r in ns):continue
            starts=defaultdict(set)
            for j,ns in enumerate(seq):
                x=ns[0]['x']
                for r in heads:
                    if r['x']==x and r['onset']!='':starts[F(r['onset'])-F(j,2)].add(j)
            good=[t for t,v in starts.items() if len(v)>=2 and 0<=t<=meter-F(len(seq),2)]
            # A primary beam finishing the bar may pass into the other staff.
            cross=len({r['staff'] for ns in seq for r in ns})>1
            end=meter-F(len(seq),2)
            terminal=cross and len(seq)==4 and seq[-1][0]['x']==max(r['x'] for r in heads) and any(r.get('shared_stem_split') for ns in seq for r in ns) and end in starts
            if terminal:good=[end]
            if len(good)!=1:continue
            for j,ns in enumerate(seq):
                for r in heads:
                    if r['x']==ns[0]['x'] and (terminal or r['onset']=='' or r.get('shared_stem_split')):
                        put(r,good[0]+F(j,2),'beam_alignment_candidate')
        first=min(r["x"] for r in heads)
        if any(r["x"]==first and r["onset"]=="0" for r in heads):
            for r in heads:
                if r["x"]==first and r["onset"]=="":put(r,F(0),"aligned_start_candidate")
        chords=defaultdict(list)
        for r in heads:
            if r.get('stem','')!='':chords[r['stem']].append(r)
        for ns in chords.values():
            times={F(r['onset']) for r in ns if r['onset']!=''}
            if len(times)==1:
                for r in ns:
                    if r['onset']=='':put(r,next(iter(times)),'chord_candidate')
        for events,_,idx in pair:
            rows=[r for x,d,ns in events for r in ns]
            if any('previous_onset' in r for r in rows):
                bars[idx]['status']='partial_voice_candidate' if any(r['onset']=='' for r in rows) else 'voice_alignment_candidate'
