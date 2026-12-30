from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from backend.services import verification,proof
from backend.services.comparison import compare
from backend.services.storage import save,table
from backend.services.xmlscore import parse
from test_stage2 import score,note


class VerificationTest(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d=self.out=Path(tmp.name)
        self.folder=d/"comparisons"/("a"*32)
        self.folder.mkdir(parents=True)
        rows=[dict(page=1,staff=1,measure=1,onset=i*2,corrected_duration=2,
                   sounding_pitch_candidate=60,x=i,y=0,beams="") for i in range(2)]
        table(d/"performance.csv",rows)
        table(d/"bars.csv",[dict(page=1,system=1,staff=1,measure=1,left=0,right=12,expected_quarters=4,
                                  status="single_voice_meter_candidate")])
        table(d/"curves.csv",[dict(kind="tie",source=0,target=1,flags="")])
        save(d/"review.json",{})
        save(d/"navigation.json",dict(playback_order=[1]))
        save(d/"mapping.json",[dict(ticks=[t],page=1,measure=1) for t in (0,24)])
        save(d/"draft.json",dict(notes=[[t,24,60,0,78,False,dict(pdfRow=i)] for i,t in enumerate((0,24))]))
        xml=score(note('<tie type="start"/>')+note('<tie type="stop"/>'))
        self.report=dict(compare(d,xml,"pair.xml"),id=self.folder.name,pdfSha256="example")
        save(self.folder/"report.json",self.report)
        self.frozen=(self.folder/"report.json").read_bytes()

    def test_xml_markers(self):
        xml=score('<direction><direction-type><pedal type="start"/><dynamics><mf/></dynamics></direction-type></direction>'+
                  note('<dot/><accidental>natural</accidental><time-modification><actual-notes>3</actual-notes></time-modification>'
                       '<notations><articulations><staccato/></articulations></notations>')+
                  '<barline><repeat direction="backward"/></barline>')
        b=parse(xml)["bars"][0]
        self.assertEqual(b["marks"],["pedal:start","dynamic:mf","staccato","repeat:backward"])
        self.assertEqual(b["events"][0]["dots"],1)
        self.assertEqual(b["events"][0]["tuplet"],"3")
        self.assertEqual(b["events"][0]["accidental"],"natural")

    def test_audit_undo_and_concurrent_progress(self):
        def bar():
            return verification.audit(self.out,self.folder)["measures"][0]
        req=verification.Decision(version=0,revision=0,measure=1,status="checked",memo="確認")
        verification.decide(self.out,self.folder,req)
        with self.assertRaises(proof.Conflict):
            verification.decide(self.out,self.folder,req)
        self.assertEqual(bar()["status"],"checked")
        v=proof.Note(page=1,x=0,y=0,measure=1,pitch=72,start=0,length=24,hand=1,voice="")
        proof.apply(self.out,proof.Action(version=0,row=0,op="set",note=v))
        result=bar()
        self.assertEqual((result["status"],result["before"],result["after"]),("stale",0,1))
        self.assertEqual(result["introduced"],1)
        self.assertIn("octave",result["reasons"])
        self.assertIn("hand",result["reasons"])
        self.assertNotIn("staff",result["reasons"])
        proof.apply(self.out,proof.Action(version=1,op="undo"))
        self.assertEqual(bar()["status"],"checked")
        self.assertEqual((self.folder/"report.json").read_bytes(),self.frozen)

    def test_atomic_batch_and_undo(self):
        d=self.out
        with self.assertRaises(ValueError):
            proof.apply_batch(d,self.report,proof.Batch(rows=[0,1],version=0))
        self.assertFalse((d/"corrections.json").exists())
        result=proof.apply_batch(d,self.report,proof.Batch(rows=[0],version=0))
        self.assertEqual(result["changes"]["0"]["tie"],1)
        with self.assertRaises(proof.Conflict):
            proof.apply_batch(d,self.report,proof.Batch(rows=[0],version=0))
        self.assertEqual(proof.apply(d,proof.Action(version=1,op="undo"))["changes"],{})
        self.assertEqual(proof.apply(d,proof.Action(version=2,op="redo"))["changes"],result["changes"])

    def test_symbol_and_rest_mismatch(self):
        self.report["marks"]=[["pedal:start","dynamic:mf","repeat:backward"]]
        self.report["measures"][0]["xmlRests"]=[dict(staff=1,length="1")]
        save(self.folder/"report.json",self.report)
        save(self.out/"expression.json",dict(events=[dict(kind="accent",tick=0)]))
        bar=verification.audit(self.out,self.folder)["measures"][0]
        self.assertTrue({"pedal","art","dynamic","repeat","rest"}<=set(bar["reasons"]))

    def test_deleted_note(self):
        proof.apply(self.out,proof.Action(op="remove",version=0,row=0))
        m=verification.audit(self.out,self.folder)["measures"][0]
        self.assertEqual(m["after"],1)
        self.assertTrue({"removed","xml"}<=set(m["reasons"]))
