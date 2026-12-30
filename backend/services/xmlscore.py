"""読み取り専用のMusicXML比較データ。反復展開・タイ結合・tick丸めは行わない。"""
from collections import defaultdict
from fractions import Fraction as F
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
from zlib import error as ZlibError

LIMIT = 36_000_000


def parse_document(blob):
    text = blob.decode("utf-8-sig")
    if "\x00" in text or "<!ENTITY" in text.upper():
        raise ValueError("実体定義を含まないUTF-8のXMLを選んでください。")
    root = ET.fromstring(text)
    for item in root.iter():
        item.tag = item.tag.rsplit("}", 1)[-1]
    return root


def document(blob):
    if len(blob) >= LIMIT:
        raise ValueError("比較データが大きすぎます。")
    if not blob.startswith(b"PK"):
        return parse_document(blob)
    with ZipFile(BytesIO(blob)) as z:
        def entry(name, limit):
            if z.getinfo(name).file_size > limit:
                raise ValueError("MXLの展開サイズが大きすぎます。")
            with z.open(name) as stream:
                return parse_document(stream.read(limit))
        container = "META-INF/container.xml"
        if container in z.namelist():
            manifest = entry(container, 256000)
            file = manifest.find(".//rootfile")
            if file is None:
                raise ValueError("MXLの楽譜ファイル指定がありません。")
            path = file.get("full-path")
        else:
            scores = [n for n in z.namelist() if not n.startswith("META-INF/")
                      and n.lower().endswith((".xml", ".musicxml"))]
            if len(scores) != 1:
                raise ValueError("MXL内の楽譜を特定できません。")
            path = scores[0]
        return entry(path, 60_000_000)


def parse(blob):
    try:
        return read(document(blob))
    except (KeyError, IndexError, BadZipFile, ZlibError, ET.ParseError, TypeError, RuntimeError,
            ZeroDivisionError, OverflowError, UnicodeError, OSError) as exc:
        raise ValueError("MusicXMLまたはMXLの内容を確認してください。") from exc


def number(value):
    if not value or len(value) > 14 or any(c not in "0123456789.-+" for c in value):
        raise ValueError("MusicXMLの数値を確認してください。")
    return F(value)


