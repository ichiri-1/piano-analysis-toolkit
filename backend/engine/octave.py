"""Resolve dashed octave lines against staff geometry and their terminal hook."""
import re
from pathlib import Path

import fitz
from boundaries import staff_bands


def locate(mark, bands, segments):
    x, y = mark
    if not bands:
        raise ValueError("五線がありません")
    unit = min(bands, key=lambda b: abs(y-b[0]-2*b[1]))[1]
    candidates = []
    for line in segments:
        if not (line.height < .1*unit and line.width > .25*unit
                and 0 < line.x0-x < 5*unit and abs(line.y0-y) < 1.5*unit):
            continue
        hooks = [r for r in segments if r.width < .12*unit and r.height > .45*unit
                 and abs(r.x0-line.x1) < .25*unit
                 and min(abs(r.y0-line.y0),abs(r.y1-line.y0)) < .25*unit]
        # 1和音だけの8va/8vbは五線間隔より短い。終端の折り返しを必須にする。
        if line.width > unit or hooks:
            candidates.append((line,hooks))
    if len(candidates) != 1:
        raise ValueError("点線を一意に特定できません")
    line,hooks = candidates[0]
    # A downward hook points at the staff below (8va). An upward hook means 8vb.
    if len(hooks)>1:
        raise ValueError("点線の終端が不明です")
    direction = 0
    if hooks:
        direction = 1 if hooks[0].y1-line.y0 > .25*unit else -1
    choices = []
    for staff,(top,sp,left,right) in enumerate(bands,1):
        if not left <= x <= right:
            continue
        if line.y0 < top:
            gap,side = top-line.y0,1
        elif line.y0 > top+4*sp:
            gap,side = line.y0-top-4*sp,-1
        else:
            continue
        if gap <= 10*sp and (not direction or side == direction):
            choices.append((gap/sp,staff,side*12,sp))
    choices.sort()
    if not choices or (len(choices)>1 and choices[1][0]-choices[0][0]<.5):
        raise ValueError("点線に対応する譜表が不明です")
    _,staff,shift,sp = choices[0]
    return line,staff,shift,sp,"hook" if hooks else "nearest_staff"


def run(pdf, rows):
    spans, changes = [],[]
    for r in rows:
        r.update(octave_shift=0,sounding_pitch_candidate=r['pitch_candidate'])
    with fitz.open(pdf) as doc:
        for p in doc:
            marks = [(x,y) for s in p.get_texttrace() for c,g,(x,y),b in s['chars'] if c==0xe510]
            if not marks:
                continue
            drawings = p.get_drawings()
            bands = staff_bands(drawings)
            segments = [d["rect"] for d in drawings if d["type"]=="s"
                        and re.search(r"\[\s*\d",d.get("dashes") or "")]
            for x,y in marks:
                try:
                    line,staff,shift,sp,evidence = locate((x,y),bands,segments)
                except ValueError as exc:
                    raise ValueError(f"p.{p.number+1}（x={x:.1f}） {exc}") from exc
                selected = [r for r in rows if int(r['page'])==p.number+1 and r['staff']==str(staff)
                            and x-.15*sp<=float(r['x'])<=line.x1+.15*sp]
                if not selected or any(r["octave_shift"] for r in selected):
                    raise ValueError(f"p.{p.number+1} 譜表{staff} 対象音符がないか点線が重複しています")
                for r in selected:
                    r["octave_shift"]=shift
                    if r["pitch_candidate"]:
                        r["sounding_pitch_candidate"]=int(r["pitch_candidate"])+shift
                    changes.append(dict(song=Path(pdf).stem,page=r['page'],staff=staff,measure=r['measure'],
                                        x=r['x'],y=r['y'],before=r["pitch_candidate"],after=r["sounding_pitch_candidate"]))
                measures=sorted(set(r['measure'] for r in selected),key=lambda m:int(m or 0))
                spans.append(dict(song=Path(pdf).stem,page=p.number+1,staff=staff,start=x,end=line.x1,
                                  line_y=line.y0,heads=len(selected),measures=' '.join(measures),
                                  shift=shift,evidence=evidence))
    spans.sort(key=lambda s: (s["page"], s["staff"], s["start"]))
    return rows,spans,changes
