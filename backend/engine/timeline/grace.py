from collections import Counter, defaultdict

def classify(page, notes, spacing):
    sizes={(round(x,3),round(y,3),hex(c)):s['size'] for s in page.get_texttrace() for c,g,(x,y),b in s['chars']}
    for r in notes:
        r['glyph_size']=sizes.get((r['x'],r['y'],r.get('code')), '')
    normal=Counter(v for (x,y,c),v in sizes.items() if c in ('0xe0a2','0xe0a3','0xe0a4','0xe12b','0xe12c','0xe12d')).most_common(1)
    if not normal:return
    normal=normal[0][0]
    # Only compact beamed groups immediately preceding a normal-sized principal note.
    groups=defaultdict(list)
    for r in notes:
        if r['glyph_size'] and .60<=r['glyph_size']/normal<=.80:
            r['notation_kind']='small_unclassified'
            for beam in str(r.get('beams','')).split(';'):
                if beam:groups[(r['staff'],beam)].append(r)
    for group in groups.values():
        stems={r.get('stem') for r in group if r.get('stem')!=''}
        if len(stems)<2:continue
        group.sort(key=lambda r:r['x']); x=group[-1]['x']
        if any(b['x']-a['x']>2.5*spacing for a,b in zip(group,group[1:])):continue
        targets=[r for r in notes if r['staff']==group[0]['staff'] and r['glyph_size'] and r['glyph_size']/normal>.9 and 0<r['x']-x<2*spacing]
        if not targets:continue
        target=min(targets,key=lambda r:r['x'])
        for r in group:r.update(notation_kind='grace_candidate',grace_target_x=target['x'],grace_target_y=target['y'],metric_duration='0',grace_order=sorted(set(k['x'] for k in group)).index(r['x'])+1)

    # Small flag attached to the right edge of an up-stem note/chord.
    flags=[(x,y,v) for (x,y,c),v in sizes.items() if c in ('0xe190','0xe191','0xe240','0xe242')]
    for r in notes:
        if r.get('notation_kind')!='small_unclassified':continue
        if not any(abs(v-r['glyph_size'])<.02*normal and .5*spacing<x-r['x']<1.1*spacing and 1.8*spacing<r['y']-y<4.2*spacing for x,y,v in flags):continue
        targets=[q for q in notes if q['staff']==r['staff'] and q.get('glyph_size') and q['glyph_size']/normal>.9 and 0<q['x']-r['x']<3.5*spacing]
        if not targets:continue
        t=min(targets,key=lambda q:q['x'])
        r.update(notation_kind='grace_candidate',metric_duration='0',grace_target_x=t['x'],grace_target_y=t['y'],grace_order=1,classification_source='small_flag_geometry')

def apply_review(notes, labels):
    for r in notes:
        key='|'.join(str(r[k]) for k in ('page','x','y'))
        kind=labels.get(key)
        if kind=='small_metric':
            r['notation_kind']='small_metric_reviewed'
        elif kind=='grace':
            r.update(notation_kind='grace_candidate',metric_duration='0',classification_source='visual_review')
    for r in notes:
        if r.get('classification_source')!='visual_review':continue
        targets=[q for q in notes if q['staff']==r['staff'] and q['x']>r['x'] and q.get('notation_kind')!='grace_candidate']
        if targets:
            t=min(targets,key=lambda q:q['x']);r.update(grace_target_x=t['x'],grace_target_y=t['y'])
            r['grace_order']=sorted({q['x'] for q in notes if q['staff']==r['staff'] and q.get('notation_kind')=='grace_candidate' and q['x']<t['x'] and not any(k['x']>q['x'] and k['x']<t['x'] and k['staff']==r['staff'] and k.get('notation_kind')!='grace_candidate' for k in notes)}).index(r['x'])+1
