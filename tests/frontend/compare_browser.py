"""保存済みの『春泥棒』を一時環境へ複製して比較・編集・MIDI出力をテスト。"""
import shutil
import socket
import sys
import threading
import time
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright

import browser

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from backend.api import analysis
from backend.main import app


def midi_counts(raw):
    # このアプリの出力はメタトラックと左右2トラック。ランニングステータスなし。
    pos=14
    on=off=0
    for track in range(3):
        assert raw[pos:pos+4]==b"MTrk"
        end=pos+8+int.from_bytes(raw[pos+4:pos+8],"big")
        pos+=8
        if track==0:
            pos=end
            continue
        while pos<end:
            while raw[pos]&128:
                pos+=1
            pos+=1
            if raw[pos:pos+3]==bytes([255,47,0]):
                pos+=3
                break
            assert raw[pos]>>4 in (8,9)
            on+=raw[pos]>>4==9
            off+=raw[pos]>>4==8
            pos+=3
        assert pos==end
    return on,off


def exercise(page, url, xml):
    errors=[]
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.set_default_timeout(12000)
    page.goto(url)
    page.click("#songOpen")
    page.click("#mxPdf")
    page.locator("#pdfDraft").wait_for()
    assert "3,525" in page.inner_text("#pdfCompare")
    assert "undefined" not in page.text_content("#pdfResult")
    page.locator("#pdfCompare details summary").first.click()
    page.locator("#pdfBar").select_option(index=2)
    assert page.locator("#pdfCompare table tr").count()>1
    page.locator("#pdfCompare details summary").first.click()
    with page.expect_response(lambda r:r.url.find("/compare?")>0) as response:
        page.set_input_files("#pdfXml",str(xml))
    assert response.value.ok
    page.wait_for_function("document.querySelector('#pdfCompare')?.textContent.includes('3,525') && !document.querySelector('#pdfCompare a[download=\"audiveris.mxl\"]')")
    assert page.is_disabled("#pdfDraft")
    page.check("#pdfAgree")
    page.check("#pdfGrace")
    assert page.is_disabled("#pdfDraft")
    page.check("#pdfHands")
    page.check("#pdfTies")
    assert "未配置 3 件" in page.inner_text("#pdfResult")
    page.check("#pdfAgree")
    page.click("#pdfDraft")
    page.locator("#mxPanel").wait_for()
    assert page.input_value("#mxBPM")=="125"
    page.click("#mxApply")
    page.locator("#mxPanel").wait_for(state="hidden")
    actual=page.evaluate("""()=>[song.notes.length,song.notes.reduce((t,n)=>t+(n[6].tieRows?.length||0),0),
      song.notes.filter(n=>n[6].graceTarget!=null).length,song.notes.filter(n=>n[6].beforeHand!=null).length,song.bpm]""")
    assert actual==[3315,388,7,4,125],actual
    with page.expect_download() as dl:
        page.evaluate("()=>exportMidi()")
    binary=dl.value.path().read_bytes()
    assert binary.startswith(b"MThd")
    on,off=midi_counts(binary)
    assert on==off and on>3000
    print("MIDI NoteOn/Off",on,off,flush=True)
    assert not errors,errors
    print("Stage 2",actual,flush=True)


def run(source, custom=None):
    meta=analysis.load(source/"metadata.json")
    job=meta["id"]
    xml=next(source.glob("comparisons/*/audiveris.mxl"),None)
    with TemporaryDirectory(dir=ROOT/"tmp") as folder, socket.socket() as sock:
        root=Path(folder)
        shutil.copytree(source,root/"data"/job)
        sock.bind(("127.0.0.1",0))
        browser.URL=f"http://127.0.0.1:{sock.getsockname()[1]}/"
        with patch.multiple(analysis,ROOT=root,DATA=root/"data",TEMP=root/"tmp"):
            server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
            thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.1)
                with sync_playwright() as pw:
                    b=pw.chromium.launch(channel="chrome",headless=True)
                    try:
                        if custom:
                            custom(b, browser.URL, root)
                        else:
                            browser.exercise(b.new_page(viewport={"width":1440,"height":900}),root,None)
                            exercise(b.new_page(viewport={"width":840,"height":740}),browser.URL,xml)
                    finally:
                        b.close()
            finally:
                server.should_exit=True
                thread.join(8)


if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
