"""PDF curve audit. Keep notation candidates separate from performance events."""
from collections import defaultdict, Counter
from fractions import Fraction as F

import fitz
from boundaries import staff_bands


def read_geometry(pdf):
    spacing, curves = {}, []
    with fitz.open(pdf) as doc:
        for page in doc:
            pn = page.number + 1
            drawings = page.get_drawings()
            legacy = any("Emmentaler" in f[3] for f in page.get_fonts())
            bands = staff_bands(drawings, legacy)
            for i, (_, unit, _, _) in enumerate(bands, 1):
                spacing[pn, i] = unit
            for d in drawings:
                items = d["items"]
                if (d["type"] not in ("f","fs") or len(items)!=2
                        or any(c[0]!="c" for c in items) or d["rect"].width<3):
                    continue
                _, a, u, v, b = items[0]
                if abs(items[1][1]-b)>.3 or abs(items[1][-1]-a)>.3:
                    continue
                if b.x<a.x:
                    a,b,u,v = b,a,v,u
                if not (a.x<u.x<v.x<b.x) or d["rect"].height > .7*d["rect"].width:
                    continue
                arch = (u.y+v.y-a.y-b.y)/2
                if abs(arch)<.4:
                    continue
                curves.append(dict(page=pn, x0=a.x, y0=a.y, x1=b.x, y1=b.y,
                                   arch=arch, skew=abs(u.y-v.y)))
    return spacing, curves


def endpoint(rows, indices, x, y, source, spacing, sign):
    result = []
    for ix in indices:
        r = rows[ix]
        unit = spacing.get((int(r["page"]), int(r["staff"])))
        if not unit:
            continue
        dx = (x-float(r["x"]))/unit
        dy = (y-float(r["y"]))/unit
        if not ((-.4 <= dx <= 2.3) if source else (-1.2 <= dx <= 1.1)):
            continue
        if abs(dy) > 2.2:
            continue
        cost = abs(dx-(1.46 if source else -.16)) + 2*abs(dy-sign*.4)
        result.append((cost, ix, unit, dy))
    return sorted(result)


def endpoint_flags(a,b,starts):
    flags = []
    if a.get("natural_midi")!=b.get("natural_midi"):
        flags.append("natural_mismatch")
    if a.get("octave_shift")!=b.get("octave_shift"):
        flags.append("octave_boundary")
    if not a.get("sounding_pitch_candidate") or not b.get("sounding_pitch_candidate"):
        flags.append("pitch_unknown")
    elif a["sounding_pitch_candidate"]!=b["sounding_pitch_candidate"]:
        flags.append("pitch_mismatch")
    m,n = int(a["measure"]),int(b["measure"])
    if not (a.get("onset") and a.get("corrected_duration") and b.get("onset")):
        flags.append("time_unknown")
    elif starts[m]+F(a["onset"])+F(a["corrected_duration"]) != starts[n]+F(b["onset"]):
        flags.append("time_gap")
    return flags


