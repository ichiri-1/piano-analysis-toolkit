// Kept inside the editor scope to reuse its validation and draft lifecycle.
const pdfApi = "/api/analyses";
const pdfStates = {queued:"待機中", running:"解析中", complete:"解析済み", failed:"失敗"};
const pdfDialog = document.createElement("dialog");
pdfDialog.id = "pdfAnalysis";
pdfDialog.setAttribute("aria-labelledby", "pdfTitle");
pdfDialog.innerHTML = `
  <header><div><h2 id="pdfTitle">PDF楽譜解析</h2><small>ピアノ譜から練習用の下書きを作成</small></div>
    <button type="button" id="pdfBack">戻る</button></header>
  <div id="pdfLocal">
    <div class="pdfToolbar">
      <button type="button" id="pdfChoose">＋ PDFを選択</button>
      <input id="pdfFile" type="file" accept=".pdf,application/pdf" hidden>
      <select id="pdfHistory" aria-label="解析履歴"></select>
    </div>
    <label id="pdfAutoLabel"><input type="checkbox" id="pdfAuto"> 次のPDF解析時にAudiverisでMXLを生成して比較する（数分）</label>
    <p>36 MB 未満のベクトルPDFに対応。解析はこのPC内で行い、結果だけを保存します。</p>
    <div id="pdfResult"></div>
  </div>
  <p id="pdfMessage" role="status"></p>
`;
document.body.append(pdfDialog);
const pdfEl = name => document.getElementById("pdf" + name);
let pdfSource=null, pdfTimer, pdfView = 0, pdfBusy = false;

function pdfButton() {
  return btn("mxPdf", "PDF楽譜解析", () => showPdf());
}

function pdfMessage(message) {
  pdfEl("Message").textContent = message;
}

async function pdfRequest(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw Error(error.detail || "解析結果を読み込めません。");
  }
  return response.json();
}

function closePdf() {
  pdfSource=null;
  ++pdfView;
  pdfBusy = false;
  clearTimeout(pdfTimer);
  pdfDialog.close();
  dlg.showModal();
}
pdfEl("Back").onclick = closePdf;
pdfDialog.oncancel = ev => { ev.preventDefault(); closePdf(); };
pdfEl("Choose").onclick = () => pdfEl("File").click();
pdfEl("File").onchange = ev => {
  const file = ev.target.files[0];
  ev.target.value = "";
  if (file) showPdf(file);
};
pdfEl("History").onchange = ev => showPdf(null, ev.target.value);

async function showPdf(file, selected) {
  if (pdfBusy && pdfDialog.open) return;
  if (importer.open) importer.close();
  if (dlg.open) dlg.close();
  if (!pdfDialog.open) pdfDialog.showModal();
  if (location.protocol === "file:") {
    pdfEl("Local").hidden = true;
    pdfMessage("PDF解析を使うには、fix_app の start.bat から起動してください。");
    return;
  }
  clearTimeout(pdfTimer);
  const view = ++pdfView;
  pdfEl("Result").replaceChildren();
  pdfMessage(file ? "PDFを受け付けています…" : "履歴を読み込んでいます…");
  pdfBusy = true;
  pdfEl("Choose").disabled = pdfEl("History").disabled = true;
  try {
    if (file) {
      check(file.size < 36e6, "36 MB 未満のPDFを選択してください。");
      const job = await pdfRequest(pdfApi + "?auto=" + pdfEl("Auto").checked + "&name=" + encodeURIComponent(file.name),
        {method:"POST", headers:{"Content-Type":"application/pdf"}, body:file});
      selected = job.id;
      pdfSource={id:job.id,file};
      pdfEl("Auto").checked=false;
    }
    const history = await pdfRequest(pdfApi);
    if (view !== pdfView) return;
    const menu = pdfEl("History");
    menu.replaceChildren();
    for (const item of history) {
      const when = new Date(item.created).toLocaleString("ja-JP");
      menu.add(new Option((item.engine?.endsWith("review-4") ? "【第4段階】" : item.engine?.endsWith("review-2") ? "【第2段階】" : "") + item.name + " ・" + pdfStates[item.status] + "　" + when, item.id));
    }
    if (selected) menu.value = selected;
    if(pdfSource && menu.value!==pdfSource.id) pdfSource=null;
    if (!menu.value) {
      menu.add(new Option("解析履歴はありません", ""));
      pdfMessage("PDFを選択すると、解析結果と未配置の音を確認できます。");
      return;
    }
    const job = await pdfRequest(pdfApi + "/" + menu.value);
    if (view !== pdfView) return;
    pdfMessage("");
    if (job.status === "queued" || job.status === "running") {
      pdfMessage(pdfStates[job.status] + "…　この画面を閉じて練習を続けられます。");
      pdfTimer = setTimeout(() => showPdf(null, job.id), 1600);
    } else {
      displayPdf(job);
    }
  } catch (err) {
    pdfMessage(err.message);
  } finally {
    if (view === pdfView) pdfEl("Choose").disabled = pdfEl("History").disabled = pdfBusy = false;
  }
}

