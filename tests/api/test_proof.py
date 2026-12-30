"""原譜差し替え防止、原譜を残さない描画、修正データの独立性。"""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import fitz
from fastapi.testclient import TestClient

from backend.api import analysis
from backend.main import app
from backend.services.storage import load,save,table


class ProofTest(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.enterContext(patch.multiple(analysis,ROOT=root,DATA=root/"data",TEMP=root/"tmp"))
        self.client=self.enterContext(TestClient(app))
        job="1"*32
        self.path="/api/analyses/"+job
        self.out=analysis.DATA/job
        self.out.mkdir()
        with fitz.open() as doc:
            doc.new_page(width=210,height=300).set_rotation(90)
            doc.new_page()
            self.pdf=doc.tobytes()
        save(self.out/"metadata.json",dict(id=job,status="complete",sha256=hashlib.sha256(self.pdf).hexdigest()))
        save(self.out/"navigation.json",dict(playback_order=[1]))
        save(self.out/"mapping.json",[{"page":"1","ticks":[]},{"page":"1","attackRow":0,"ticks":[]}])
        save(self.out/"draft.json",dict(notes=[],bars=1))
        table(self.out/"bars.csv",[dict(page=1,measure=1,staff=1,system=1,expected_quarters="3",left=10,right=210)])
        table(self.out/"sounding.csv",[dict(page=1,measure=1,staff=1,x=42,y=93,onset="",
                                           corrected_duration="1/3",sounding_pitch_candidate=63)])
        self.note=dict(page=1,measure=1,x=44.5,y=93,start=30,length=6,pitch=63,hand=0,voice="1",tie=None)

    def action(self,version,op="set",row=0,**fields):
        data=dict(version=version,row=row,op=op)
        if op=="set":
            data["note"]={**self.note,**fields}
        return self.client.put(self.path+"/corrections",json=data)

    def test_page_source_and_rotation(self):
        def render(data,number=1):
            return self.client.post(self.path+f"/page/{number}",content=data,headers={"content-type":"application/pdf"})
        self.assertEqual(render(self.pdf+b"other").status_code,409)
        self.assertEqual(render(self.pdf,3).status_code,422)
        page=render(self.pdf)
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.headers["x-score-pages"],"2")
        self.assertEqual(float(page.headers["x-score-width"]),210)
        self.assertTrue(page.content.startswith(b"\x89PNG"))
        self.assertFalse(list(self.out.parent.parent.rglob("*.pdf")))

    def test_edit_history_and_conflict(self):
        before={p:p.read_bytes() for p in self.out.iterdir()}
        entry=self.client.get(self.path+"/score").json()["rows"][0]
        self.assertIsNone(entry["start"])
        self.assertEqual(entry["length"],4)
        self.assertEqual(self.action(0).json()["changes"]["0"],self.note)
        self.assertEqual(self.action(0,"remove").status_code,409)
        self.assertEqual(self.action(1,"remove").json()["changes"]["0"],{"removed":True})
        self.assertEqual(self.action(2,"undo").json()["changes"]["0"],self.note)
        self.assertEqual(self.action(3,"redo").json()["changes"]["0"],{"removed":True})
        self.assertFalse(self.action(4,"reset").json()["changes"])
        self.assertTrue(self.action(5,row=-1).json()["changes"]["-1"])
        self.assertFalse(self.action(6,"undo").json()["changes"])
        self.assertEqual(self.action(7,pitch=72).json()["redo"],[])
        self.assertEqual(self.action(8,"redo").status_code,422)
        self.assertEqual(self.client.get(self.path+"/score").json()["journal"]["version"],8)
        self.assertTrue(all(p.read_bytes()==data for p,data in before.items()))

    def test_invalid_edit_cannot_modify_source(self):
        for kwargs in [dict(start=31),dict(pitch=109),dict(measure=2),dict(page=2),
                       dict(length=0),dict(tie=0),dict(hand=2),dict(row=1),dict(row=7)]:
            self.assertEqual(self.action(0,**kwargs).status_code,422)
        self.assertFalse((self.out/"corrections.json").exists())
