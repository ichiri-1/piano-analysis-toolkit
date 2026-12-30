import hashlib
import logging
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
from backend.services import proof, verification
from starlette.concurrency import run_in_threadpool
from backend.services import audiveris
from backend.services.interpretation import overview, arrange

from backend.services.converter import retry_short_measure
from backend.services.storage import DATA, ROOT, TEMP, load, save

router = APIRouter(prefix="/api/analyses")
FILES = {"expression.json", "rests.csv", "tempo.json", "performance.csv", "timing.csv", "curves.csv", "timeline_audit.json", "notes.csv", "bars.csv", "dots.csv", "navigation.json", "pitch.csv",
         "keys.csv", "accidentals.csv", "octaves.csv", "octave_changes.csv",
         "sounding.csv", "duplicates.csv", "mapping.json", "unresolved.csv",
         "summary.json", "review.json", "draft.json", "metadata.json"}


def update(out, **changes):
    path = out / "metadata.json"
    save(path, {**load(path), **changes})


def process(job):
    out = DATA / job
    failure = None
    try:
        update(out, status="running")
        auto = load(out/"metadata.json").get("audiveris")
        with (ROOT / "logs" / (job + ".log")).open("wb") as log:
            result = subprocess.run([sys.executable, "-X", "utf8", "-m", "backend.services.analyzer", job],
                                    cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900)
        if result.returncode:
            failure = load(out / "error.json")["message"] if (out / "error.json").exists() else "解析が中断されました。"
        if not failure and auto and (out/"draft.json").is_file():
            save(out/"omr.json",dict(status="queued"))
            update(out,status="complete",summary=load(out/"summary.json"))
            audiveris.run_review(out,TEMP/(job+".pdf"),ROOT/"logs"/(job+"-omr.log"))
    except Exception:
        logging.exception("Analysis %s", job)
        failure = "解析処理を完了できませんでした。ログを確認してください。"
    finally:
        (TEMP / (job + ".pdf")).unlink(missing_ok=True)
    if failure:
        update(out, status="failed", error=failure)
    else:
        update(out, status="complete", summary=load(out / "summary.json"))


def initialize():
    for directory in (DATA, TEMP, ROOT / "logs"):
        directory.mkdir(parents=True, exist_ok=True)
    for path in DATA.glob("*/metadata.json"):
        meta = load(path)
        state = path.parent/"omr.json"
        if state.exists() and load(state)["status"] in ("queued","running"):
            save(state,dict(status="failed",error="前回の比較が中断されました。"))
        if meta["status"] == "complete":
            try:
                retry_short_measure(path.parent, meta)
            except (OSError, ValueError, KeyError, TypeError):
                logging.exception("Cannot refresh conversion for %s", path.parent.name)
        elif meta["status"] in {"queued", "running"}:
            update(path.parent, status="failed", error="前回の起動中に解析が中断されました。")
    for pdf in TEMP.glob("*.pdf"):
        if len(pdf.stem) == 32 and all(c in "0123456789abcdef" for c in pdf.stem):
            pdf.unlink()
    return ThreadPoolExecutor(max_workers=1)


def folder(job):
    if len(job) != 32 or any(c not in "0123456789abcdef" for c in job) or not (DATA / job / "metadata.json").is_file():
        raise HTTPException(404, "解析結果がありません。")
    return DATA / job


@router.post("", status_code=202)
async def submit(request: Request, name: str, auto: bool=False):
    if request.headers.get("content-type") != "application/pdf" or not name.lower().endswith(".pdf"):
        raise HTTPException(415, "PDFファイルを選んでください。")
    job = uuid4().hex
    pdf = TEMP / (job + ".pdf")
    out = DATA / job
    try:
        digest = hashlib.sha256()
        with pdf.open("xb") as handle:
            async for chunk in request.stream():
                if handle.tell() + len(chunk) >= 36_000_000:
                    raise HTTPException(413, "36 MB 未満のPDFを指定してください。")
                digest.update(chunk)
                handle.write(chunk)
        with pdf.open("rb") as handle:
            if b"%PDF-" not in handle.read(1024):
                raise HTTPException(400, "PDFの内容を確認できません。")
        meta = dict(id=job, name=name[:255], sha256=digest.hexdigest(), status="queued",
                    created=datetime.now(timezone.utc).isoformat(), engine="v110 + v112 + v102 + v115 / review-4", audiveris=auto)
        out.mkdir()
        save(out / "metadata.json", meta)
        request.app.state.queue.submit(process, job)
        return meta
    except BaseException:
        pdf.unlink(missing_ok=True)
        raise


@router.get("")
def history():
    return sorted((load(p) for p in DATA.glob("*/metadata.json")), key=lambda m: m["created"], reverse=True)


@router.get("/{job}/feedback")
def feedback_report(job: str):
    from backend.services.feedback import report
    out=folder(job)
    if not (out/"draft.json").is_file():
        raise HTTPException(404,"変換結果がありません。")
    return report(out,DATA)


@router.get("/{job}")
def detail(job: str):
    out = folder(job)
    meta = load(out / "metadata.json")
    if meta["status"] in {"complete", "failed"}:
        meta["files"] = sorted(name for name in FILES if (out / name).is_file())
        if (out / "review.json").exists():
            meta.update(load(out / "review.json"))
        if (out/"draft.json").exists() and (out/"mapping.json").exists() and (out/"sounding.csv").exists():
            meta["corrections"] = len(proof.journal(out)["changes"])
        if (out/"performance.csv").exists() and (out/"draft.json").exists():
            meta["interpretation"] = overview(out)
            if (out/"expression.json").exists():
                meta["expression"] = load(out/"expression.json")
            meta["canGenerate"] = bool(audiveris.installation())
            if (out/"omr.json").exists():
                meta["omr"] = load(out/"omr.json")
            if (out/"comparison.json").exists():
                report = report_path(out,load(out/"comparison.json")["id"])
                meta["comparison"] = load(report)
    return meta