function pdfText(parent, tag, text) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  parent.append(el);
  return el;
}

const pdfTimingLabels = {
  beam_voice:"上下段の声部を再構成", explicit_rest_voice:"符幹と休符で発音位置を復元",
  voice_correction:"付点・声部の補正", cross_beam:"上下段をまたぐ連桁の補正",
  triplet_beam:"連符の補正", dot_review:"付点の所属を確認", stem_conflict:"同じ符幹の発音位置が不一致",
  voice_overlap:"声部内の音が重なる候補", bar_unresolved:"小節内の声部・休符を確認",
  onset_order:"横位置と発音順を確認"
};
const pdfCurveLabels = {
  time_gap:"時間がつながらない", time_unknown:"時刻不明", pitch_unknown:"音高不明",
  pitch_mismatch:"実音が異なる", natural_mismatch:"記譜位置が異なる", octave_boundary:"オクターブ境界",
  ambiguous_endpoints:"始終点が複数", unpaired_endpoints:"始終点未確定",
  system_fragment:"段をまたぐ断片", branch:"接続が分岐", duplicate_endpoint:"重複候補に接続"
};
function describeTiming(r) {
  const edge = r.after ? " ／ 開始 " + (r.before[0] || "未定") + " → " + r.after[0] +
    " 拍、長さ " + r.before[1] + " → " + r.after[1] + " 拍" : "";
  return "p." + r.page + " 第" + r.measure + "小節 " + (r.hand ? "下段" : "上段") +
    " ／ " + pdfTimingLabels[r.kind] + edge;
}
function describeCurve(r) {
  const kind = {tie:"タイ候補", slur:"スラー候補", unresolved:"曲線"}[r.kind];
  return "p." + r.page + " " + (r.measure ? "第" + r.measure + "小節" : "x=" + Math.round(r.x0)) +
    " ／ " + kind + " ／ " + r.flags.split(";").map(f => pdfCurveLabels[f] || f).join("・");
}

