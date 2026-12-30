"""実際のWindows版Audiverisで同時解析。履歴はテスト専用。"""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.main import app
from backend.api import analysis


def run(pdf):
    with TemporaryDirectory(dir=ROOT/"tmp") as tmp:
        work = Path(tmp)
        shutil.copytree(ROOT/"backend",work/"backend",ignore=shutil.ignore_patterns("__pycache__"))
        with patch.multiple(analysis,ROOT=work, DATA=work/"data/analyses",TEMP=work/"tmp"), TestClient(app) as client:
            resp = client.post("/api/analyses",params=dict(name=pdf.name,auto=True),
                               content=pdf.read_bytes(),headers={"content-type":"application/pdf"})
            assert resp.status_code == 202
            job = resp.json()["id"]
            analysis_job = "/api/analyses/"+job
            app.state.queue.shutdown()
            data=client.get(analysis_job).json()
            if data.get("omr",{}).get("status")!="complete":
                for log in (work/"logs").glob("*.log"):
                    print(log.read_text("utf8",errors="replace")[-1200:])
                raise AssertionError(data.get("omr",data.get("error")))
            assert not list(analysis.TEMP.rglob("*.pdf"))
            report=data["comparison"]
            assert report["generated"] and report["ties"]
            assert client.get(analysis_job+"/comparisons/"+report["id"]+"/audiveris.mxl").content.startswith(b"PK")
            draft=client.get(analysis_job+"/draft", params=dict(comparison=report["id"],ties=True,hands=True,grace=True)).json()
            assert len(draft["notes"])==data["summary"]["placed"]-len(report["ties"])+len(data["interpretation"]["grace"])
            print(report["counts"],len(report["ties"]),len(draft["notes"]),flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
