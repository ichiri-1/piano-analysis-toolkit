"""演奏候補は演奏順の tick で保存。符頭や打鍵列そのものは変更しない。"""
from collections import defaultdict
from fractions import Fraction
import re
import fitz

ART = {0xe4a0:"accent",0xe4a2:"staccato",0xe4a4:"tenuto",0xe4c0:"fermata"}
GLYPH = {c+d:kind for c,kind in ART.items() for d in (0,1)}
GLYPH.update({0xe650:"down",0xe655:"up",0xeaa9:"arp",0xe566:"trill"})
GLYPH.update({0xe220+i:"repeat" for i in range(5)})
DYNAMIC = {0xe520:"p",0xe522:"f",0xe52b:"pp",0xe52c:"mp",0xe52d:"mf",0xe52f:"ff",
           0xe530:"fff",0xe534:"fp",0xe536:"sf",0xe539:"sfz",0xe53b:"sffz"}


def symbols(page, drawings, space):
    glyphs=sorted({(round(y,2),round(x,2),c) for span in page.get_texttrace()
                   for c,_,(x,y),_ in span["chars"] if c in GLYPH or 0xe520<=c<=0xe53b})
    used=set()
    for i,(y,x,c) in enumerate(glyphs):
        if i in used:
            continue
        if c in GLYPH:
            yield GLYPH[c],x,y,(c-0xe220+1 if GLYPH[c]=="repeat" else None)
            continue
        dynamic=DYNAMIC.get(c)
        for seq,label in [((0xe524,0xe522,0xe525),"sfz"),((0xe521,0xe522),"mf"),
                          ((0xe521,0xe520),"mp"),((0xe520,0xe520),"pp"),((0xe522,0xe522),"ff")]:
            part=glyphs[i:i+len(seq)]
            if (tuple(g[2] for g in part)==seq and all(g[0]==y and 0<g[1]-prev[1]<2.4*space
                    for prev,g in zip(part,part[1:]))):
                used.update(range(i+1,i+len(seq)))
                dynamic=label
                break
        if dynamic:
            yield "dynamic",x,y,dynamic
    for b in page.get_text("dict",flags=fitz.TEXTFLAGS_TEXT)["blocks"]:
        for line in b.get("lines",[]):
            s="".join(v["text"] for v in line["spans"]).strip().lower()
            x,y=line["spans"][0]["origin"]
            m=re.fullmatch(r"(?:♩|\ueca5|bpm)\s*[=＝]\s*(\d{2,3})",s)
            if m and 20<=int(m[1])<=400:
                yield "tempo",x,y,int(m[1])
            kind={"rit":"rit","ritardando":"rit","accel":"accel","a tempo":"reset",
                  "cresc":"crescendo","dim":"diminuendo","decresc":"diminuendo"}.get(s.rstrip("."))
            if kind:
                yield kind,x,y,None
    # A wedge must have two opposing slopes, the same extent and a closed tip.
    segments=defaultdict(list)
    for drawing in drawings:
        for item in drawing["items"]:
            if item[0]!="l":
                continue
            a,b=sorted(item[1:3],key=lambda p:p.x)
            if b.x-a.x>4*space and .18*space<abs(a.y-b.y)<1.6*space:
                segments[round(a.x,1),round(b.x,1)].append((a.y,b.y))
    for (x,end),pairs in segments.items():
        for i,(a,b) in enumerate(pairs):
            for c,d in pairs[:i]:
                if (b-a)*(d-c)>=0 or abs((a+c)-(b+d))>.25*space:
                    continue
                l,r=abs(a-c),abs(b-d)
                if min(l,r)<.12*space and .55*space<max(l,r)<2.8*space:
                    yield ("crescendo" if l<r else "diminuendo"),x,(a+c)/2,end