function displayPdf(job) {
  const result = pdfEl("Result");
  pdfText(result, "h3", job.name);
  const s = job.summary;
  if (job.error) pdfText(result, "p", job.error).className = "pdfWarning";
  if (s) {
    const metrics = pdfText(result, "dl");
    for (const [label, value] of [["小節",s.measures],["符頭",s.heads],["音高候補",s.assigned],
      ["発音位置候補",s.onsets],["未配置",s.unplaced],["重複候補",s.duplicates]]) {
      if (value == null) continue;
      const group = pdfText(metrics, "div");
      pdfText(group, "dt", label);
      pdfText(group, "dd", value.toLocaleString("ja-JP"));
    }
    if (s.shortBarTicks === 36) pdfText(result, "p", "第" + s.shortBar + "小節は3拍で再生し、次の小節から4拍に戻ります。");
    if (s.corrections != null) {
      pdfText(result, "p", "配置 " + s.placed.toLocaleString("ja-JP") + " 音　／　声部・リズム補正 " +
        s.corrections + " 件　／　共有符頭 " + s.shared_heads + " 組　／　予告調号 " + s.courtesy_marks + " 記号");
      pdfText(result, "p", "タイ候補 " + s.ties + " 件　／　スラー候補 " + s.slurs +
        " 件　／　曲線の要確認 " + s.curve_review + " 件。接続は自動確定しません。");
    }
    if (s.unmatched) pdfText(result, "p", "音符と対応しない臨時記号が " + s.unmatched + " 件あります。");
    if (s.blocked) pdfText(result, "p", "下書きに変換できません。"+s.blocked).className = "pdfWarning";
  }
  if(job.corrections!=null) {
    const entry=pdfText(result,"div");
    entry.id="pdfProofEntry";
    const button=pdfText(entry,"button","原譜で確認・修正");
    button.id="pdfProof";
    const notice=pdfText(entry,"span",job.corrections ? "保存した修正 "+job.corrections+" 件を再開" : "原譜と照合し、未配置の音も編集できます");
    if(job.comparison){
      const verify=pdfText(entry,"button","第5段階　小節検証");
      verify.id="pdfVerify";
      verify.onclick=()=>{job.openAudit=true;button.click();};
    }
    button.onclick=async()=>{
      button.disabled=true;
      try {
        await openProof(job,choices,pdfSource?.id===job.id ? pdfSource.file : null);
      } catch(e) {
        notice.textContent=e.message;
      } finally {button.disabled=false;job.openAudit=false;}
    };
  }
  if (job.interpretation) {
    feedbackPanel(job,result);
    displayComparison(job,result);
  }
  for (const [label, items, describe] of [
    ["オクターブ記号", job.octaves, r => "p." + r.page + " 譜表 " + r.staff + " ／ 小節 " +
      r.measures + " ／ " + (r.shift > 0 ? "1オクターブ上" : "1オクターブ下") + "（" + r.heads + " 音）"],
    ["発音位置・声部の要確認", job.timing?.filter(r => !r.after), describeTiming],
    ["リズムの補正履歴", job.timing?.filter(r => r.after), describeTiming],
    ["タイ・スラーなどの要確認", job.curves, describeCurve],
    ["予告調号の照合", job.courtesy, r => "p." + r.page + " 譜表 " + r.staff + " ／ " +
      (r.alter > 0 ? "♯" : "♭") + " ／ p." + r.next_page + " 第" + r.next_system + "段と一致"],
    ["共有符頭（打鍵を1回に整理）", job.duplicates?.filter(r => r.classification === "shared_head"),
      r => "第" + r.measure + "小節 ／ 開始 " + r.onset + "拍 ／ MIDI " + r.pitch + (r.evidence==="split_lengths"?"　別声部の長い音を保持":r.evidence==="same_glyph_stem"?"　同じ符頭の重ね描き":"")],
    ["未配置の音", job.issues?.slice().sort((a,b) => a.page-b.page || a.measure-b.measure || a.x-b.x), r => "p." + r.page + " ／ 小節 " + (r.measure || "不明") +
      " ／ 譜表 " + r.staff + " ／ x=" + Number(r.x).toFixed(1) + "　" + r.reason],
    ["重複発音の候補", job.duplicates?.filter(r => r.classification !== "shared_head"), r => "第" + r.measure + "小節 ／ 開始 " + r.onset +
      "拍 ／ MIDI " + r.pitch + " ／ 譜表 " + r.staffs + " ／ " +
      ({separate_positions:"異なる位置",different_lengths:"音価が異なる共有候補",ambiguous:"所属未確定"}[r.classification] || r.kind)]
  ]) {
    if (!items?.length) continue;
    const details = pdfText(result, "details");
    const heading=pdfText(details, "summary", label + "　" + items.length + " 件");
    if(label==="未配置の音") heading.id="pdfIssueTitle";
    const list = pdfText(details, "ol");
    for (const row of items) {
      const entry=pdfText(list, "li", describe(row));
      if(row.reason && row.row!=null) entry.dataset.issueRow=row.row;
    }
  }
  const files = pdfText(result, "details");
  pdfText(files, "summary", "解析ファイルを保存（CSV・JSON）");
  const links = pdfText(files, "div");
  for (const name of job.files) {
    const link = pdfText(links, "a", name);
    link.href = pdfApi + "/" + job.id + "/files/" + name;
    link.download = name;
  }
  if (!s || s.blocked) return;
  pdfText(result, "p", "音高・左右の手・コード・主旋律は推定です。タイと重複候補は自動結合しません。");
  const choices=performanceOptions(job,result);
  expressionOptions(job,result);
  const open = pdfText(result, "button", job.corrections ? "手動修正を使わず下書きとして編集" : "下書きとして編集　→");
  open.id = "pdfDraft";
  if (s.unplaced) {
    const label = document.createElement("label");
    const agree = pdfText(label, "input");
    agree.type = "checkbox";
    agree.id="pdfAgree";
    const summary=pdfText(label,"span");
    open.before(label);
    function refreshConsent() {
      const added = choices.grace?.checked ? job.interpretation.grace.length : 0;
      const merged = choices.ties?.checked ? job.comparison.ties.length : 0;
      summary.textContent = " 未配置 " + (s.unplaced-added) + " 件を除き、" + (s.placed+added-merged) + " 音で下書きを開く";
      agree.checked=false;
      agree.disabled = s.unplaced===added;
      label.hidden = agree.disabled;
      open.disabled = !agree.disabled;
      pdfEl("IssueTitle").textContent="未配置の音　"+(s.unplaced-added)+" 件"+(added?"（装飾音の反映後）":"");
      for(const item of result.querySelectorAll("[data-issue-row]")){
        item.hidden = !!added && job.interpretation.grace.some(n=>n[6].pdfRow===Number(item.dataset.issueRow));
      }
    }
    refreshConsent();
    for(const option of [choices.grace,choices.ties,choices.hands]) if(option) option.onchange=refreshConsent;
    agree.onchange = () => {open.disabled = !agree.checked;};
  }
  open.onclick = async () => {
    const view = pdfView;
    open.disabled = true;
    const controls=[...result.querySelectorAll("input[type=checkbox]:enabled")];
    for(const checkbox of controls) checkbox.disabled=true;
    try {
      const params=new URLSearchParams();
      if(job.comparison) params.set("comparison",job.comparison.id);
      for(const k of ["grace","ties","hands"]) if(choices[k]?.checked) params.set(k,"true");
      const partial = await pdfRequest(pdfApi + "/" + job.id + "/draft?"+params);
      if (view !== pdfView) return;
      openPdfDraft(job,partial,choices.bpm?.checked ? choices.speed : null);
    } catch (err) {
      pdfMessage(err.message);
    } finally {
      for(const checkbox of controls) checkbox.disabled=false;
      open.disabled = false;
    }
  };
}

