"""Audit v110's notes without losing the pre-review timeline or dot geometry."""
from collections import defaultdict
from fractions import Fraction as F


def staff_key(row):
    return int(row["measure"]), (int(row["staff"]) - 1) % 2


def time(row):
    return F(row["onset"])


def duration(row):
    return F(row["corrected_duration"])


def by_stem(rows, indices):
    stems = defaultdict(list)
    for i in indices:
        r = rows[i]
        if r.get("stem") and r.get("stem_direction") in ("up", "down"):
            stems[r["stem_direction"], r["stem"]].append(i)
    return stems


def voice_proposal(rows, indices, points, spacing, meter):
    """Require a unique dot owner and a complete, non-overlapping other voice."""
    stems = by_stem(rows, indices)
    if len(stems) != 2 or len({direction for direction, _ in stems}) != 2:
        return
    if max(x for x,y in points) - min(x for x,y in points) > .25*spacing:
        return
    near = lambda i,y: abs(float(rows[i]["y"])-y) < .7*spacing
    owners = [key for key, group in stems.items()
              if all(any(near(i,y) for i in group) for x,y in points)]
    if len(owners) != 1:
        return
    other = next(key for key in stems if key != owners[0])
    if any(near(i,y) for i in stems[other] for x,y in points):
        return
    if not all(any(near(i,y) for x,y in points) for i in stems[owners[0]]):
        return
    key = staff_key(rows[indices[0]])
    seq = by_stem(rows, [i for i,r in enumerate(rows)
                         if r.get("measure") and r.get("staff") and staff_key(r)==key
                         and r.get("stem_direction")==other[0]])
    groups = sorted(seq.values(), key=lambda g: min(float(rows[i]["x"]) for i in g))
    if len(groups)<2 or groups[0] != stems[other]:
        return
    if any(not rows[i].get("onset") or not rows[i].get("corrected_duration")
           or rows[i].get("shared_stem_split") or rows[i].get("notation_kind")
           for g in groups for i in g):
        return
    if any(not rows[i].get("duration_candidate") or time(rows[i]) != 0
           or duration(rows[i]) != F(rows[i]["duration_candidate"])*F(3,2) for i in indices):
        return
    t = F(0)
    changes = []
    for pos, group in enumerate(groups):
        lengths = {duration(rows[i]) if pos else F(rows[i]["duration_candidate"]) for i in group}
        if len(lengths)!=1:
            return
        length = lengths.pop()
        for i in group:
            r = rows[i]
            # Only repair an overlapping second attack. Later anchors must already agree.
            if time(r) != t and not (pos == 1 and time(r) == 0 and
                                    float(r["x"]) - float(rows[indices[0]]["x"]) > spacing):
                return
            if time(r) != t or duration(r) != length:
                changes.append((i, str(t), str(length)))
        t += length
    if t == meter:
        return stems[owners[0]], changes


def inspect(rows, bars, dots, spacings):
    measures = {(int(b["measure"]), int(b["staff"])-1):b for b in bars}
    groups = defaultdict(list)
    for i,r in enumerate(rows):
        if r.get("measure") and r.get("staff"):
            groups[staff_key(r)].append(i)
    columns = defaultdict(list)
    for d in dots:
        if d["target_kind"] == "note":
            columns[int(d["measure"]), int(d["hand"]), d["target_heads"]].append(d)
    review = []
    for (measure, hand, heads), marks in columns.items():
        key = measure,hand
        coords = set(heads.split(";"))
        indices = [i for i in groups[key] if rows[i]["x"]+":"+rows[i]["y"] in coords]
        if len({k[0] for k in by_stem(rows, indices)}) < 2:
            continue
        points = [(float(m["x"]),float(m["y"])) for m in marks]
        bar = measures[key]
        sp = spacings.get((int(bar["page"]),int(rows[indices[0]]["staff"])))
        proposal = None
        if sp and bar.get("expected_quarters") and all(m["status"]=="candidate" for m in marks):
            proposal = voice_proposal(rows, indices, points, sp, F(bar["expected_quarters"]))
        entry = dict(measure=measure, page=int(bar["page"]), hand=hand, rows=indices)
        if proposal is None:
            review.append(dict(entry,kind="dot_review"))
            continue
        owner, changes = proposal
        for d in marks:
            d["voice_rows"] = ";".join(map(str,owner))
        for i, onset, length in changes:
            r = rows[i]
            review.append(dict(entry, kind="voice_correction", row=i, owner=owner,
                               before=[r["onset"], r["corrected_duration"]], after=[onset,length]))
            r.update(onset=onset, corrected_duration=length, timeline_status="dot_voice_meter")
    for key, indices in groups.items():
        bar = measures[key]
        entry = dict(measure=key[0], page=int(bar["page"]), hand=key[1])
        if bar["status"]=="unresolved":
            review.append(dict(entry, kind="bar_unresolved", rows=indices))
        stems = by_stem(rows, [i for i in indices if rows[i].get("onset")
                           and rows[i].get("corrected_duration") and
                           "grace" not in rows[i]["timeline_status"] and rows[i].get("tremolo_role")!="end"])
        for direction in ("up","down"):
            seq = [g for (v,_),g in stems.items() if v==direction]
            seq.sort(key=lambda g:min(float(rows[i]["x"]) for i in g))
            for group in seq:
                if len({time(rows[i]) for i in group}) > 1:
                    review.append(dict(entry,kind="stem_conflict",rows=group))
            for g,h in zip(seq,seq[1:]):
                a,b = rows[g[0]],rows[h[0]]
                if (a.get("beam_voice_staff") or str(key[1]+1)) != (b.get("beam_voice_staff") or str(key[1]+1)):
                    continue
                if float(b["x"])-float(a["x"]) <= 1.2:
                    continue
                if time(b)<time(a)+duration(a):
                    kind = "onset_order" if time(b)<=time(a) else "voice_overlap"
                    review.append(dict(entry, kind=kind, rows=g+h,
                                       end=str(time(a)+duration(a)), next_start=str(time(b))))
    return review
