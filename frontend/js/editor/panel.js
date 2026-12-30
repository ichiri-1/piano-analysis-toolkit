  function saveDraft() {
    draft = { id: draftId, tick: o.chords[idxEdit][0], song: o };
    persist();
  }
  function change(fn) {
    let old = { ...o };
    delete old.sheets;
    let snap = { o: structuredClone(old), idx: idxEdit };
    try {
      ui("Error").textContent = "";
      fn();
      if (o.white && (o.keys.length !== snap.o.keys.length || JSON.stringify(o.keys) !== JSON.stringify(snap.o.keys) || o.notes.length !== snap.o.notes.length || o.notes.some((r, i) => r.slice(0, 4).some((v, j) => j!==1 && v !== snap.o.notes[i][j])))) {
        delete o.white;
        o.review.info.push("編集版では音符・調の変更に伴い専用の白鍵配置を解除。元の内蔵版には残っています。");
      }
      prepare(o);
      undo.push(snap);
      if (undo.length > 24) undo.shift();
      update(true);
    } catch (e) {
      o = { ...snap.o, sheets: o.sheets };
      idxEdit = snap.idx;
      update();
      ui("Error").textContent = e.message || String(e);
    }
  }
  click("Undo", () => {
    const state = undo.pop();
    if (state) {
      o = { ...state.o, sheets: o.sheets };
      idxEdit = state.idx;
      ui("Error").textContent = "";
      update(true);
    }
  });
  click("Close", exitEdit);
  panel.oncancel = (e) => {
    e.preventDefault();
    exitEdit();
  };
  click("Apply", () => {
    check(!o.review.needsBpm, "BPM を入力してください。");
    const prepared=prepare(o);
    if(o.review.pdfAnalysisId){
      const s=finalPerformanceCheck(prepared).summary;
      o.review.finalCheck=s;
      if(s.midiDiff) o.review.info.push("登録時にMIDI差分 "+s.midiDiff+" 件。最終検証で確認してください。");
    }
    let item = library.find((x) => x.id === draftId);
    let conflict = library.find((x) => x.song.title === o.title && x !== item);
    check(!conflict, "同名の追加曲があります。曲名を変更してください。");
    stopPreview();
    install(o);
    if (item) item.song = o;
    else library.unshift({ id: idNew(), song: o });
    draft = null;
    persist();
    refresh();
    panel.close();
    if (o.chords[idxEdit][0]) setpos(o.chords[idxEdit][0]);
  });
  function causes() {
    flags = o.chords.map(() => []);
    for (const [at, values] of Object.entries(o.review.flags)) {
      let i = o.chords.findLastIndex((x) => x[0] <= Number(at));
      if (i >= 0 && Array.isArray(values)) flags[i].push(...values);
    }
  }
  var pending = (i) => flags[i]?.length && !o.review.done[o.chords[i][0]];
  var urgent = (i) => pending(i) && flags[i].some((s) => /タイ|音価|重複|小節|調号|転調|オクターブ|未配置|範囲|反復|音域/.test(s));
  var matchesFilter = (i) => filter === 2 ? urgent(i) : pending(i);
  var where = (t) => bar(t) + " · " + (1 + t % 48 / 12).toFixed(2).replace(/\.?0+$/, "");
  function select(i) {
    if (i < 0 || i >= o.chords.length) return;
    idxEdit = i;
    ui("Error").textContent = "";
    if (filter && !matchesFilter(i)) filter = false;
    if (draft) draft.tick = o.chords[i][0];
    update();
  }
  function update(save = false) {
    stopPreview();
    if (save) saveDraft();
    causes();
    let all = o.chords.map((_, i) => i), todo = all.filter(pending);
    let priority = todo.filter(urgent);
    if (!todo.length || !matchesFilter(idxEdit)) filter = false;
    ui("Undo").disabled = !undo.length;
    ui("Title").value = o.title;
    ui("BPM").value = o.review.needsBpm ? "" : o.bpm;
    ui("BPM").placeholder = "必須";
    ui("Info").textContent = o.review.info.join("　");
    ui("FinalCheck").hidden=!o.review.pdfAnalysisId;
    if(o.review.pdfAnalysisId&&save){
      const s=finalPerformanceCheck(o).summary;
      ui("FinalCheck").textContent="最終検証　要確認 "+s.warnings+" ／ MIDI差分 "+s.midiDiff;
    }
    ui("Bar").max = o.bars;
    ui("All").textContent = "全 " + all.length;
    ui("Flag").textContent = "要確認 " + todo.length;
    ui("All").classList.toggle("on", !filter);
    ui("Flag").classList.toggle("on", filter === true);
    ui("Urgent").classList.toggle("on", filter === 2);
    ui("Urgent").disabled = !priority.length;
    ui("Urgent").textContent = "優先 " + priority.length;
    ui("Flag").disabled = !todo.length;
    ui("Footnote").textContent = "残り " + todo.length + " 区間　·　未確認でも登録できます";
    ui("Apply").textContent = draftId ? "更新して練習 →" : "曲に追加して練習 →";
    const list = ui("List"), frag = document.createDocumentFragment();
    let selected;
    for (const i of filter === 2 ? priority : filter ? todo : all) {
      let [t2, ch2] = o.chords[i], b = btn("", "", () => select(i));
      b.append(mk("small", "", where(t2)), mk("b", "", ch2), mk("em", "", o.review.done[t2] ? "✓" : urgent(i) ? "！" : pending(i) ? "◆" : ""));
      if (i === idxEdit) {
        selected = b;
        b.className = "here";
      }
      frag.append(b);
    }
    list.replaceChildren(frag);
    if (selected) {
      let a = selected.getBoundingClientRect(), v = list.getBoundingClientRect();
      if (a.top < v.top || a.bottom > v.bottom) list.scrollTop += a.top - v.top - v.height / 3;
      if (a.left < v.left || a.right > v.right) list.scrollLeft += a.left - v.left - v.width / 3;
    }
    ui("Prev").disabled = nextIndex(-1) < 0;
    ui("Next").disabled = nextIndex(1) < 0;
    const [t, ch] = o.chords[idxEdit], end = endAt(o, idxEdit), m = bar(t), key = keyAt(o, t), r = infer(o.notes, t, end, pitchOf(key));
    ui("Bar").value = m;
    const candidate = o.review.suggestions?.[t];
    ui("AIResult").hidden = !candidate || candidate.before !== ch;
    if (!ui("AIResult").hidden) {
      ui("AIResult").replaceChildren(mk("small", "", "提案　" + candidate.reason), btn("", candidate.after + " を採用", () => editChord(candidate.after)));
    }
    ui("Position").textContent = "第 " + m + " 小節　" + where(t).split(" · ")[1] + " 拍目";
    ui("Count").textContent = idxEdit + 1 + " / " + all.length + " 区間";
    ui("Status").textContent = (o.review.done[t] ? "✓ 確認済み　" : pending(idxEdit) ? "◆ " : "") + ([...new Set(flags[idxEdit])].join("　") || "自動点検の指摘なし");
    ui("Status").classList.toggle("ok", !pending(idxEdit));
    ui("Chord").value = ch;
    ui("Key").replaceChildren(...pc.map((k, i) => new Option(k, k, false, i === pitchOf(key))));
    ui("Beat").replaceChildren();
    for (let at = t + 1; at < end; at++) if (!inBarGap(o, at) && (at % 6 === 0 || at % 4 === 0)) ui("Beat").add(new Option(where(at), at));
    if (ui("Beat").options.length) ui("Beat").value = Array.from(ui("Beat").options).sort((a, b) => Math.abs(+a.value - (t + end) / 2) - Math.abs(+b.value - (t + end) / 2))[0].value;
    ui("Split").disabled = !ui("Beat").options.length;
    ui("Join").disabled = !idxEdit || o.keys.some((x) => (x[0] - 1) * 48 === t);
    ui("Picks").replaceChildren("候補", ...r.candidates.map((s) => btn("", s, () => editChord(s))), mk("small", "", r.low === 999 ? "休符" : "低音 " + pitchName(r.low)));
    const group = o.groups?.find(([a, b]) => a <= t && t < b);
    ui("Pattern").textContent = "進行のまとまり　" + (group ? group[2] + "　" + (group[0] % 48 === 0 && group[1] % 48 === 0 ? bar(group[0]) + "〜" + bar(group[1] - 1) + " 小節" : where(group[0]) + " から " + where(group[1]) + " の直前まで") : o.groups ? "未設定" : "練習時に自動判定");
    ui("Group").value = group?.[2] || "";
    ui("Ungroup").disabled = !group;
    ui("End").replaceChildren();
    for (let i = idxEdit; i < Math.min(idxEdit + 32, all.length); i++) ui("End").add(new Option(where(o.chords[i][0]) + "  " + o.chords[i][1] + " まで", endAt(o, i)));
    ui("End").selectedIndex = Math.min(3, ui("End").options.length - 1);
    if (group) ui("End").value = group[1];
    referenceBar();
    const sheet = (o.sheets || matched(o)?.sheets)?.find((x) => x[1].some((y) => y[0] === m));
    ui("Sheet").hidden = !sheet;
    if (sheet) ui("Img").src = "data:image/png;base64," + sheet[2];
    drawNotes(t, end);
  }
  function nextIndex(dir, review = filter) {
    for (let i = idxEdit + dir; i >= 0 && i < o.chords.length; i += dir) if (!review || matchesFilter(i)) return i;
    return -1;
  }
  click("Next", () => select(nextIndex(1)));
  click("Prev", () => select(nextIndex(-1)));
  click("Urgent", () => {
    filter = 2;
    select(urgent(idxEdit) ? idxEdit : flags.findIndex((x, i) => urgent(i)));
  });
  click("All", () => {
    filter = false;
    update();
  });
  click("Flag", () => {
    filter = true;
    select(pending(idxEdit) ? idxEdit : flags.findIndex((x, i) => pending(i)));
  });
  click("Go", () => {
    let t = (clamp(Math.round(+ui("Bar").value), 1, o.bars) - 1) * 48;
    select(Math.max(0, o.chords.findLastIndex((x) => x[0] <= t)));
  });
  ui("Bar").onkeydown = (e) => {
    if (e.key === "Enter") ui("Go").click();
  };
  click("Done", () => change(() => {
    o.review.done[o.chords[idxEdit][0]] = true;
    let i = nextIndex(1, true);
    if (i < 0) i = flags.findIndex((x, i2) => matchesFilter(i2));
    if (i < 0 && filter === 2) {
      filter = true;
      i = flags.findIndex((x, i2) => pending(i2));
    }
    if (i < 0) i = nextIndex(1, false);
    if (i >= 0) idxEdit = i;
  }));
  var currentTick = () => o.chords[idxEdit][0];
  function invalidate(t = currentTick()) {
    delete o.review.done[t];
    if (o.analysis) o.analysis = o.analysis.filter((x) => x.tick !== t);
  }
  function regroup(t = currentTick()) {
    if (o.groups) {
      const keep = o.groups.filter(([a, b]) => !(a <= t && t < b));
      o.groups = keep.concat(autoGroups(o).filter(([a, b]) => a <= t && t < b && !keep.some(([c, d]) => a < d && b > c))).sort(asc);
    }
  }
  function editChord(s) {
    change(() => {
      s = s.trim();
      check(/^[A-G][#b♯♭]?(?:(?:maj|m|dim|aug|ø|sus|add|[0-9#b♭♯]){0,16})(?:\/[A-G][#b♯♭]?)?$/.test(s), "コード名を確認してください（例 Cmaj7、F#m7、G/B）。");
      o.chords[idxEdit][1] = s;
      invalidate();
      regroup();
    });
  }
  ui("Chord").onchange = (e) => editChord(e.target.value);
  ui("Title").onchange = (e) => change(() => {
    o.title = e.target.value.trim();
  });
  ui("BPM").onchange = (e) => change(() => {
    const bpm = +e.target.value;
    check(Number.isInteger(bpm) && bpm >= 20 && bpm <= 400, "BPM は 20〜400 の整数で入力してください。");
    o.bpm = bpm;
    delete o.review.needsBpm;
    o.review.info = o.review.info.filter((x) => !x.includes("BPM"));
  });
  ui("Key").onchange = (e) => change(() => {
    let a = (bar(currentTick()) - 1) * 48, now = currentTick();
    if (!o.chords.some((x) => x[0] === a)) {
      const prev = o.chords.findLastIndex((x) => x[0] < a);
      o.chords.splice(prev + 1, 0, [a, o.chords[prev][1]]);
      idxEdit++;
    }
    o.keys = o.keys.filter((x) => x[0] !== bar(a));
    o.keys.push([bar(a), e.target.value]);
    o.keys.sort(asc);
    o.keys = o.keys.filter((x, i, v) => !i || pitchOf(v[i - 1][1]) !== pitchOf(x[1]));
    const end = (o.keys.find((x) => x[0] > bar(a))?.[0] - 1) * 48 || o.bars * 48;
    for (let [t] of o.chords) if (t >= a && t < end) invalidate(t);
    if (o.groups) {
      o.groups = o.groups.filter(([s, b]) => b <= a || s >= end).concat(autoGroups(o).filter(([s, b]) => s >= a && b <= end)).sort(asc);
    }
    warn(o, a, "調の変更を確認");
  });
  click("Split", () => change(() => {
    let at = +ui("Beat").value;
    invalidate();
    o.chords.splice(idxEdit + 1, 0, [at, o.chords[idxEdit][1]]);
    idxEdit++;
    warn(o, at, "分割したコードを確認");
    regroup();
  }));
  click("Join", () => change(() => {
    const t = currentTick();
    invalidate();
    o.chords.splice(idxEdit--, 1);
    invalidate();
    if (o.groups) o.groups = o.groups.filter(([a, b]) => a !== t && b !== t);
    regroup();
  }));
  click("Make", () => change(() => {
    const a = currentTick(), b = +ui("End").value, v = ui("Group").value.trim();
    check(v, "進行名を入力してください。");
    o.groups = (o.groups || autoGroups(o)).filter(([s, e]) => s >= b || e <= a).concat([[a, b, v]]).sort(asc);
  }));
  click("Ungroup", () => change(() => {
    o.groups = o.groups.filter(([a, b]) => currentTick() < a || currentTick() >= b);
  }));
  click("VoiceGo", () => change(() => {
    melody(o, ui("Voices").value);
    o.review.done = {};
  }));