def extract(pdf, rows, bars, edges, draft, mapping, rests, playback):
    positions=defaultdict(list)
    for i,m in enumerate(playback):
        positions[int(m)].append(i*48)
    pauses=defaultdict(list)
    for r in rests:
        pauses[int(r["measure"]),int(r["staff"])].append((float(r["x"]),Fraction(str(r["length"]))))
    holds={}
    order=defaultdict(list)
    for n in draft["notes"]:
        i=n[6]["pdfRow"]
        order[int(rows[i]["measure"])].append(n)
    systems=defaultdict(list)
    for b in bars:
        if int(b["staff"])==1:
            systems[int(b["page"]),int(b["system"])].append(b)
    events,excluded,pedals=[],[],[]
    seen=set()
    def emit(kind,t,end,**kw):
        key=(kind,t,kw.get("hand"),kw.get("value"),kw.get("pitch"))
        if key not in seen and end>t:
            seen.add(key)
            events.append(dict(kind=kind,tick=t,end=end,**kw))
    for e in edges:
        if e["kind"]!="slur" or e["flags"]:
            continue
        i,j=int(e["source"]),int(e["target"])
        for t in mapping[i]["ticks"]:
            end=next((x for x in mapping[j]["ticks"] if t<x<=t+192),None)
            if end and (int(rows[i]["staff"])-int(rows[j]["staff"]))%2==0:
                emit("slur",t,end,page=int(e["page"]),hand=(int(rows[i]["staff"])-1)%2,row=i)
    for m,notes in order.items():
        for n in notes:
            r=rows[n[6]["pdfRow"]]
            if r.get("tremolo_role")=="start":
                ends=[s for s in rows if s.get("tremolo_role")=="end" and s["measure"]==str(m)
                      and s["onset"]==r["onset"] and s["staff"]==r["staff"] and s["sounding_pitch_candidate"]]
                if len(ends)==1:
                    emit("tremolo",n[0],n[0]+n[1],hand=n[3],pitch=n[2],page=int(r["page"]),
                         value=int(ends[0]["sounding_pitch_candidate"]),strokes=int(r["tremolo_strokes"]))
    from boundaries import staff_bands
    with fitz.open(pdf) as doc:
        for p,page in enumerate(doc,1):
            drawings=page.get_drawings()
            bands=staff_bands(drawings)
            if not bands:
                continue
            for kind,x,y,value in symbols(page,drawings,bands[0][1]):
                origin=dict(page=p,x=round(x,2),y=round(y,2))
                idx=min(range(len(bands)),key=lambda i:abs(bands[i][0]+2*bands[i][1]-y))
                top,sp,*_=bands[idx]
                staff=systems[p,idx//2+1]
                if not staff or abs(top+2*sp-y)>14*sp:
                    excluded.append(dict(kind=kind,value=value,reason="本編の譜表外",**origin))
                    continue
                # Snap each end to a written onset or bar line, separately for each repeat.
                def locate(pos):
                    bar=min(staff,key=lambda b:max(float(b["left"])-pos,pos-float(b["right"]),0))
                    return bar,order[int(bar["measure"])]
                b,ns=locate(x+(1.8*sp if kind=="arp" else 0))
                direct=kind in ("accent","tenuto","staccato","fermata","arp","trill","repeat")
                def point(n):
                    r=rows[n[6]["pdfRow"]]
                    return float(r["x"]),float(r["y"])
                def distance(n):
                    a,z=point(n)
                    if kind=="arp":
                        return abs(a-x-2*sp)+.12*abs(z-y)
                    return abs(a-x)+(.19*abs(z-y) if direct else 0)
                if kind=="fermata":
                    # A fermata on a final rest delays the next attack without holding a key.
                    m=int(b["measure"])
                    quiet=pauses[m,idx%2+1]
                    last=max(quiet,default=None)
                    if last and abs(last[0]-x)<=1.1*sp and (not ns or min(map(distance,ns))>sp):
                        span=last[1]*12
                        size=Fraction(str(b["expected_quarters"]))*12
                        if 0<span<=size and span.denominator==size.denominator==1:
                            for base in positions[m]:
                                stop=base+int(size)+(draft.get("pickup",0) if base==0 else 0)
                                tick=stop-int(span)
                                if not any(n[3]==idx%2 and tick<=n[0]<stop for n in ns):
                                    if stop not in holds or holds[stop][0]<tick:
                                        holds[stop]=tick,origin
                            continue
                if not ns:
                    excluded.append(dict(kind=kind,reason="小節内に打鍵なし",**origin))
                    continue
                note=min(ns,key=distance)
                a,z=point(note)
                if direct and (abs(a-x)>(5 if kind=="arp" else 1.5)*sp or abs(z-y)>10*sp):
                    excluded.append(dict(kind=kind,reason="近くの符頭を特定できず",**origin))
                    continue
                def snap(bar,group,pos):
                    limit=int(Fraction(str(bar["expected_quarters"]))*12)
                    shift=draft.get("pickup",0) if int(bar["measure"])==1 else 0
                    return min([(abs(float(bar["right"])-pos),shift+limit),
                                (abs(float(bar["left"])-pos),shift)]+
                               [(abs(point(n)[0]-pos),n[0]%48) for n in group])[1]
                for base in sorted({n[0]//48*48 for n in ns}):
                    t=base+(note[0]%48 if direct else snap(b,ns,x))
                    end=t+note[1]
                    opts=origin.copy()
                    if kind in ("down","up"):
                        pedals.append((t,kind,origin))
                        continue
                    if direct and kind!="fermata":
                        opts.update(hand=note[3],row=note[6]["pdfRow"])
                        if kind=="arp" and len({n[2] for n in ns if n[0]==t and n[3]==note[3]})<2:
                            continue
                        if kind in ("trill","repeat"):
                            opts.update(pitch=note[2],value=value)
                    if kind in ("tempo","dynamic"):
                        opts["value"]=value
                        if kind=="tempo" and p==1 and int(b["measure"])==1 and t<=draft.get("pickup",0):
                            continue  # 初速は既存のBPM選択に従う
                    if kind in ("rit","accel","crescendo","diminuendo"):
                        end=t+48
                        if value:
                            last,group=locate(value)
                            end=base+48*(int(last["measure"])-int(b["measure"]))+snap(last,group,value)
                            if end<=t:
                                excluded.append(dict(kind=kind,reason="終点が不明",**origin))
                                continue
                    emit(kind,t,min(end,draft["bars"]*48),**opts)
    for stop,(tick,origin) in holds.items():
        if not any(e["kind"]=="fermata" and e["end"]==stop for e in events):
            emit("fermata",tick,stop,rest=True,**origin)
    active=None
    for t,kind,origin in sorted(pedals,key=lambda e:(e[0],e[1]=="down")):
        if kind=="up" and active and t>active[0]:
            emit("pedal",active[0],t,**active[1])
            active=None
        elif kind=="down":
            if active:
                excluded.append(dict(kind="down",reason="解除位置が不明",**active[1]))
            active=t,origin
        else:
            excluded.append(dict(kind=kind,reason="開始位置が不明",**origin))
    if active:
        excluded.append(dict(kind="down",reason="解除位置が不明",**active[1]))
    return dict(events=sorted(events,key=lambda a:a["tick"]),excluded=excluded)
