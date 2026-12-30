from fractions import Fraction as F
from pathlib import Path
import tempfile
import unittest
from backend.engine import polyphony,duplicates
from backend.engine.timeline.tuplets import beam_tuplets
from backend.services import converter,proof,feedback
from backend.services.storage import save,table


class Recognition(unittest.TestCase):
    def setUp(self):
        self.note=dict(page="1",staff="1",measure="1",x="6",y="10",stem="2",beams="",
                       stem_direction="up",code="0xe0a4",timeline_status="candidate",onset="0",
                       corrected_duration="1",sounding_pitch_candidate="60")

    def test_rest_unique(self):
        rows=[dict(self.note,x=str(10*i),stem=str(i),onset=str(i) if i else "") for i in range(3)]
        bars=[dict(measure=1,page=1,expected_quarters=4)]
        rests=[dict(measure=1,staff=1,x=30,length=1)]
        self.assertFalse(polyphony.recover(rows,bars,[],{(1,1):4}))
        log=polyphony.recover(rows,bars,rests,{(1,1):4})
        self.assertEqual(log[0]["after"],["0","1"])

    def test_beam_between_staves(self):
        rows=[dict(self.note,x=str(12*i),stem=str(i+1),staff="1" if i==1 else "2",
                   beams="1",onset="") for i in range(4)]
        rows.append(dict(self.note,stem="5",corrected_duration="4"))
        bars=[dict(measure=1,page=1,expected_quarters=4)]
        polyphony.recover(rows,bars,[],{(1,2):4})
        self.assertEqual([r["onset"] for r in rows],["0","1","2","3","0"])
        self.assertEqual(rows[1]["beam_voice_staff"],"2")

    def test_shared_lengths_and_reattack(self):
        a=dict(self.note,shared_stem_split="primary")
        b=dict(self.note,shared_stem_split="candidate",original_stem="2",stem="3",
               stem_direction="down",corrected_duration="2")
        for rows,kind in [([a,b],"shared_head"),([a,b,dict(a,onset="1")],"different_lengths"),
                          ([self.note,self.note.copy()],"shared_head")]:
            groups,_=duplicates.audit(rows,"")
            duplicates.refine(rows,groups)
            self.assertEqual(groups[0]["classification"],kind)
            if rows==[a,b]:
                self.assertEqual(groups[0]["attack"],1)

    def test_tuplet_quantizes_endpoints_only(self):
        events=[(i*10,F(1,4),[dict(self.note,beams="2",y=5)]) for i in range(5)]
        result,found=beam_tuplets(events,[("0xe885",20,17)],4)
        self.assertTrue(found)
        ticks=[]
        for i,(_,d,ns) in enumerate(result):
            row=dict(ns[0],corrected_duration=str(d),onset=str(i*d))
            ticks.append(converter.event(row)[:2])
        self.assertEqual(sum(n for _,n in ticks),12)
        self.assertEqual([t+n for t,n in ticks], [t for t,_ in ticks[1:]]+[12])
        with self.assertRaises(ValueError):
            converter.event(dict(row,tuplet_ratio=""))

    def test_feedback(self):
        with tempfile.TemporaryDirectory() as folder:
            data=Path(folder)
            def create(name,sha="same",pitch="60"):
                out=data/name
                out.mkdir()
                save(out/"metadata.json",dict(sha256=sha,status="complete"))
                table(out/"performance.csv",[dict(self.note,sounding_pitch_candidate=pitch)])
                table(out/"bars.csv",[dict(page=1,staff=1,measure=1,system=1,left=0,right=50,expected_quarters="4")])
                save(out/"mapping.json",[dict(page=1,ticks=[0])])
                save(out/"navigation.json",dict(playback_order=[1]))
                return out
            def change(path,pitch):
                note=proof.Note(page=1,x=6,y=10,measure=1,pitch=pitch,start=0,length=12,hand=0,voice="")
                proof.apply(path,proof.Action(op="set",row=0,version=0,note=note))
            out=create("current")
            change(create("other","different"),62)
            self.assertFalse(feedback.report(out,data)["suggestions"])
            a=create("first")
            change(a,61)
            self.assertEqual(feedback.report(out,data)["suggestions"][0]["patch"],{"pitch":61})
            self.assertEqual(feedback.report(create("fixed",pitch="61"),data)["matched"],1)
            change(create("second"),62)
            self.assertEqual(feedback.report(out,data)["conflicts"],1)
            proof.apply(a,proof.Action(op="undo",version=1))
            self.assertEqual(feedback.report(out,data)["suggestions"][0]["patch"],{"pitch":62})
