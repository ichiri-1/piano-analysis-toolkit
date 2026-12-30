from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.main import app
from backend.api import analysis
from backend.services.storage import save


class ApiTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        changes = patch.multiple(analysis, DATA=root / "data", TEMP=root / "tmp", ROOT=root)
        changes.start()
        self.addCleanup(changes.stop)
        self.client = self.enterContext(TestClient(app))

    def post(self, data=b"%PDF-1.7", **extra):
        return self.client.post("/api/analyses", params={"name":"テスト.pdf"},content=data,
                                headers={"Content-Type":"application/pdf",**extra})

    def test_validate_and_delete(self):
        self.assertEqual(self.post(b"invalid").status_code,400)
        self.assertEqual(self.post(Origin="https://example.com").status_code,403)
        self.assertEqual(self.client.get("/api/analyses/unknown").status_code,404)
        self.assertFalse(list(analysis.TEMP.iterdir()))

    def test_process_failure(self):
        with patch.object(analysis.subprocess,"run",return_value=analysis.subprocess.CompletedProcess([],1)):
            job = self.post().json()["id"]
            app.state.queue.shutdown()
        self.assertFalse(list(analysis.TEMP.iterdir()))
        self.assertEqual(self.client.get("/api/analyses/"+job).json()["status"],"failed")
        self.assertEqual(self.client.get("/api/analyses/"+job+"/draft").status_code,409)

    def test_compare_wrong_pdf_and_missing_app(self):
        from hashlib import sha256
        pdf=b"%PDF-1.7"
        job="a"*32
        root=analysis.DATA/job
        root.mkdir()
        save(root/"metadata.json",dict(id=job,status="complete",sha256=sha256(pdf).hexdigest()))
        save(root/"draft.json",dict(notes=[]))
        (root/"performance.csv").touch()
        endpoint="/api/analyses/"+job
        compare=endpoint+"/compare?name=input.pdf"
        self.assertEqual(self.client.post(compare,content=b"%PDF-other").status_code,409)
        with patch.object(analysis.audiveris,"installation",return_value=None):
            self.assertEqual(self.client.post(compare,content=pdf).status_code,409)
        self.assertEqual(self.client.post(endpoint+"/compare?name=bad.mxl",content=b"PK").status_code,422)
        self.assertEqual(self.client.get(endpoint+"/draft?comparison=x&ties=true").status_code,404)
        self.assertEqual(self.client.get(endpoint+"/draft").json(),{"notes":[]})
        self.assertFalse(list(analysis.TEMP.iterdir()))

    def test_compare_failure_preserves_draft(self):
        def simulate(args, **kwargs):
            folder=analysis.DATA/args[-1]
            save(folder/"summary.json",{"heads":1})
            save(folder/"draft.json",{"bars":1})
            return analysis.subprocess.CompletedProcess(args,0)
        with patch.object(analysis.subprocess,"run",side_effect=simulate), patch.object(
                analysis.audiveris,"generate",side_effect=ValueError("テスト")), self.assertLogs(level="ERROR"):
            response=self.client.post("/api/analyses?name=test.pdf&auto=true",content=b"%PDF-1.7",
                                      headers={"Content-Type":"application/pdf"})
            job=response.json()["id"]
            app.state.queue.shutdown()
        self.assertEqual(analysis.load(analysis.DATA/job/"omr.json")["status"],"failed")
        self.assertEqual(self.client.get("/api/analyses/"+job+"/draft").status_code,200)
        self.assertFalse(list(analysis.TEMP.iterdir()))

    def test_history(self):
        def simulate(args, **kwargs):
            folder = analysis.DATA/args[-1]
            save(folder/"summary.json",{"heads":1})
            save(folder/"draft.json",{"bars":1})
            return analysis.subprocess.CompletedProcess(args,0)
        with patch.object(analysis.subprocess,"run",side_effect=simulate):
            job = self.post().json()["id"]
            app.state.queue.shutdown()
        endpoint = "/api/analyses/"+job
        self.assertFalse(list(analysis.TEMP.iterdir()))
        self.assertEqual(self.client.get("/api/analyses").json()[0]["status"],"complete")
        self.assertEqual(self.client.get(endpoint+"/draft").json(),{"bars":1})
        self.assertEqual(self.client.get(endpoint+"/files/summary.json").json(),{"heads":1})
        self.assertEqual(self.client.get(endpoint+"/files/error.json").status_code,404)
