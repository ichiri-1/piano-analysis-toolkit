  function openEditor(src, id = null, at = 0, resuming = false) {
    if (!ready) return;
    if (!resuming && draft && !confirm("保存中の下書きを置き換えますか？ 登録済みの曲は残ります。")) return;
    const prepared = prepare(src);
    if (src.review?.unplaced) check(Array.isArray(src.review.unplaced) && src.review.unplaced.every((z) => Array.isArray(z) && z.length === 5 && z.every(Number.isFinite)), "未配置音の形式を確認してください。");
    let d = structuredClone(src);
    if (d.notes.length !== prepared.notes.length) d.notes = prepared.notes;
    if (!d.review || typeof d.review.flags !== "object" || !d.review.flags || !d.review.done || typeof d.review.done !== "object" || !Array.isArray(d.review.info)) {
      d.review = { flags: {}, done: {}, info: [] };
      for (const x of d.analysis || []) if (x.confidence < 0.7) warn(d, x.tick, "解析の確信度が低い箇所");
      for (const [m] of d.keys.slice(1)) warn(d, (m - 1) * 48, "転調位置を確認");
      if (rawSong === src) {
        for (const issue of issues) if (d.chords.some((x) => x[0] === issue.t)) warn(d, issue.t, issue.msg);
      }
      if (d.help?.includes("自動推定") || d.title.includes("下書き")) {
        for (let i = 0; i < d.chords.length; i++) {
          const [t, ch] = d.chords[i], r = infer(d.notes, t, endAt(d, i), pitchOf(keyAt(d, t)));
          if (r.uncertain || pitchOf(ch) !== pitchOf(r.candidates[0])) warn(d, t, "下書きとコード候補を比較");
        }
      }
    }
    if (playing) play();
    if (waiting) endWait("");
    if (!id && !resuming) {
      const names = new Set([defaultSong, ...baseList, ...library.map((r) => r.song)].map((x) => x.title));
      const base = d.title.slice(0, 69);
      for (let n = 1; names.has(d.title); n++) d.title = base + "（編集版" + (n === 1 ? "" : n) + "）";
    }
    incomingSource = resuming ? null : pendingSource; pendingSource = null;
    o = d;
    draftId = id;
    idxEdit = Math.max(0, o.chords.findLastIndex((x) => x[0] <= at));
    filter = false;
    undo = [];
    importer.close();
    dlg.close();
    ui("Error").textContent = "";
    panel.showModal();
    ui("Voices").replaceChildren(new Option("右手の最高音を優先", ""));
    for (const voice of new Set(o.notes.map((r) => r[6]?.voice).filter(Boolean))) ui("Voices").add(new Option("声部 " + voice, voice));
    ui("Detail").scrollTop = 0;
    update(true);
  }
  function exitEdit() {
    stopPreview();
    panel.close();
    refresh();
    dlg.showModal();
  }
  function refresh() {
    actions.replaceChildren(btn("mxAdd", "＋ 曲を追加", () => {
      dlg.close();
      ui("Notice").textContent = "";
      importer.showModal();
    }), btn("mxEdit", "現在の曲を編集", () => openEditor(rawSong, library.find((x) => x.song === rawSong)?.id, pos)), btn("mxExport", "全曲入り HTML", exportApp));
    ui("Add").className = "mxPrimary";
    actions.append(pdfButton());
    if (draft) actions.append(btn("mxResume", "下書きを再開", () => openEditor(draft.song, draft.id, draft.tick, true)));
    extras.replaceChildren();
    for (const r of library) {
      const wrap = mk("div", ""), b = btn("", "", () => {
        install(r.song);
        activeId = r.id;
      });
      b.textContent = r.song.title + "　·　" + r.song.bars + " 小節";
      if (r.song === rawSong) b.className = "here";
      wrap.append(b, btn("", "編集", () => openEditor(r.song, r.id)), btn("", "削除", () => {
        if (!confirm("「" + r.song.title + "」を追加曲から削除しますか？")) return;
        if (r.song === rawSong) install(null);
        library = library.filter((x) => x.id !== r.id);
        if (draft?.id === r.id) draft.id = null;
        persist();
        refresh();
      }));
      extras.append(wrap);
    }
  }
  for (const item of versionData) {
    const v = item.song;
    if (!v.sheets) v.sheets = baseList[item.index].sheets;
    const old = $("piece" + (item.index + 1));
    old.querySelector("span").append("　／　初期版");
  }
  var vs = mk("details", "mxVS");
  var summary = mk("summary", "", "照合版 3 件　·　添付の修正版を開く");
  vs.append(summary);
  vs.style.margin = "8px 0 12px";
  summary.style.cssText = "cursor:pointer;color:#acd6e7;margin-bottom:8px";
  for (const item of versionData) {
    const b = btn("mxVer" + item.index, item.label, () => install(item.song));
    b.title = item.song.help;
    b.style.margin = "0 6px 6px 0";
    vs.append(b);
  }
  if(versionData.length) $("songShelf").before(vs);
  dlg.addEventListener("toggle", () => {
    if (dlg.open && ready) {
      refresh();
      const ver = versionData.find((v) => v.song === rawSong);
      vs.open = !!ver;
      for (const v of versionData) ui("Ver" + v.index).style.borderColor = v === ver ? "#85e6d2" : "";
      for (let i = 0; i < 5; i++) $("piece" + i).classList.toggle("here", i === 0 ? rawSong === defaultSong : !ver && rawSong.title === baseList[i - 1].title && !library.some((x) => x.song === rawSong));
    }
  });
