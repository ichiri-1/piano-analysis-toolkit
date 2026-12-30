"""第4段階の保存結果を隔離し、修正候補、演奏記号、試聴とMIDIを確認する。"""
from pathlib import Path
import shutil
import sys
from compare_browser import run
from backend.api import analysis
from backend.services import proof
from backend.services.storage import load,save


def exercise(chrome,url,root):
    job=analysis.history()[0]["id"]
    folder=root/"data"/job
    original=(folder/"draft.json").read_bytes()
    prior=root/"data"/("a"*32)
    shutil.copytree(folder,prior)
    save(prior/"metadata.json",dict(load(prior/"metadata.json"),id=prior.name,created="2000-01-01"))
    item=next(r for r in proof.score(prior)["rows"] if r["row"]==361)
    fields={k:item[k] for k in ("page","measure","pitch","start","length","hand","x","y")}
    fields.update(voice="",pitch=item["pitch"]+1)
    proof.apply(prior,proof.Action(op="set",row=361,note=proof.Note(**fields),version=0))
    page=chrome.new_page(viewport={"width":1024,"height":800})
    page.set_default_timeout(12000)
    errors=[]
    page.on("pageerror",lambda e:(errors.append(str(e)),print(e,flush=True)))
    page.goto(url)
    click=page.click
    click("#songOpen")
    click("#mxPdf")
    click("#pdfFeedback summary")
    click("#pdfFeedback li button")
    click("#pfUseProposal")
    assert int(page.input_value("#pfPitch"))==fields["pitch"]
    assert not (folder/"corrections.json").exists()
    page.once("dialog",lambda d:d.accept())
    click("#pfClose")
    click("#pdfExpression>summary")
    for k in ("accent","staccato","tenuto","arp","dynamic","slur","crescendo","diminuendo","fermata"):
        page.check("#pdfMark-"+k)
    click("#pdfExpression>details:last-child>summary")
    for kind in ["rit","pedal"]:
        page.locator(".markForm select").first.select_option(kind)
        click(".markForm button")
    assert "185 件選択" in page.inner_text("#pdfExpression>summary")
    click("#pdfProof")
    click("#pfPlay")
    assert "試聴" in page.inner_text("#pfStatus"),page.inner_text("#pfStatus")
    click("#pfDraft")
    page.locator("#mxPanel").wait_for()
    click("#mxPlay")
    click("#mxApply")
    page.locator("#mxPanel").wait_for(state="hidden")
    result=page.evaluate("""()=>{
        const source=JSON.stringify(data),v=expressNotes(data,song);
        const clock=expressionClock(song);
        const round=[1.5,20,240,3070].every(t=>Math.abs(clock.grid(clock.at(t))-t)<1e-7);
        return [song.notes.length,song.scoreExpression.length,song.pedal.length,
            clock.at(END)>END,round,v.some((n,i)=>n[4]!==data[i][4]),source===JSON.stringify(data)]
    }""")
    assert result==[1637,185,2,True,True,True,True],result
    click("#start")
    page.wait_for_timeout(900)
    assert page.evaluate("pos>0 && activeClock?.changes.length>1")
    click("#start")
    with page.expect_download() as dl:
        page.evaluate("()=>exportMidi()")
    binary=dl.value.path().read_bytes()
    assert binary.startswith(b"MThd") and binary.count(bytes([255,81,3]))>2
    assert bytes([176,64,127]) in binary and bytes([177,64,0]) in binary
    assert original==(folder/"draft.json").read_bytes()
    assert not errors,errors
    print("修正候補・演奏記号・原譜試聴・下書き・練習・MIDI OK",flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]).resolve(),exercise)