def audit(rows, bars, spacing, curves, duplicates):
    """Use same-system anchors and paired system-break fragments (v101/v114 criteria)."""
    pages, systems, lengths = defaultdict(list), defaultdict(list), {}
    for bar in bars:
        systems[int(bar["page"]),int(bar["system"])].append(bar)
        lengths[int(bar["measure"])] = F(bar["expected_quarters"])
    starts, t = {},F(0)
    for m in sorted(lengths):
        starts[m]=t
        t+=lengths[m]
    for i,r in enumerate(rows):
        if (r.get("staff") and r.get("measure") and "grace" not in r["timeline_status"]
                and r.get("tremolo_role")!="end"):
            pages[int(r["page"])].append(i)
    contested = {i for d in duplicates for i in map(int,d["rows"].split(";"))}
    edges, fragments = [],defaultdict(list)

    def record(c, i, j, kind, flags, end=None):
        item = dict(c, source=i, target=j, kind=kind, flags=flags,
                    measure=int(rows[i]["measure"]) if i is not None else None,
                    target_measure=int(rows[j]["measure"]) if j is not None else None)
        if end:
            item.update(target_page=end["page"], target_fragment=[end[k] for k in ("x0","y0","x1","y1")])
        edges.append(item)

    for c in curves:
        page = c["page"]
        sign = 1 if c["arch"]>0 else -1
        left = endpoint(rows, pages[page], c["x0"],c["y0"],True,spacing,sign)
        right = endpoint(rows, pages[page], c["x1"],c["y1"],False,spacing,sign)
        possible = []
        for cost,i,unit,dy in left:
            for other,j,_,dy2 in right:
                a,b=rows[i],rows[j]
                if a["staff"]!=b["staff"] or float(a["x"])>=float(b["x"]):
                    continue
                flat = abs(c["y1"]-c["y0"])<.1*unit and c["skew"]<.15*unit
                level = abs(float(a["y"])-float(b["y"]))<.15*unit
                tie = flat and level and max(abs(dy),abs(dy2))<=.87
                possible.append((not tie,cost+other,i,j))
        if possible:
            possible.sort()
            slur,score,i,j=possible[0]
            flags = []
            if len(possible)>1 and possible[1][0]==slur and possible[1][1]-score < .2:
                flags.append("ambiguous_endpoints")
            if not slur:
                flags.extend(endpoint_flags(rows[i],rows[j],starts))
            record(c,i,j,"slur" if slur else "tie",flags)
            continue
        # A split tie must meet the edge of the system and the edge of the bar in time.
        matches = []
        for side, options in (("out",left),("in",right)):
            for _,i,unit,dy in options:
                r=rows[i]
                sys=page,(int(r["staff"])+1)//2
                ms=systems[sys]
                m=int(r["measure"])
                if (not ms or abs(dy)>.85 or not r.get("natural_midi")
                        or not r["onset"] or not r["corrected_duration"]):
                    continue
                if side=="out":
                    ok = (m==max(int(b["measure"]) for b in ms)
                          and abs(c["x1"]-max(float(b["right"]) for b in ms))<=2*unit
                          and F(r["onset"])+F(r["corrected_duration"])==lengths[m])
                else:
                    ok = (m==min(int(b["measure"]) for b in ms) and F(r["onset"])==0
                          and 0<=float(r["x"])-c["x0"]<=5*unit)
                if ok:
                    matches.append((sys,side,i))
        if len(matches)==1:
            sys,side,i=matches[0]
            fragments[sys,side].append((i,c))
        else:
            record(c,None,None,"unresolved",["unpaired_endpoints"])

    paired = set()
    ordered = sorted(systems)
    for prev,nxt in zip(ordered,ordered[1:]):
        links = [(i,j,c,d) for i,c in fragments[prev,"out"] for j,d in fragments[nxt,"in"]
                 if int(rows[i]["staff"])%2==int(rows[j]["staff"])%2
                 and rows[i]["natural_midi"]==rows[j]["natural_midi"] and c["arch"]*d["arch"]>0]
        for i,j,c,d in links:
            if sum(a==i or b==j for a,b,_,_ in links)==1:
                record(c,i,j,"tie",endpoint_flags(rows[i],rows[j],starts),d)
                paired.update((id(c),id(d)))
    for (_,side),items in fragments.items():
        for i,c in items:
            if id(c) not in paired:
                record(c,i if side=="out" else None,i if side=="in" else None,
                       "unresolved",["system_fragment"])
    outgoing,incoming = (Counter(e[k] for e in edges if e["kind"]=="tie") for k in ("source","target"))
    for e in edges:
        i,j=e["source"],e["target"]
        if e["kind"]=="tie" and (outgoing[i]>1 or incoming[j]>1):
            e["flags"].append("branch")
        if i in contested or j in contested:
            e["flags"].append("duplicate_endpoint")
        e["decision"]="review" if e["flags"] else "candidate_only"
        e["flags"]=";".join(e["flags"])
    return edges
