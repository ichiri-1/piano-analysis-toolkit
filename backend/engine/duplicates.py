import collections
from fractions import Fraction as F

def classify(group, same, durations):
    if not same:
        return "separate_positions"
    if len(durations) > 1:
        return "different_lengths"
    return "shared_head" if linked(group) else "ambiguous"


def linked(group):
    if len(group) == 2:
        parts = {r.get("shared_stem_split"): r for _,r in group}
        a,b = parts.get("primary"),parts.get("candidate")
        if (a and b and a["staff"] == b["staff"] and a.get("stem") and b.get("stem")
                and a["stem"] == b.get("original_stem") != b["stem"]
                and {a.get("stem_direction"), b.get("stem_direction")} == {"up","down"}):
            return True
    return False


def refine(rows, groups):
    """発音データでのみ重ね描きと、音価の異なる明示的な共有符頭を整理する。"""
    for g in groups:
        indices=list(map(int,g["rows"].split(";")))
        if len(indices)!=2 or g["kind"]!="shared_coordinate":
            continue
        i,j=indices
        a,b=rows[i],rows[j]
        if a==b and a.get("stem") and a.get("code") and not a.get("shared_stem_split"):
            g.update(classification="shared_head",evidence="same_glyph_stem",attack=i)
        elif (g["classification"]=="different_lengths" and
              linked([(i,a),(j,b)])):
            long=max(indices,key=lambda k:F(rows[k]["corrected_duration"]))
            start=F(a["onset"])
            end=start+F(rows[long]["corrected_duration"])
            if any(k not in indices and r["measure"]==a["measure"] and r["onset"] and
                   r["sounding_pitch_candidate"]==a["sounding_pitch_candidate"] and
                   start<F(r["onset"])<end for k,r in enumerate(rows)):
                continue
            g.update(classification="shared_head",evidence="split_lengths",attack=long)


def audit(rows, song):
 out=[]; summary=[]
 groups=collections.defaultdict(list)
 for i,r in enumerate(rows):
  if not all(r[k] for k in ('measure','onset','corrected_duration','sounding_pitch_candidate')) or 'grace' in r['timeline_status'] or r.get('tremolo_role')=='end':continue
  groups[(int(r['measure']),F(r['onset']),int(r['sounding_pitch_candidate']))].append((i,r))
 c=collections.Counter()
 for (m,t,pitch),g in groups.items():
  if len(g)<2:continue
  same=len({(r['page'],r['x'],r['y']) for i,r in g})==1
  durations={F(r['corrected_duration']) for i,r in g}; kind='shared_coordinate' if same else 'distinct_coordinate'
  c[kind]+=1;c['extra_attacks']+=len(g)-1;c['different_duration']+=len(durations)>1
  out.append(dict(song=song,measure=m,onset=str(t),pitch=pitch,rows=';'.join(str(i) for i,r in g),coordinates=';'.join(f"{r['page']}:{r['x']}:{r['y']}" for i,r in g),durations=';'.join(str(d) for d in sorted(durations)),kind=kind,classification=classify(g,same,durations),staffs=';'.join(r['staff'] for i,r in g)))
 summary.append(dict(song=song,**{k:c[k] for k in ['shared_coordinate','distinct_coordinate','extra_attacks','different_duration']}))
 return out,summary[0]
