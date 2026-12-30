"""Convert quarter-note fractions into MX61's 48-tick measure grid."""
from collections import defaultdict
from fractions import Fraction
from shutil import copyfile

from .storage import load, read_table, save, table


def structure(bars, navigation):
    meters = defaultdict(set)
    verified = defaultdict(list)
    for bar in bars:
        verified[int(bar["measure"])].append(bar.get("status") == "verified_short_measure")
        meters[int(bar["measure"])].add((bar["meter"], str(bar["expected_quarters"])))
    order = navigation.get("playback_order")
    if not meters or navigation.get("status") == "review_required" or not order:
        raise ValueError("小節または反復の演奏順を確定できません。")
    if len(order) > 2000 or set(order) != set(meters):
        raise ValueError("小節数または演奏順がMX61の対応範囲外です。")
    options = {}
    for i, measure in enumerate(order, 1):
        if len(meters[measure]) != 1:
            raise ValueError(f"第{measure}小節の上下段で拍子が一致しません。")
        meter, beats = next(iter(meters[measure]))
        if meter == "4/4" and beats == "4":
            continue
        if meter == "2/4" and beats == "2" and "shortBar" not in options:
            options["shortBar"] = i
        elif (1 < i < len(order) and "shortBar" not in options and beats == "3"
              and (meter == "3/4" or (meter == "4/4" and all(verified[measure])))):
            # Keep the 48-tick grid for bar addresses. Only the first 36 ticks play.
            options.update(shortBar=i, shortBarTicks=36)
        elif i == 1 and meter == "4/4" and beats and 0 < Fraction(beats) < 4 and (Fraction(beats)*12).denominator == 1:
            options["pickup"] = 48 - int(Fraction(beats)*12)
        else:
            raise ValueError(f"第{measure}小節の拍子・長さ（{meter}、{beats}拍）に対応していません。")
    return order, options


def event(row):
    if row.get("tremolo_role") == "end":
        raise ValueError("トレモロ終端")
    if "grace" in row["timeline_status"]:
        raise ValueError("装飾音")
    if not row["measure"] or not row["onset"] or not row["corrected_duration"]:
        raise ValueError("小節・発音位置・音価が未確定")
    if not row["sounding_pitch_candidate"]:
        raise ValueError("音高が未確定")
    start = Fraction(row["onset"]) * 12
    length = Fraction(row["corrected_duration"]) * 12
    pitch = int(row["sounding_pitch_candidate"])
    if start.denominator != 1 or length.denominator != 1:
        if row.get("tuplet_ratio") not in ("4/5","4/7"):
            raise ValueError("12 tick/拍で正確に表現できない音")
        length = round(start+length)-round(start)
        start = round(start)
    if not 21 <= pitch <= 108:
        raise ValueError("音域外")
    if not row["staff"] or int(row["staff"]) < 1:
        raise ValueError("譜表が未確定")
    return int(start), int(length), pitch, (int(row["staff"]) - 1) % 2


def convert(rows, bars, navigation, duplicates=()):
    issues, mapping, notes = [], [], []
    blocked = ""
    try:
        order, options = structure(bars, navigation)
    except ValueError as exc:
        blocked, order, options = str(exc), [], {}
    positions = defaultdict(list)
    for i, measure in enumerate(order, 1):
        positions[measure].append(i)
    for ix, row in enumerate(rows):
        ref = {k: row.get(k, "") for k in ("page", "measure", "staff", "x", "y")}
        ref["row"] = ix
        ref["ticks"] = []
        mapping.append(ref)
        try:
            start, length, pitch, hand = event(row)
            if blocked:
                continue
            targets = positions[int(row["measure"])]
            if not targets:
                raise ValueError("演奏順が不明")
            for i in targets:
                shift = options.get("pickup", 0) if i == 1 else 0
                limit = options.get("shortBarTicks", 24) if options.get("shortBar") == i else 48
                if start < 0 or length <= 0 or start + shift + length > limit:
                    raise ValueError("小節外の音符")
            for i in targets:
                tick = (i - 1)*48 + start + (options.get("pickup", 0) if i == 1 else 0)
                ref["ticks"].append(tick)
                notes.append([tick, length, pitch, hand, 66 if hand else 78, False, {"pdfRow": ix}])
        except (ValueError, ZeroDivisionError) as exc:
            issues.append({**ref, "reason": str(exc)})
    if not blocked and not 1 <= len(notes) <= 60000:
        blocked = "配置できる音がありません。" if not notes else "音符数が6万件を超えます。"
    # Keep both voices in mapping and use one key attack for verified shared heads.
    shared = {}
    for pair in duplicates:
        if pair.get("classification") != "shared_head":
            continue
        first, second = map(int, pair["rows"].split(";"))
        if (pair.get("attack")==second or
                ("attack" not in pair and rows[first]["shared_stem_split"] != "primary")):
            first, second = second, first
        if mapping[first]["ticks"] and mapping[first]["ticks"] == mapping[second]["ticks"]:
            shared[second] = first
            mapping[second]["attackRow"] = first
            mapping[first]["sharedRow"] = second
    if shared:
        notes = [n for n in notes if n[6]["pdfRow"] not in shared]
        for note in notes:
            ref = mapping[note[6]["pdfRow"]]
            if "sharedRow" in ref:
                note[6]["sharedRow"] = ref["sharedRow"]
    notes.sort(key=lambda n: (n[0], n[3], -n[2]))
    return {"bars": len(order), "notes": notes, **options}, mapping, issues, blocked


def write_conversion(out, converted, duplicates, **reviews):
    draft, mapping, issues, blocked = converted
    save(out / "mapping.json", mapping)
    table(out / "unresolved.csv", issues, ["page", "measure", "staff", "x", "y", "row", "reason"])
    if not blocked:
        save(out / "draft.json", draft)
    save(out / "review.json", {"issues": issues, "duplicates": duplicates, **reviews})
    info = dict(placed=len(draft["notes"]), unplaced=len(issues), blocked=blocked)
    if "shortBar" in draft:
        info.update(shortBar=draft["shortBar"], shortBarTicks=draft.get("shortBarTicks", 24))
    return info


def retry_short_measure(out, meta):
    """Upgrade only previously blocked conversions, retaining the old reports."""
    if meta["status"] != "complete" or not meta.get("summary", {}).get("blocked"):
        return
    if not (out / "sounding.csv").is_file():
        return
    bars = read_table(out / "bars.csv")
    if not any(row["expected_quarters"] == "3" for row in bars):
        return
    converted = convert(read_table(out / "sounding.csv"), bars, load(out / "navigation.json"))
    draft, _, _, blocked = converted
    if blocked or draft.get("shortBarTicks") != 36:
        return
    review = load(out / "review.json")
    backup = out / "before-short-bar"
    backup.mkdir(exist_ok=True)
    for name in ("metadata.json", "summary.json", "review.json", "mapping.json", "unresolved.csv"):
        if not (backup / name).exists():
            copyfile(out / name, backup / name)
    summary = {**meta["summary"], **write_conversion(out, converted, review["duplicates"])}
    save(out / "summary.json", summary)
    save(out / "metadata.json", {**meta, "summary": summary})
