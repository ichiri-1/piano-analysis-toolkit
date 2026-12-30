"""Windows版Audiverisの同梱Javaで、PDFごとに作業フォルダを分離して実行。"""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import logging
from uuid import uuid4

from .comparison import compare
from .storage import load, save


def installation():
    base = os.environ.get("AUDIVERIS_HOME")
    root = Path(base) if base else Path(os.environ.get("ProgramFiles", r"C:\Program Files"))/"Audiveris"
    if (root/"runtime/bin/java.exe").is_file() and (root/"app/audiveris.jar").is_file():
        return root.resolve()


def generate(pdf, log):
    root = installation()
    if not root:
        raise ValueError("Audiverisが見つかりません。出力済みのMXLを選択してください。")
    with TemporaryDirectory(dir=pdf.parent, prefix="omr-") as folder:
        command = [str(root/"runtime/bin/java.exe"), "-Djava.awt.headless=true",
                   "-Dfile.encoding=UTF-8", "--add-exports=java.desktop/sun.awt.image=ALL-UNNAMED",
                   "--enable-native-access=ALL-UNNAMED", "-Xmx4096m", "-cp", str(root/"app/*"),
                   "Audiveris", "-batch", "-export", "-output", folder, "--", str(pdf.resolve())]
        with log.open("wb") as handle:
            completed = subprocess.run(command, cwd=folder, stdout=handle, stderr=subprocess.STDOUT,
                                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0), timeout=1800)
        paths = list(Path(folder).rglob("*.mxl"))
        if len(paths)>1:
            raise ValueError("複数の楽章が出力されました。対応する楽章のMXLを個別に選択してください。")
        if completed.returncode or not paths:
            raise ValueError("AudiverisでMXLを生成できませんでした。ログまたは作成済みMXLを確認してください。")
        if paths[0].stat().st_size>=36_000_000:
            raise ValueError("出力したMXLが36 MB以上です。")
        return paths[0].read_bytes()


def store_report(out, blob, name, generated=False):
    result = compare(out, blob, name)
    uid = uuid4().hex
    location = out/"comparisons"/uid
    location.mkdir(parents=True)
    result.update(id=uid, generated=generated, pdfSha256=load(out/"metadata.json")["sha256"],
                  created=datetime.now(timezone.utc).isoformat())
    if generated:
        (location/"audiveris.mxl").write_bytes(blob)
    save(location/"report.json",result)
    save(out/"comparison.json",dict(id=uid))
    return uid


def run_review(out, pdf, log):
    save(out/"omr.json",dict(status="running"))
    try:
        blob = generate(pdf,log)
        store_report(out,blob,"Audiveris.mxl",True)
        status = dict(status="complete")
    except subprocess.TimeoutExpired:
        status = dict(status="failed",error="Audiverisが30分以内に完了しませんでした。")
    except Exception as exc:
        logging.exception("Audiveris %s",out.name)
        status = dict(status="failed",error=str(exc) if isinstance(exc,ValueError) else "比較に失敗しました。ログを確認してください。")
    finally:
        pdf.unlink(missing_ok=True)
    save(out/"omr.json",status)
