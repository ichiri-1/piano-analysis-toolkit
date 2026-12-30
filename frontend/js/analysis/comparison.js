// 比較結果は下書きと分離し、入力ファイルの文字列は常にテキストとして表示する。
const compareLabels = {pitch:"音高",start:"発音位置",length:"音価",staff:"譜表",pdf:"PDFのみ",xml:"XMLのみ"};
function pdfOption(parent,id,text,checked=false) {
  const label=pdfText(parent,"label");
  const input=pdfText(label,"input");
  input.type="checkbox";
  input.id=id;
  input.checked=checked;
  label.append(" "+text);
  return input;
}

function scoreTable(parent,report) {
  const checkRows=report.measures.filter(m=>m.grade!=="一致");
  pdfText(parent,"p",report.name+"　"+(report.software||"MusicXML")+" ／ PDF "+report.pdfBars+" 小節・XML "+report.xmlBars+" 小節");
  const c=report.counts;
  pdfText(parent,"strong","4項目一致 "+c.exact.toLocaleString("ja-JP")+" 音 ／ PDF "+c.pdfNotes+" 音・XML "+c.xmlNotes+" 音");
  pdfText(parent,"p","装飾音を除き、音高・発音位置・音価・譜表を譜面順で照合。両方の読み取りに誤りがあり得ます。");
  const details=pdfText(parent,"details");
  pdfText(details,"summary","小節別の照合　要確認 "+checkRows.length+" ／ "+report.measures.length+" 組");
  const nav=pdfText(details,"div");
  nav.className="pdfToolbar";
  const menu=pdfText(nav,"select");
  menu.id="pdfBar";
  menu.setAttribute("aria-label","照合する小節");
  const prev=pdfText(nav,"button","前へ"), next=pdfText(nav,"button","次へ");
  const list=pdfText(details,"div");
  const ordered=checkRows.concat(report.measures.filter(m=>m.grade==="一致"));
  for(const m of ordered) menu.add(new Option(m.grade+"　PDF "+(m.measure||"—")+" ／ XML "+(m.xmlMeasure||"—")+(m.page?"　p."+m.page:"")));
  const describe=n=>n ? (n.grace?"装飾 ":"")+(n.pitch?pitchName(n.pitch):"不明")+"　"+(n.start||"未定")+"拍 ／ "+(n.length||"未定")+"拍　"+(n.staff===1?"上":"下")+(n.voice?" 声部"+n.voice:"") : "—";
  function render() {
    const m=ordered[menu.selectedIndex];
    prev.disabled=menu.selectedIndex===0;
    next.disabled=menu.selectedIndex===ordered.length-1;
    list.replaceChildren();
    for(const [key,items] of [["PDF",m.pdfProblems],["XML",m.xmlProblems],["対応",m.alignment]]) {
      if(items.length) pdfText(list,"p",key+"　"+items.join("・")).className="pdfWarning";
    }
    if(m.voices?.length) pdfText(list,"p","照合できた声部　"+m.voices.map(([s,v])=>(s===1?"上":"下")+" "+v).join(" ／ "));
    const table=pdfText(list,"table");
    const header=pdfText(table,"tr");
    for (const text of ["項目","PDF　開始 ／ 長さ","XML　開始 ／ 長さ"]) pdfText(header,"th",text);
    const entries=report.ledger.slice(m.fromRow,m.toRow);
    entries.sort((a,b)=>Number(!!b.diff.length)-Number(!!a.diff.length) || Number(a.pdf?.x||0)-Number(b.pdf?.x||0));
    for(const e of entries){
      const tr=pdfText(table,"tr");
      pdfText(tr,"td",e.diff.map(k=>compareLabels[k]).join("・")||(e.pdf?.grace?"装飾候補":"一致"));
      if(e.diff.length) tr.className="pdfWarning";
      pdfText(tr,"td",describe(e.pdf));
      pdfText(tr,"td",describe(e.xml));
    }
    pdfText(list,"p","休符候補　PDF "+m.rests.length+" ／ XML "+m.xmlRests.length+"　・　開始は小節先頭を0拍とします。");
  }
  menu.onchange=render;
  prev.onclick=()=>{menu.selectedIndex--; render();};
  next.onclick=()=>{menu.selectedIndex++; render();};
  render();
  if (report.tieAudit.length) {
    const details=pdfText(parent,"details");
    pdfText(details,"summary","タイの照合　結合候補 "+report.ties.length+" ／ "+report.tieAudit.length+" 件");
    const list=pdfText(details,"ol");
    for(const a of report.tieAudit) pdfText(list,"li","第"+a.measure+"小節　行 "+a.source+" → "+a.target+"　"+a.reason);
  }
  if(report.hands.length){
    const details=pdfText(parent,"details");
    pdfText(details,"summary","上下段をまたぐ連桁の手の候補　"+report.hands.length+" 音");
    const list=pdfText(details,"ol");
    for(const a of report.hands) pdfText(list,"li","第"+a.measure+"小節　"+a.start+"拍　"+pitchName(Number(a.pitch))+" → "+(a.hand?"左手":"右手"));
  }
}

