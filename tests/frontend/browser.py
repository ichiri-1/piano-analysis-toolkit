"""Run against a local Studio, using a disposable browser profile and synthetic MIDI."""
import argparse
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/"
ROOT = Path(__file__).resolve().parents[2]


def exercise(page, folder, upload):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(7000)
    page.add_init_script("""
      const testInput = {name:"MX61-1",id:"test",state:"connected",open:async()=>{},close:async()=>{}};
      navigator.requestMIDIAccess = async()=>({inputs:new Map([["test",testInput]])});
    """)
    page.goto(URL)
    click = page.click
    js = page.evaluate
    assert js("()=>[song.bars,stageTitles.length]") == [250,7]
    for i in range(5):
        click("#songOpen")
        click("#piece" + str(i))
        assert js("()=>data.length > 0 && song.notes.length > 2000")
        print(page.title(), flush=True)
    for i in range(1,7):
        click("#stageButton")
        click("#stage" + str(i))
        assert js("()=>stage") == i and js("()=>data.length") > 0
    click("#start")
    page.wait_for_function("playing && pos>0")
    click("#start")
    assert not js("()=>playing")
    page.select_option("#key",value="0")
    assert js("()=>offset()") == 0
    click("#connectMidi")
    page.wait_for_function("waiting && targets.length>0")
    moved = js("""()=>{
      const previous=pos, notes=targets.slice();
      for (const n of notes) port.onmidimessage({data:[144,n,80]});
      for (const n of notes) port.onmidimessage({data:[128,n,0]});
      return pos>previous && down.size===0;
    }""")
    assert moved
    click("#recBtn")
    click("#recordNow")
    js("()=>port.onmidimessage({data:[144,60,80]})")
    page.wait_for_timeout(300)
    js("()=>port.onmidimessage({data:[128,60,0]})")
    click("#recBtn")
    with page.expect_download() as dl:
        click("#midiOut")
    assert dl.value.path().read_bytes()[:4] == b"MThd"
    click("#exitReview")
    click("#connectMidi")
    print("6 stages, playback, transposition, synthetic MIDI, recording and MIDI export OK", flush=True)
    click("#songOpen")
    click("#mxPdf")
    if upload:
        page.set_input_files("#pdfFile", upload)
    page.locator("#pdfDraft").wait_for(timeout=120000)
    spring = "春泥棒" in page.inner_text("#pdfResult h3")
    if spring:
        text = page.text_content("#pdfResult")
        assert "オクターブ記号　3 件" in text and "未配置 10 件" in text
        assert text.count("1オクターブ上") == 3 and "undefined" not in text
    if page.locator("#pdfAgree").count():
        assert page.is_disabled("#pdfDraft")
        page.locator("#pdfAgree").check()
    auto_bpm = page.locator("#pdfTempo:checked").count()
    click("#pdfDraft")
    page.locator("#mxPanel").wait_for()
    if auto_bpm:
        assert page.input_value("#mxBPM") == "125" if spring else bool(page.input_value("#mxBPM"))
    else:
        click("#mxApply")
        assert "BPM" in page.inner_text("#mxError")
        page.fill("#mxBPM","125" if spring else "110")
        page.locator("#mxBPM").blur()
    click("#mxApply")
    page.locator("#mxPanel").wait_for(state="hidden")
    title, count = js("()=>[song.title,song.notes.length]")
    assert "PDF下書き" in title
    if spring:
        assert count == 3696
    if js("()=>song.shortBarTicks===36"):
        assert js("""()=>{
          const a=(song.shortBar-1)*48, start=realTick(a)
          const legacy={shortBar:2,pickup:12}
          return realTick(a+48)===start+36 && gridTick(start+35)===a+35 &&
            gridTick(start+36)===a+48 && realTick(a+96)===start+84 &&
            realTick(96,legacy)===60 && gridTick(60,legacy)===96 &&
            song.notes.every(([t])=>!inBarGap(song,t))
        }""")
        with page.expect_download() as midi:
            js("()=>exportMidi()")
        binary = midi.value.path().read_bytes()
        assert bytes.fromhex("ff580403021808") in binary
        assert binary.count(bytes.fromhex("ff580404021808")) >= 2
        print("3-beat timing, legacy 2-beat timing and MIDI signatures OK", flush=True)
    assert count == page.request.get(URL+"api/analyses").json()[0]["summary"]["placed"]
    page.wait_for_function("document.getElementById('mxState').textContent.includes('保存済み')")
    page.reload()
    click("#songOpen")
    page.locator("#mxExtras button").first.wait_for()
    assert title in page.inner_text("#mxExtras")
    with page.expect_download() as dl:
        click("#mxExport")
    target = folder / "export.html"
    dl.value.save_as(target)
    page.goto(target.as_uri())
    click("#songOpen")
    assert title in page.inner_text("#mxExtras")
    click("#mxPdf")
    assert "start.bat" in page.inner_text("#pdfMessage")
    click("#pdfBack")
    page.locator("#mxExtras button").first.click()
    assert js("()=>song.notes.length") == count
    print("PDF, IndexedDB, offline HTML OK", title, count, flush=True)
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", help="Optional new PDF. Otherwise reopen the most recent convertible result.")
    args = parser.parse_args()
    with sync_playwright() as pw, tempfile.TemporaryDirectory(dir=ROOT/"tmp") as temp:
        browser = pw.chromium.launch(channel="chrome",headless=True)
        try:
            exercise(browser.new_page(viewport={"width":1440,"height":900}),Path(temp),args.pdf)
        finally:
            browser.close()
