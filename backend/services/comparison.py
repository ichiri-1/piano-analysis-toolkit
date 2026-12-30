"""PDF・MusicXMLを譜面順の小節で対応付け、音符ごとの差と根拠を保存する。"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256

from .interpretation import source
from .storage import read_table, load
from .xmlscore import parse


def similarity(left, right):
    if not left and not right:
        return .5
    return 2*sum(min(n,right.get(k,0)) for k,n in left.items())/(left.total()+right.total())


def align(pdf, xml):
    # 小節の挿入・脱落を許し、中央線から最大24小節ずつ探索する。
    n,m = len(pdf),len(xml)
    if not n or not m or min(n,m)/max(n,m)<.7:
        raise ValueError("小節数が大きく異なります。同じ編曲・楽章のファイルを選んでください。")
    prev = {j:-.64*j for j in range(min(24,m)+1)}
    back = {(0,j):"x" for j in prev}
    for i in range(1,n+1):
        current = {}
        center = round(m*i/n)
        for j in range(max(0,center-24),min(m,center+24)+1):
            choices = [(prev.get(j,-1e8)-.64,"p"),(current.get(j-1,-1e8)-.64,"x")]
            if j:
                score = similarity(pdf[i-1],xml[j-1])
                choices.append((prev.get(j-1,-1e8)+2*score-.85,"both"))
            current[j],back[i,j] = max(choices)
        prev = current
    pairs = []
    while n or m:
        move = back[n,m]
        pairs.append((n if move!="x" else None, m if move!="p" else None))
        n -= move!="x"
        m -= move!="p"
    return pairs[::-1]


def event(row, i):
    return dict(row=i, pitch=int(row["sounding_pitch_candidate"] or 0), start=row["onset"],
                length=row["corrected_duration"], staff=(int(row["staff"])-1)%2+1,
                grace=bool(row.get("grace_order")), stem=row.get("stem_direction"),
                x=row["x"],y=row["y"])


def match(pdf, xml):
    # 多重集合として1対1で消費。一致を先に確保し、不確かな相手は片側のみに残す。
    candidates = []
    fields = ("pitch","start","length","staff")
    for i,a in enumerate(pdf):
        for j,b in enumerate(xml):
            if a["grace"] != b["grace"]:
                continue
            diff = [k for k in fields if a[k]!=b[k] and not (a["grace"] and k in ("start","length"))]
            if "pitch" in diff and ("start" in diff or "staff" in diff or a["grace"]):
                continue
            cost = sum({"pitch":5,"start":4,"length":2,"staff":1}[k] for k in diff)
            # 同時和音の残りを低い順に対応付け、オクターブずれで音の上下を逆転させない。
            if "pitch" in diff:
                rank = a["pitch"]*128+b["pitch"]
            elif "start" in diff:
                rank = abs(F(a["start"] or "0")-F(b["start"]))
            else:
                rank = 0
            candidates.append((cost,rank,i,j,diff))
    used, taken = set(),set()
    for _,_,i,j,diff in sorted(candidates):
        if i not in used and j not in taken:
            used.add(i)
            taken.add(j)
            yield pdf[i],xml[j],diff
    for i,a in enumerate(pdf):
        if i not in used:
            yield a,None,["pdf"]
    for j,b in enumerate(xml):
        if j not in taken:
            yield None,b,["xml"]


def tie_evidence(out,rows,mapping,exact):
    # 同じ実音が持続中、別声部で再打鍵される場合も除く。
    notes = load(out/"draft.json")["notes"]
    sounds = defaultdict(list)
    by_row = {}
    for note in notes:
        sounds[note[2]].append(note)
        by_row[note[6]["pdfRow"]] = note
    ties, audit = [],[]
    for edge in read_table(out/"curves.csv"):
        if edge["kind"]!="tie":
            continue
        i,j = int(edge["source"]),int(edge["target"])
        reason = "PDFの接続要確認"
        if not edge["flags"] and i in exact and j in exact:
            a,b = exact[i],exact[j]
            reason = "XMLのタイ・声部が不一致"
            if (a["begin"] and b["end"] and a["voice"]==b["voice"] and not a["voice"].endswith(".?")
                    and b["xmlMeasure"]-a["xmlMeasure"]==int(rows[j]["measure"])-int(rows[i]["measure"])
                    and a["staff"]==b["staff"] and not (a["slur"] or b["slur"])):
                reason = "展開順・重なりを確認"
                first,second = by_row.get(i),by_row.get(j)
                if (first and second and all(len(mapping[k]["ticks"])==1 for k in (i,j))
                        and first[2:4]==second[2:4] and first[0]+first[1]==second[0]
                        and not any(n[6]["pdfRow"] not in (i,j) and n[0]<second[0]+second[1]
                                    and n[0]+n[1]>first[0] for n in sounds[first[2]])):
                    ties.append([i,j])
                    reason = "両資料のタイが一致"
        elif not edge["flags"]:
            reason = "音符の対応が未確定"
        audit.append(dict(source=i,target=j,measure=rows[i]["measure"],reason=reason))
    return ties,audit


def propose_hands(rows,bars,mapping,excluded):
    # 上下段の連桁で多数の符幹が同じ側にあり、他方の手と衝突しない場合に限り提案。
    result = {}
    for m,bar in bars.items():
        groups = defaultdict(list)
        for i in bar["notes"]:
            for beam in filter(None,rows[i]["beams"].split(";")):
                groups[beam].append(i)
        for group in groups.values():
            if any(i in excluded or not rows[i]["stem"] or len(mapping[i]["ticks"])!=1
                   or rows[i].get("shared_stem_split") for i in group):
                continue
            sides = Counter({h:len({rows[i]["stem"] for i in group if (int(rows[i]["staff"])-1)%2==h})
                             for h in (0,1)})
            hand,n = sides.most_common(1)[0]
            resolved={rows[i].get("beam_voice_staff") for i in group}
            if len(resolved)==1 and resolved <= {"1","2"} and min(sides.values()):
                hand=int(next(iter(resolved)))-1
            elif n < 3 or sides[1-hand]!=1:
                continue
            for i in group:
                r=rows[i]
                if (int(r["staff"])-1)%2==hand:
                    continue
                if any(j not in group and (int(rows[j]["staff"])-1)%2==hand and
                       rows[j]["onset"]==r["onset"] for j in bar["notes"]):
                    continue
                result[i] = dict(measure=m,row=i,hand=hand,start=r["onset"],pitch=r["sounding_pitch_candidate"])
    return list(result.values())


def voices_in_bar(entries):
    """同一譜表で重なる別符幹を識別し、XMLの声部が矛盾する場合には確定しない。"""
    conflicts = set()
    parts = set()
    for item in entries:
        a = item["pdf"]
        if not a or a["grace"] or not a["start"] or not a["length"]:
            continue
        if not item["diff"]:
            parts.add((a["staff"],item["xml"]["voice"]))
        for other in entries:
            b=other["pdf"]
            if not b or a["staff"]!=b["staff"] or b["grace"] or not b["start"]:
                continue
            if not F(a["start"]) < F(b["start"]) < F(a["start"])+F(a["length"]):
                continue
            if item["diff"] or other["diff"] or item["xml"]["voice"]==other["xml"]["voice"]:
                conflicts.update((a["row"],b["row"]))
    return sorted(parts),sorted(conflicts)


def compare(out, blob, name):
    doc = parse(blob)
    rows,bars,mapping = source(out)
    # 音価の異なる共有符頭は演奏時のみ1打鍵にまとめる。照合時には両声部を残す。
    voices_by_measure=defaultdict(list)
    for i,ref in enumerate(mapping):
        primary=ref.get("attackRow")
        if primary is not None and rows[i]["corrected_duration"]!=rows[primary]["corrected_duration"]:
            voices_by_measure[int(rows[i]["measure"])].append(i)
    pdf = [[event(rows[i],i) for i in sorted(b["notes"]+voices_by_measure[m])] for m,b in bars.items()]
    xml = doc["bars"]
    def signature(events):
        return Counter(n["pitch"] for n in events if not n["grace"])
    left,right = list(map(signature,pdf)),[signature(b["events"]) for b in xml]
    pairs = align(left,right)
    counts = Counter()
    ledger, measures, exact = [],[],{}
    for m,k in pairs:
        p = pdf[m-1] if m else []
        x = xml[k-1] if k else None
        other = x["events"] if x else []
        bar = bars.get(m,{})
        faults = list(bar.get("problems",[]))
        cross = []
        if not m or not k:
            cross.append("小節の対応なし")
        elif F(bar["meter"])!=F(x["meter"]):
            cross.append("小節長が異なる")
        if m and k and similarity(left[m-1],right[k-1])<.55:
            cross.append("小節の対応が不確か")
        seen = Counter((e["pitch"],e["start"]) for e in other)
        diff_counts = Counter()
        begin = len(ledger)
        agreed = 0
        for a,b,diff in match(p,other):
            ledger.append(dict(measure=m,xmlMeasure=k,pdf=a,xml=b,diff=diff))
            if diff:
                diff_counts.update(diff)
            elif not a["grace"]:
                agreed += 1
                if (not cross and not x["problems"] and seen[b["pitch"],b["start"]]==1
                        and not set(faults).intersection({"発音順・声部","重複","声部・休符の所属"})):
                    exact[a["row"]] = dict(b,xmlMeasure=k)
        voices,conflicts = voices_in_bar(ledger[begin:])
        if conflicts:
            cross.append("重なる声部を確認")
            for i in conflicts:
                exact.pop(i,None)
        counts.update(diff_counts)
        counts["exact"] += agreed
        counts["pdfNotes"] += sum(not a["grace"] for a in p)
        counts["xmlNotes"] += sum(not b["grace"] for b in other)
        problems = x["problems"] if x else []
        grade = "要確認" if (cross or faults or problems or diff_counts) else "一致"
        measures.append(dict(measure=m,xmlMeasure=k,page=bar.get("page"),xmlNumber=x["number"] if x else "",
                grade=grade,voices=voices,voiceConflicts=conflicts,exact=agreed,diff=dict(diff_counts),pdfProblems=faults,xmlProblems=problems,
                alignment=cross,fromRow=begin,toRow=len(ledger),rests=bar.get("rests",[]),
                xmlRests=x["rests"] if x else [],xmlVoices=x["voices"] if x else {}))
    if counts["exact"] < .25*max(counts["pdfNotes"],counts["xmlNotes"],1):
        raise ValueError("音符の一致が少ないため比較を保留しました。同じ曲・編曲・楽章のデータか確認してください。")
    ties,audit = tie_evidence(out,rows,mapping,exact)
    uncertain = Counter(int(e["measure"]) for e in audit if e["reason"]!="両資料のタイが一致")
    for m in measures:
        if uncertain[m["measure"]]:
            m["alignment"].append("タイの対応を確認")
            m["grade"]="要確認"
    # スラーや声部の行き違いを含む曲線上の手の割り当ては変更しない。
    endpoints = {int(e[k]) for e in read_table(out/"curves.csv") for k in ("source","target") if e[k]}
    hands = propose_hands(rows,bars,mapping,endpoints)
    for entry in ledger:
        a,b = entry["pdf"],entry["xml"]
        if a and b and not entry["diff"] and a["row"] in exact:
            entry["voiceCandidate"] = b["voice"]
    return dict(name=name[:255],sha256=sha256(blob).hexdigest(),software=doc["software"],
                marks=[b["marks"] for b in xml],
                counts=dict(counts),measures=measures,ledger=ledger,ties=ties,tieAudit=audit,hands=hands,
                xmlBars=len(xml),pdfBars=len(pdf),tempos=xml[0]["tempos"])