function displayComparison(job,parent) {
  const section=pdfText(parent,"section");
  section.id="pdfCompare";
  pdfText(section,"h3","MusicXMLとの照合");
  const root=pdfApi+"/"+job.id, view=pdfView;
  const busy=["queued","running"].includes(job.omr?.status);
  const bar=pdfText(section,"div");
  bar.className="pdfToolbar";
  const status=pdfText(section,"p");
  status.setAttribute("role","status");
  async function submit(file) {
    if(!file) return;
    for(const button of bar.querySelectorAll("button")) button.disabled=true;
    status.textContent="ファイルを照合しています…";
    try {
      await pdfRequest(root+"/compare?name="+encodeURIComponent(file.name),{method:"POST",body:file,headers:{"Content-Type":"application/octet-stream"}});
      if(view===pdfView) await showPdf(null,job.id);
    } catch(error) {
      status.textContent=error.message;
      for(const button of bar.querySelectorAll("button")) button.disabled=false;
    }
  }
  function choose(id,label,accept) {
    const button=pdfText(bar,"button",label);
    button.disabled=busy;
    const file=pdfText(bar,"input");
    file.hidden=true;
    file.type="file";
    file.id=id;
    file.accept=accept;
    button.onclick=()=>file.click();
    file.onchange=()=>{const f=file.files[0]; file.value=""; submit(f);};
  }
  choose("pdfXml","MXL・XMLを選択",".mxl,.xml,.musicxml");
  if(job.canGenerate) choose("pdfOriginal","Audiverisで比較",".pdf");
  if(busy) {
    status.textContent="Audiverisで処理中です。数分かかる場合があります。画面を閉じても処理は続きます。";
    const poll=async()=>{
      if(view!==pdfView || !pdfDialog.open) return;
      try {
        const data=await pdfRequest(root);
        if(view!==pdfView) return;
        if(["queued","running"].includes(data.omr?.status)) pdfTimer=setTimeout(poll,4000);
        else await showPdf(null,job.id);
      } catch(e) { status.textContent=e.message; }
    };
    pdfTimer=setTimeout(poll,4000);
  } else if(job.omr?.error) {
    status.textContent=job.omr.error+(job.comparison?"　前回の比較結果を表示しています。":"");
    status.className="pdfWarning";
  } else {
    status.textContent=job.canGenerate?"再実行するときは解析に使った同じPDFを選んでください。":"Audiverisの出力ファイルを選択してください。";
  }
  const r=job.comparison;
  if(r) {
    scoreTable(section,r);
    for(const name of r.generated?["report.json","audiveris.mxl"]:["report.json"]) {
      const link=pdfText(section,"a",name==="report.json"?"比較台帳（JSON）":"生成したMXL");
      link.href=root+"/comparisons/"+r.id+"/"+name;
      link.download=name;
    }
  } else if(job.interpretation.checks.length) {
    const details=pdfText(section,"details");
    pdfText(details,"summary","PDF内の要確認　"+job.interpretation.checks.length+" 小節");
    const list=pdfText(details,"ol");
    for(const m of job.interpretation.checks) pdfText(list,"li","p."+m.page+"　第"+m.measure+"小節　"+m.problems.join("・"));
  }
}

function performanceOptions(job, parent) {
  const info=job.interpretation, report=job.comparison;
  const choices={};
  if(info) {
    const group=pdfText(parent,"div");
    group.id="pdfChoices";
    pdfText(group,"h3","下書きへの反映");
    const bpm=info.tempos.find(t=>t.page===1 && t.quarter)?.bpm;
    const xmlBpm=report?.tempos[0];
    const speed=bpm||xmlBpm;
    if(info.tempos.length) pdfText(group,"p","PDFのテンポ　"+info.tempos.map(t=>"p."+t.page+"　"+t.bpm+(t.quarter?"":"（拍の単位を確認）")).join(" ／ ")+(info.tempos.length>1?"　途中の速度変化は要確認":""));
    if(speed) {
      const conflict=bpm && xmlBpm && bpm!==xmlBpm;
      if(conflict) pdfText(group,"p","XMLのBPM "+xmlBpm+" と異なります。").className="pdfWarning";
      choices.bpm=pdfOption(group,"pdfTempo",(bpm?"PDF":"XML")+"のBPM "+speed+" を入力する",!conflict);
      choices.speed=speed;
    }
    if(report?.ties.length) choices.ties=pdfOption(group,"pdfTies","両資料で一致したタイ "+report.ties.length+" 件を結合する");
    if(report?.hands.length) choices.hands=pdfOption(group,"pdfHands","連桁から推定した手の変更 "+report.hands.length+" 音を反映する");
    if(info.grace.length) choices.grace=pdfOption(group,"pdfGrace","装飾音 "+info.grace.length+" 音を主音の直前に各1 tickで追加する（演奏用の近似）");
    const preview=pdfText(group,"p");
    function updateCount() {
      const added=choices.grace?.checked ? info.grace.length : 0;
      const tied=choices.ties?.checked ? report.ties.length : 0;
      preview.textContent="下書き "+(job.summary.placed+added-tied).toLocaleString("ja-JP")+" 音　／　未配置 "+(job.summary.unplaced-added)+" 件";
    }
    group.addEventListener("change",updateCount);
    updateCount();
  }
  return choices;
}