function openPdfDraft(job,partial,bpm,proof=null) {
  const s=job.summary;
  const title = job.name.replace(/\.pdf$/i, "").slice(0, 68) + "（PDF下書き）";
  const draftSong = Object.assign(emptySong(title, partial.bars, 120), partial);
  applyExpression(job,draftSong);
  const review = draftSong.review;
  if(draftSong.scoreExpression?.length) review.info.push("演奏記号 "+draftSong.scoreExpression.length+" 件を反映。練習画面の表情・ペダルで切り替えられます。");
  if(bpm) draftSong.bpm=bpm;
  else review.needsBpm = true;
  const added = new Set(partial.notes.filter(n=>n[6].graceTarget!=null).map(n=>n[6].pdfRow));
  const issues=proof ? proof.missing.map(r=>({measure:r.measure,reason:r.alerts[0]||'配置を確認'})) : job.issues.filter(r=>!added.has(r.row));
  if(job.comparison) {
    review.comparisonId=job.comparison.id;
    review.info.push("比較資料　"+job.comparison.name+" ／ 4項目一致 "+job.comparison.counts.exact+" 音");
    for(const m of job.comparison.measures) if(m.measure && m.grade!=="一致") {
      const fields=Object.keys(m.diff).map(k=>compareLabels[k]);
      warn(draftSong,(m.measure-1)*48,"原譜照合　"+[...fields,...m.alignment,...m.pdfProblems,...m.xmlProblems].join("・"));
    }
  }
  review.info.push("装飾音 "+added.size+" 音 ／ タイ結合 "+(proof?.joined ?? (s.placed+added.size-partial.notes.length))+" 件 ／ 手の変更 "+partial.notes.filter(n=>n[6].beforeHand!=null).length+" 音");
  if (partial.shortBarTicks === 36) {
    review.info.push("第" + partial.shortBar + "小節は3拍の短縮小節です。");
    warn(draftSong, (partial.shortBar - 1) * 48, "短縮小節（3拍）を確認");
  }
  review.pdfAnalysisId = job.id;
  review.omittedCount=issues.length;
  review.attackMap=draftSong.notes.map(([t,d,p,h,,,meta])=>[t,d,p,h,meta.pdfRow,meta.tieRows||[]]);
  review.info.push("PDF解析の下書き。BPM・音高・左右の手・コード・タイを確認してください。");
  review.info.push("未配置 " + issues.length + " 件 ／ 重複候補 " + (proof?.collisions.length ?? s.duplicates) + " 件。元の解析結果は解析履歴に保存済みです。");
  for (const issue of issues) warn(draftSong, (Number(issue.measure || 1)-1)*48, "未配置音：" + issue.reason);
  if (job.octaves?.length) review.info.push("オクターブ記号 " + job.octaves.length + " か所を反映しました。");
  const rowFlags = new Map();
  function annotate(row, message) {
    if (row == null) return;
    if (!rowFlags.has(row)) rowFlags.set(row, new Set());
    rowFlags.get(row).add(message);
  }
  for (const issue of job.timing || []) {
    for (const i of issue.rows) annotate(i, pdfTimingLabels[issue.kind]);
  }
  for (const curve of job.curves || []) {
    for (const i of [curve.source, curve.target]) annotate(i, "タイ・スラーの接続を確認");
  }
  for (const note of draftSong.notes) {
    for (const i of [note[6].pdfRow, note[6].sharedRow, ...(note[6].tieRows||[])]) {
      for (const message of rowFlags.get(i) || []) warn(draftSong, note[0], message);
    }
  }
  const duplicateRows = proof ? new Set(proof.collisions.flat()) : new Set(job.duplicates.filter(r => r.classification !== "shared_head").flatMap(r => r.rows.split(";").map(Number)));
  for (const note of draftSong.notes) if (duplicateRows.has(note[6].pdfRow)) warn(draftSong, note[0], "重複発音の候補");
  if(proof) {
    review.correctionVersion=proof.version;
    if(proof.verification){
      const v=review.verification=proof.verification;
      review.info.push("小節検証　確認済み "+v.checked.length+" ／ 保留・再確認 "+v.hold.length+" ／ 新たな差分 "+v.introduced.length+" 小節");
      for(const m of v.introduced)warn(draftSong,(m-1)*48,"修正後に新しい照合差分");
    }
    review.info.push("原譜での修正 "+proof.count+" 件（保存版 "+proof.version+"）。照合結果は修正前のものです。");
    for(const n of draftSong.notes) {
      if(n[6].manual) warn(draftSong,n[0],"手動修正した音");
      const status=proof.rows.get(n[6].pdfRow);
      if(status?.overlap) warn(draftSong,n[0],status.overlap);
      if(status?.tieSkipped) warn(draftSong,n[0],"タイの結合を保留");
    }
  }
  analyzeSong(draftSong, new Map(), true);
  if (!ready) throw Error("楽曲ライブラリの初期化中です。");
  openEditor(draftSong);
  if (panel.open) {pdfSource=null;pdfDialog.close();}
}