def report_path(out, uid):
    if len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid):
        raise HTTPException(404,"比較結果がありません。")
    path = out/"comparisons"/uid/"report.json"
    if not path.is_file():
        raise HTTPException(404,"比較結果がありません。")
    return path


@router.get("/{job}/comparisons/{uid}/{name}")
def download_comparison(job:str,uid:str,name:str):
    report = report_path(folder(job),uid)
    if name not in ("report.json","audiveris.mxl") or not (report.parent/name).is_file():
        raise HTTPException(404,"比較ファイルがありません。")
    return FileResponse(report.parent/name,filename=name,media_type="application/octet-stream")


@router.post("/{job}/compare")
async def compare_upload(job:str,request:Request,name:str):
    out=folder(job)
    if not (out/"performance.csv").is_file() or not (out/"draft.json").is_file():
        raise HTTPException(409,"新版でPDFを再解析してください。")
    if (out/"omr.json").exists() and load(out/"omr.json")["status"] in ("queued","running"):
        raise HTTPException(409,"比較中です。")
    generate = name.lower().endswith(".pdf")
    if not generate and not name.lower().endswith((".mxl",".musicxml",".xml")):
        raise HTTPException(415,"MXL・MusicXMLまたは元のPDFを選択してください。")
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>=36_000_000:
            raise HTTPException(413,"36 MB 未満のファイルを指定してください。")
        data.extend(chunk)
    if generate:
        if hashlib.sha256(data).hexdigest()!=load(out/"metadata.json")["sha256"]:
            raise HTTPException(409,"解析したPDFと内容が異なります。同じPDFを選んでください。")
        if not audiveris.installation():
            raise HTTPException(409,"Audiverisが見つかりません。")
        pdf=TEMP/(uuid4().hex+".pdf")
        try:
            pdf.write_bytes(data)
            save(out/"omr.json",dict(status="queued"))
            request.app.state.queue.submit(audiveris.run_review,out,pdf,ROOT/"logs"/(job+"-omr.log"))
        except Exception:
            pdf.unlink(missing_ok=True)
            save(out/"omr.json",dict(status="failed",error="比較を開始できませんでした。"))
            raise
        return dict(status="queued")
    try:
        uid=await run_in_threadpool(audiveris.store_report,out,bytes(data),name)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    save(out/"omr.json",dict(status="complete"))
    return dict(status="complete",id=uid)


@router.get("/{job}/draft")
def draft(job: str, comparison: str='', ties: bool=False, hands: bool=False, grace: bool=False):
    out = folder(job)
    if load(out / "metadata.json")["status"] != "complete" or not (out / "draft.json").is_file():
        raise HTTPException(409, "下書きを作成できません。")
    if comparison or ties or hands or grace:
        report = load(report_path(out,comparison)) if comparison or ties or hands else {}
        if grace and not (out/"performance.csv").exists():
            raise HTTPException(409,"新版で再解析してください。")
        return arrange(out,report,ties,grace,hands)
    return load(out / "draft.json")


def proof_folder(job):
    out=folder(job)
    if not all((out/name).is_file() for name in ("draft.json","mapping.json","sounding.csv","navigation.json","bars.csv")):
        raise HTTPException(409,"下書きのある解析結果を選択してください。")
    return out


def verified_folder(job,comparison):
    out=proof_folder(job)
    path=report_path(out,comparison)
    if load(out/"comparison.json")["id"]!=comparison:
        raise HTTPException(409,"比較資料が変更されました。解析履歴を開き直してください。")
    return out,path.parent


@router.get("/{job}/verification/{comparison}")
def verification_report(job:str,comparison:str):
    return verification.audit(*verified_folder(job,comparison))


@router.put("/{job}/verification/{comparison}")
def save_decision(job:str,comparison:str,action:verification.Decision):
    try:
        return verification.decide(*verified_folder(job,comparison),action)
    except proof.Conflict as exc:
        raise HTTPException(409,str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@router.put("/{job}/verification/{comparison}/batch")
def apply_proposals(job:str,comparison:str,action:proof.Batch):
    out,directory=verified_folder(job,comparison)
    try:
        return proof.apply_batch(out,load(directory/"report.json"),action)
    except proof.Conflict as exc:
        raise HTTPException(409,str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@router.get("/{job}/score")
def score(job:str):
    return proof.score(proof_folder(job))


@router.put("/{job}/corrections")
def correct(job:str,action:proof.Action):
    try:
        return proof.apply(proof_folder(job),action)
    except proof.Conflict as exc:
        raise HTTPException(409,str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@router.post("/{job}/page/{number}")
async def render_page(job:str,number:int,request:Request):
    out=proof_folder(job)
    if request.headers.get("content-type")!="application/pdf":
        raise HTTPException(415,"PDFを選択してください。")
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>=36_000_000:
            raise HTTPException(413,"36 MB 未満のPDFを指定してください。")
        data.extend(chunk)
    try:
        png,headers=proof.render(out,data,number)
    except proof.Conflict as exc:
        raise HTTPException(409,str(exc)) from exc
    except (ValueError,RuntimeError) as exc:
        raise HTTPException(422,"原譜ページを表示できません。") from exc
    return Response(png,media_type="image/png",headers=headers)


@router.get("/{job}/files/{name}")
def download(job: str, name: str):
    out = folder(job)
    if name not in FILES or not (out / name).is_file():
        raise HTTPException(404, "ファイルがありません。")
    return FileResponse(out / name, filename=name, media_type="application/octet-stream")
