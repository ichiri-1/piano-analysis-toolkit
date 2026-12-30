"""原譜から得たテンポ・休符・声部と、下書き専用の演奏候補。"""
import re
from collections import defaultdict
from fractions import Fraction as F
import fitz

from .storage import load, read_table


def tempos(pdf):
    result = []
    with fitz.open(pdf) as doc:
        for page in doc:
            for line in page.get_text().splitlines():
                m = re.fullmatch(r"\s*(♩|\ueca5|[Bb][Pp][Mm])?\s*[=＝]\s*(\d{2,3})\s*",line)
                if m and 20 <= int(m[2]) <= 400:
                    result.append(dict(page=page.number+1, bpm=int(m[2]), quarter=bool(m[1])))
    return result


def source(out):
    rows = read_table(out/"performance.csv")
    mapping = load(out/"mapping.json")
    bars = {}
    for b in read_table(out/"bars.csv"):
        measure = int(b["measure"])
        bar = bars.setdefault(measure,dict(page=int(b["page"]), meter=b["expected_quarters"],
                                          notes=[], problems=[], staves={}, rests=[]))
        bar["staves"][int(b["staff"])] = b["status"]
        if b["status"]=="unresolved":
            bar["problems"].append("声部・休符の所属")
        if b["expected_quarters"] != bar["meter"]:
            bar["problems"].append("上下段の小節長")
    if (out/"rests.csv").exists():
        for r in read_table(out/"rests.csv"):
            bars[int(r["measure"])]["rests"].append(r)
    for i,r in enumerate(rows):
        if r["measure"] and r["staff"] and "attackRow" not in mapping[i]:
            bars[int(r["measure"])]["notes"].append(i)
    review = load(out/"review.json")
    for group in ("timing","issues","duplicates","curves"):
        for issue in review.get(group,[]):
            if not issue.get("measure") or "after" in issue or issue.get("classification")=="shared_head":
                continue
            msg = dict(timing="発音順・声部", issues="未配置", duplicates="重複", curves="曲線")[group]
            bars[int(issue["measure"])]["problems"].append(msg)
    for bar in bars.values():
        for staff, status in bar["staves"].items():
            # 単声部は和音の長さを一度だけ数え、明示的な休符を足す。
            if status != "single_voice_meter_candidate" or not (out/"rests.csv").exists():
                continue
            events = set()
            for i in bar["notes"]:
                r = rows[i]
                if (int(r["staff"])-1)%2+1!=staff or not r["onset"] or not r["corrected_duration"]:
                    continue
                t,d = F(r["onset"]),F(r["corrected_duration"])
                if t<0 or t+d>F(bar["meter"]):
                    bar["problems"].append("小節外の音")
                events.add((t,d))
            rests = sum(F(r["length"]) for r in bar["rests"] if int(r["staff"])==staff)
            if rests + sum(d for _,d in events) != F(bar["meter"]):
                bar["problems"].append("音符・休符の合計")
        bar["problems"] = sorted(set(bar["problems"]))
    return rows, bars, mapping


def ornaments(rows, draft):
    """主音の直前に1 tickずつ置ける場合のみ提案する。原譜の音価は変更しない。"""
    notes = defaultdict(list)
    by_pitch = defaultdict(list)
    targets = defaultdict(list)
    groups = defaultdict(list)
    for n in draft["notes"]:
        notes[n[6]["pdfRow"]].append(n)
        by_pitch[n[2]].append((n[0],n[0]+n[1]))
    for i,r in enumerate(rows):
        key = r["page"], r["measure"], r["staff"]
        if r.get("grace_order"):
            groups[key+(r["grace_target_x"],r["grace_target_y"])].append(i)
        elif i in notes:
            targets[key+(r["x"],r["y"])].append(i)
    result = []
    for key, group in groups.items():
        if len(targets[key])!=1:
            continue
        target = targets[key][0]
        if len(notes[target])!=1:
            continue
        base = notes[target][0]
        if base[0]%48 < len(group) + (draft.get("pickup",0) if base[0]<48 else 0):
            continue
        group.sort(key=lambda i:int(rows[i]["grace_order"]))
        additions = []
        for order,i in enumerate(group,1):
            p = int(rows[i]["sounding_pitch_candidate"] or 0)
            t = base[0]-len(group)+order-1
            if (not 21<=p<=108 or int(rows[i]["grace_order"])!=order
                    or any(a<=t<b for a,b in by_pitch[p])):
                break
            additions.append([t,1,p,base[3],56,False,dict(pdfRow=i,graceTarget=target)])
        else:
            result.extend(additions)
            for n in additions:
                by_pitch[n[2]].append((n[0],n[0]+1))
    return result


def overview(out):
    rows,bars,_ = source(out)
    draft = load(out/"draft.json")
    grace = ornaments(rows,draft)
    speeds=load(out/"tempo.json") if (out/"tempo.json").exists() else []
    if (out/"expression.json").exists():
        outside={(e["page"],e.get("value")) for e in load(out/"expression.json")["excluded"]
                 if e["kind"]=="tempo" and e["reason"]=="本編の譜表外"}
        speeds=[s for s in speeds if (s["page"],s["bpm"]) not in outside]
    return dict(tempos=speeds, barCount=draft["bars"],
                grace=grace, checks=[dict(measure=m,page=b["page"], problems=b["problems"])
                                    for m,b in bars.items() if b["problems"]])


def arrange(out, comparison, ties=False, grace=False, hands=False):
    draft = load(out/"draft.json")
    notes = draft["notes"]
    by_row = {n[6]["pdfRow"]:n for n in notes}
    for entry in comparison.get("ledger",[]):
        if entry.get("voiceCandidate") and entry["pdf"]["row"] in by_row:
            by_row[entry["pdf"]["row"]][6]["xmlVoice"] = entry["voiceCandidate"]
    if hands:
        for change in comparison["hands"]:
            note = by_row[change["row"]]
            note[6]["beforeHand"] = note[3]
            note[3] = change["hand"]
    if ties:
        # 末端から連結すると、3音以上の鎖でも各接続を1度ずつ処理できる。
        removed = set()
        for i,j in sorted(comparison["ties"],key=lambda edge:by_row[edge[0]][0], reverse=True):
            a,b = by_row[i],by_row[j]
            if a[2:4]!=b[2:4] or a[0]+a[1]!=b[0] or i in removed or j in removed:
                continue
            a[1] += b[1]
            a[6]["tieRows"] = [j]+b[6].get("tieRows",[])
            removed.add(j)
        notes[:] = [n for n in notes if n[6]["pdfRow"] not in removed]
    if grace:
        notes.extend(ornaments(read_table(out/"performance.csv"),draft))
    notes.sort(key=lambda n:(n[0],n[3],-n[2]))
    return draft
