from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from backend.services.comparison import align, compare, match, voices_in_bar
from backend.services.interpretation import arrange, ornaments
from backend.services.storage import save, table, load
from backend.services.xmlscore import parse


def score(body):
    return ('<score-partwise xmlns="urn:test"><part id="A"><measure number="1">'
            '<attributes><divisions>3</divisions></attributes>'+body+
            '</measure></part></score-partwise>').encode()


def note(tie="",extra="",voice="1",length=6):
    return ('<note>'+extra+'<pitch><step>C</step><octave>4</octave></pitch>'
            f'<duration>{length}</duration><voice>{voice}</voice><staff>1</staff>'+tie+'</note>')


class ComparisonTest(TestCase):
    def test_archive_namespace_voices_and_rests(self):
        data = score('<sound tempo="123"/>'+note(length=1)+note(extra="<chord/>",length=1)+
                     '<note><rest/><duration>11</duration><voice>1</voice></note>'+
                     '<backup><duration>12</duration></backup>'+note(voice="2",length=12))
        stream = BytesIO()
        with ZipFile(stream,"w") as z:
            z.writestr("META-INF/container.xml",'<container><rootfile full-path="s/a.musicxml"/></container>')
            z.writestr("ignore.xml","")
            z.writestr("s/a.musicxml",data)
        bar = parse(stream.getvalue())["bars"][0]
        self.assertEqual(bar["problems"],[])
        self.assertEqual(bar["voices"],{"1.1":"4","1.2":"4"})
        self.assertEqual(bar["tempos"],[123])
        self.assertEqual(bar["rests"][0]["start"],"1/3")
        self.assertEqual([e["start"] for e in bar["events"]],["0"]*3)

    def test_reject_invalid_xml(self):
        for data in [b"PKbad",b"<!DOCTYPE a [<!ENTITY x 'xx'>]><a/>",b"<score-timewise/>",b"<a"]:
            with self.assertRaises(ValueError):
                parse(data)

    def test_alignment_gap_and_rejection(self):
        a,b,c,d = [Counter([i]) for i in range(4)]
        self.assertEqual(align([a,b,c,d],[a,c,d]),[(1,1),(2,None),(3,2),(4,3)])
        with self.assertRaises(ValueError):
            align([a,b,c,d],[a])

    def test_match_unison_and_differences(self):
        a=dict(pitch=60,start="0",length="1",staff=1,grace=False)
        for key,new in [("pitch",62),("length","2"),("staff",2),("start","1")]:
            other={**a,key:new}
            self.assertEqual(list(match([a],[other]))[0][2],[key])
        self.assertEqual([e[2] for e in match([a,a],[a])],[[],["pdf"]])

    def test_voice_overlap(self):
        a = dict(row=0,start="0",length="2",staff=2,grace=False)
        entries=[dict(pdf=a,xml=dict(voice="1.1"),diff=[]),
                 dict(pdf=dict(a,row=1,start="1"),xml=dict(voice="1.2"),diff=[])]
        self.assertEqual(voices_in_bar(entries)[1],[])
        entries[1]["xml"]["voice"]="1.1"
        self.assertEqual(voices_in_bar(entries)[1],[0,1])

    def test_tie_requires_both_sources_and_unique_voice(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            rows=[dict(page=1,staff=1,measure=1,onset=i*2,corrected_duration=2,
                       sounding_pitch_candidate=60,x=i,y=0,beams="") for i in (0,1)]
            table(root/"performance.csv",rows)
            table(root/"bars.csv",[dict(page=1,staff=1,measure=1,expected_quarters=4,
                                        status="single_voice_meter_candidate")])
            table(root/"curves.csv",[dict(kind="tie",source=0,target=1,flags="")])
            save(root/"review.json",{})
            save(root/"mapping.json",[dict(ticks=[0]),dict(ticks=[24])])
            original=dict(notes=[[t,24,60,0,78,False,dict(pdfRow=i)] for i,t in enumerate((0,24))])
            save(root/"draft.json",original)
            first=note('<tie type="start"/>')
            last=note('<tie type="stop"/>')
            data=compare(root,score(first+last),"pair.xml")
            self.assertEqual(data["ties"],[[0,1]])
            self.assertEqual(arrange(root,data,ties=True)["notes"][0][:2],[0,48])
            self.assertEqual(load(root/"draft.json"),original)
            for item in [note(),note('<tie type="stop"/>',voice="2"),
                         note('<tie type="stop"/><notations><slur type="stop"/></notations>')]:
                self.assertFalse(compare(root,score(first+item),"test")["ties"])
            table(root/"curves.csv",[dict(kind="tie",source=0,target=1,flags="branch")])
            self.assertFalse(compare(root,score(first+last),"test")["ties"])

    def test_grace_must_not_overwrite_held_note(self):
        base=dict(page=1,staff=1,measure=1,x="30",y="4")
        rows=[base,dict(base,grace_target_x="30",grace_target_y="4",grace_order=1,
                        sounding_pitch_candidate=62)]
        draft=dict(notes=[[6,6,60,0,64,False,dict(pdfRow=0)]])
        self.assertEqual(ornaments(rows,draft)[0][:3],[5,1,62])
        draft["notes"].append([0,6,62,0,64,False,dict(pdfRow=2)])
        self.assertEqual(ornaments(rows,draft),[])
