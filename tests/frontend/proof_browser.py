"""「花の塔」の履歴コピーにだけ変更を書き込む。"""
from pathlib import Path
import sys
import hashlib
from compare_browser import ROOT,run
from backend.api import analysis


def exercise(chrome,url,root):
    job=analysis.history()[0]["id"]
    folder=root/"data"/job
    original=(folder/"draft.json").read_bytes()
    page=chrome.new_page(viewport={"width":1380,"height":920})
    page.set_default_timeout(10000)
    errors=[]
    page.on("pageerror",lambda e:(errors.append(str(e)),print(e,flush=True)))
    click=page.click
    def open_score():
        page.goto(url)
        click("#songOpen")
        click("#mxPdf")
        click("#pdfProof")
        page.locator("#proofDesk").wait_for()
    def update(button):
        with page.expect_response(lambda r:r.url.endswith("/corrections")) as request:
            click("#pf"+button)
        assert request.value.ok,request.value.text()[:200]
        page.wait_for_selector("#proofDesk:not([aria-busy])")
    open_score()
    page.set_input_files("#pfFile",{"name":"other.pdf","mimeType":"application/pdf","buffer":b"%PDF-other"})
    page.wait_for_function("document.getElementById('pfStatus').textContent.includes('異なるPDF')")
    page.set_input_files("#pfFile",str(pdf))
    page.locator("#pfPaper").wait_for()
    page.select_option("#pfList","361")
    page.locator(".pfDot[aria-current]").wait_for()
    assert page.locator(".pfDot[aria-current]").get_attribute("data-id")=="361"
    print(page.inner_text("#pfCount"),page.inner_text("#pfEvidence"),flush=True)
    if "--capture" in sys.argv:
        page.screenshot(path=str(ROOT/"tmp/proof.png"))
    click("#pfPlus")
    click("#pfMinus")
    click("#pfPageNext")
    page.locator("#pfPaper").wait_for()
    page.select_option("#pfFilter","all")
    page.select_option("#pfList","4")
    page.locator("#pfPaper").wait_for()
    page.locator('.pfDot[data-id="4"]').click()
    page.check("#pfTie")
    update("Apply")
    assert "1,642" in page.inner_text("#pfCount")
    update("Undo")
    assert "1,643" in page.inner_text("#pfCount")
    page.select_option("#pfBarJump","27")
    page.locator("#pfPaper").wait_for()
    page.select_option("#pfFilter","missing")
    page.select_option("#pfList","361")
    page.locator("#pfPaper").wait_for()
    page.fill("#pfStart","4")
    click("#pfApply")
    assert "小節" in page.inner_text("#pfStatus")
    click("#pfUseXML")
    assert page.input_value("#pfStart")=="5/2"
    assert page.input_value("#pfVoice")=="1.5"
    update("Apply")
    assert "75" in page.inner_text("#pfConfirm")
    assert "XMLと一致" in page.inner_text("#pfEvidence")
    click("#pfSound")
    click("#pfPlay")
    assert "27小節" in page.inner_text("#pfStatus")
    click("#pfStop")
    update("Undo")
    assert "76" in page.inner_text("#pfConfirm")
    update("Redo")
    assert "75" in page.inner_text("#pfConfirm")
    update("Delete")
    update("Undo")
    click("#pfAdd")
    vp=page.locator("#pfViewport").bounding_box()
    page.mouse.click(vp["x"]+200,vp["y"]+100)
    page.select_option("#pfPitch","65")
    page.fill("#pfStart","0")
    page.select_option("#pfMeasure","27")
    update("Apply")
    assert "1,645" in page.inner_text("#pfCount")
    update("Undo")
    assert "1,644" in page.inner_text("#pfCount")
    assert not list(root.rglob("*.pdf"))
    open_score()
    assert "75" in page.inner_text("#pfConfirm")
    page.select_option("#pfFilter","edited")
    assert page.input_value("#pfStart")=="5/2"
    assert page.is_disabled("#pfDraft")
    page.check("#pfAgree")
    click("#pfDraft")
    page.locator("#mxPanel").wait_for()
    click("#mxApply")
    page.locator("#mxPanel").wait_for(state="hidden")
    assert page.evaluate("()=>song.notes.length")==1644
    assert page.evaluate("()=>song.notes.find(n=>n[6].pdfRow===361)[0]")==26*48+30
    assert original==(folder/"draft.json").read_bytes()
    assert not errors,errors
    print("原譜・編集・試聴・履歴・下書き登録 OK",flush=True)


if __name__=="__main__":
    pdf=Path(sys.argv[1]).resolve()
    digest=hashlib.sha256(pdf.read_bytes()).hexdigest()
    source=next(analysis.DATA/m["id"] for m in analysis.history() if m["sha256"]==digest
                and m.get("summary",{}).get("placed")==1643 and (analysis.DATA/m["id"]/"comparison.json").exists()
                and not (analysis.DATA/m["id"]/"corrections.json").exists())
    run(source,exercise)
