"""第5段階の確認履歴と修正は一時コピーにだけ保存する。"""
from pathlib import Path
import sys
from compare_browser import run
from backend.api import analysis


def exercise(chrome,url,root):
    p=chrome.new_page(viewport={"width":1380,"height":912})
    p.set_default_timeout(10000)
    errors=[]
    p.on("pageerror",lambda e:(errors.append(str(e)),print(e,flush=True)))
    click=p.click
    def ready():
        p.wait_for_selector("#pfAudit:not([inert]) #pfEntries tr")
    def enter():
        p.goto(url)
        click("#songOpen")
        click("#mxPdf")
        click("#pdfVerify")
        ready()
    enter()
    assert "64" in p.inner_text("#pfProgress")
    p.select_option("#pfReason","length")
    assert "音価" in p.inner_text("#pfReasons")
    m=p.input_value("#pfAuditBar")
    p.fill("#pfMemo","声部を確認")
    click("#pfChecked")
    p.wait_for_function("document.querySelector('#pfProgress').textContent.includes('確認済み 1 /')")
    enter()
    p.select_option("#pfScope","checked")
    assert m==p.input_value("#pfAuditBar") and p.input_value("#pfMemo")=="声部を確認"
    click("#pfSelectTies")
    print(p.inner_text("#pfBatch"),flush=True)
    assert "58" in p.inner_text("#pfBatch")
    click("#pfBefore")
    click("#pfAfter")
    for button in ["Batch","Undo","Redo","Undo"]:
        with p.expect_response(lambda r:r.url.endswith(("/batch","/corrections"))) as resp:
            click("#pf"+button)
        assert resp.value.ok,resp.value.text()[:240]
        ready()
        count=len(resp.value.json()["changes"])
        assert count==(0 if button=="Undo" else 58),count
        print(button,p.inner_text("#pfCount"),flush=True)
    with p.expect_download() as dl:
        click("#pfAuditSave")
    assert dl.value.path().stat().st_size>10000
    click("#pfDraft")
    p.wait_for_selector("#mxPanel")
    click("#mxFinalCheck")
    print(p.inner_text("#mxCheckSummary"),flush=True)
    assert "MIDI差分 0" in p.inner_text("#mxCheckSummary")
    click("#mxCheckClose")
    click("#mxApply")
    p.wait_for_selector("#mxPanel",state="hidden")
    assert p.evaluate("song.review.finalCheck.midiDiff")==0
    assert not errors,errors
    print("Stage 5 OK",flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]).resolve(),exercise)
