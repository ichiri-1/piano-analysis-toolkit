  async function loadFile(f) {
    if (!f || ui("Drop").disabled) return;
    ui("Notice").textContent = "解析しています…";
    ui("Drop").disabled = true;
    try {
      check(f.size < 36e6, "36 MB 未満のファイルを指定してください。");
      let ext = f.name.split(".").pop().toLowerCase(), title = f.name.replace(/\.[^.]+$/, "").replace(/^ヨルシカ\s*-\s*/, "").replace(/\s*\(\d+\)$/, "");
      if (ext === "pdf") return showPdf(f);
      let d;
      if (ext === "omr") error("OMR は認識作業の保存形式です。Audiveris の「エクスポート」で作成した .mxl を選んでください。");
      if (ext === "json") {
        d = JSON.parse(await f.text());
        check(d.notes && d.chords, "1 曲分の MX61 楽曲 JSON を選んでください。照合レポートの場合は Check v2 で「下書き」を保存してください。");
      } else {
        const bytes = new Uint8Array(await f.arrayBuffer());
        check(["midi", "mid", "mxl", "musicxml", "xml"].includes(ext), "楽譜の形式を確認してください。");
        d = /^mid/.test(ext) ? readMID(bytes, title) : readXML(bytes, title);
        const ref = [defaultSong,...baseList].find((x) => title.startsWith(x.title) && Math.abs(x.bars - d.bars) <= 1);
        if (ref) {
          d.review.reference = ref.title;
          const source = matched(d);
          for (const [t, ch] of d.chords) {
            const a = source.chords.findLast((z) => z[0] <= t)?.[1];
            if (a && pitchOf(a) !== pitchOf(ch)) warn(d, t, "参照版とルートが異なります");
          }
        }
        if (ref && d.review.needsBpm) {
          d.bpm = ref.bpm;
          delete d.review.needsBpm;
          d.review.info[0] = "同名の内蔵曲から BPM " + d.bpm + " を仮設定。";
          if (d.bars !== ref.bars) d.review.info.push("内蔵版と小節数が異なります（内蔵 " + ref.bars + "／取込 " + d.bars + "）。");
        }
        if (/\.mvt\d+$/i.test(title)) d.review.info.push("分冊ファイル。末尾の別記譜か確認してください。");
      }
      ui("Notice").textContent = "";
      if (importer.open) { pendingSource=ext==="json"?null:f; openEditor(d);pendingSource=null; }
    } catch (e) {
      ui("Notice").textContent = "読み込みを中止しました。 " + (e.message || String(e));
    } finally {
      ui("Drop").disabled = false;
    }
  }