def read(root):
    parts = root.findall("part")
    if root.tag != "score-partwise" or not 1 <= len(parts) <= 2:
        raise ValueError("ピアノ用の1〜2パートのscore-partwise形式を選択してください。")
    size = max(len(part.findall("measure")) for part in parts)
    if not 1 <= size <= 2000:
        raise ValueError("1〜2000小節の比較データを選択してください。")
    bars = [dict(events=[], rests=[], problems=[], number="", voices={}, tempos=[], marks=[]) for _ in range(size)]
    count = 0
    for part_id, part in enumerate(parts):
        div, transpose, meter = F(1), 0, F(4)
        for idx, m in enumerate(part.findall("measure")):
            bar = bars[idx]
            bar["number"] = m.get("number", str(idx+1))[:24]
            cur = last = F(0)
            voices = defaultdict(set)
            problems = bar["problems"]
            for node in m:
                if node.tag == "attributes":
                    if node.find("divisions") is not None:
                        div = number(node.findtext("divisions"))
                        if div <= 0:
                            raise ValueError("divisions が不正です。")
                    if node.find("transpose") is not None:
                        transpose = int(node.findtext("transpose/chromatic","0")) + 12*int(node.findtext("transpose/octave-change","0"))
                    if node.find("time/beats") is not None:
                        meter = 4*number(node.findtext("time/beats"))/number(node.findtext("time/beat-type"))
                if node.tag=="barline":
                    for sign in node.findall("repeat"):
                        bar["marks"].append("repeat:"+sign.get("direction","")[:12])
                if node.tag=="direction":
                    for t in node.findall("direction-type"):
                        for sign in t:
                            if sign.tag=="dynamics":
                                bar["marks"].extend("dynamic:"+item.tag[:12] for item in sign)
                            if sign.tag=="pedal":
                                kind=sign.get("type")
                                if kind in ("start","resume","change"):
                                    bar["marks"].append("pedal:start")
                                if kind in ("stop","discontinue","change"):
                                    bar["marks"].append("pedal:stop")
                            if sign.tag=="wedge" and sign.get("type") in ("crescendo","diminuendo"):
                                bar["marks"].append(sign.get("type"))
                if node.tag in ("direction","sound"):
                    sound = node if node.tag == "sound" else node.find("sound")
                    bpm = sound.get("tempo") if sound is not None else None
                    metro = node.find("direction-type/metronome")
                    if not bpm and metro is not None and metro.findtext("beat-unit")=="quarter" and metro.find("beat-unit-dot") is None:
                        bpm = metro.findtext("per-minute")
                    if bpm and bpm.replace(".","",1).isdigit() and 20 <= number(bpm) <= 400:
                        bar["tempos"].append(round(number(bpm)))
                if node.tag not in ("note","backup","forward"):
                    continue
                count += 1
                if count > 130000 or len(bar["events"]) > 400:
                    raise ValueError("比較する音符が多すぎます。")
                dur = number(node.findtext("duration", "0"))/div
                if dur < 0:
                    raise ValueError("負の音価があります。")
                if node.tag != "note":
                    cur += dur if node.tag=="forward" else -dur
                    if cur < 0:
                        problems.append("声部開始位置が負")
                    continue
                grace = node.find("grace") is not None
                chord = node.find("chord") is not None
                if not chord:
                    last = cur
                start = last
                if not grace and not chord:
                    cur += dur
                staff = int(node.findtext("staff","1")) if len(parts)==1 else part_id+1
                voice = str(part_id+1)+"."+node.findtext("voice","?")[:20]
                if not grace:
                    if dur == 0 or start < 0 or start+dur > meter:
                        problems.append("小節長・音価")
                    voices[voice].add((start,start+dur))
                item = dict(staff=staff, voice=voice, start=str(start), length=str(dur), index=count)
                for path,label in (("fermata","fermata"),("arpeggiate","arp"),("ornaments/trill-mark","trill"),
                                   ("ornaments/tremolo","tremolo"),("articulations/accent","accent"),
                                   ("articulations/staccato","staccato"),("articulations/tenuto","tenuto")):
                    if node.find("notations/"+path) is not None:
                        bar["marks"].append(label)
                if node.find("rest") is not None:
                    bar["rests"].append(item)
                    continue
                step = node.findtext("pitch/step","")
                if step not in list("CDEFGAB"):
                    problems.append("音高未確定")
                    continue
                midi = 12*(int(node.findtext("pitch/octave"))+1)+[0,2,4,5,7,9,11]["CDEFGAB".index(step)]
                midi += number(node.findtext("pitch/alter","0"))+transpose
                if midi.denominator != 1 or not 0 <= midi <= 127:
                    problems.append("音域・微分音")
                    continue
                ties = {t.get("type") for t in node.findall("tie")+node.findall("notations/tied")}
                bar["events"].append(dict(item,pitch=int(midi),grace=grace,
                        dots=len(node.findall("dot")),tuplet=node.findtext("time-modification/actual-notes","")[:6],
                        accidental=node.findtext("accidental","")[:24],alter=node.findtext("pitch/alter","0")[:10],
                        begin=bool(ties & {"start","continue"}), end=bool(ties & {"stop","continue"}),
                        slur=node.find("notations/slur") is not None))
            for v, intervals in voices.items():
                end = F(0)
                for a,b in sorted(intervals):
                    if a < end:
                        problems.append("同一声部の重なり")
                    end = max(end,b)
                bar["voices"][v] = str(end)
            if (not idx and m.get("implicit")=="yes") or m.get("number")=="0":
                bar["implicit"] = True
            if voices and max(max(b for _,b in seq) for seq in voices.values()) != meter and not bar.get("implicit"):
                problems.append("休符を含む長さ")
            bar["meter"] = str(meter)
            bar["problems"] = sorted(set(problems))
    if not any(b["events"] for b in bars):
        raise ValueError("比較できる音符がありません。")
    return dict(bars=bars, software=root.findtext("identification/encoding/software","")[:120])
