// PDFファイルはこの画面を開いている間だけ保持する。解析IDごとに修正を保存。
async function openProof(job,choices,file) {
  const view=pdfView, root=pdfApi+"/"+job.id;
  const params=new URLSearchParams();
  if(job.comparison) params.set("comparison",job.comparison.id);
  for(const key of ["grace","hands"]) if(choices[key]?.checked) params.set(key,"true");
  const [score,base]=await Promise.all([pdfRequest(root+"/score"),pdfRequest(root+"/draft?"+params)]);
  if(view!==pdfView || !pdfDialog.open) return;
  const model=proofModel(job,score,base,!!choices.ties?.checked);
  let journal=score.journal, state=model.build(journal.changes);
  let selected=null, adding=false, dirty=false, saving=false, pending=null, current=1;
  let zoom=1.6, width=0,height=0, request=0, url=null, pages=Math.max(...score.measures.map(b=>b.page));
  const dialog=document.createElement("dialog");
  dialog.id="proofDesk";
  dialog.setAttribute("aria-labelledby","pfTitle");
  dialog.innerHTML=`
    <header>
      <div class="pfTitle"><b id="pfTitle">原譜で確認・修正</b><small id="pfName"></small></div>
      <div class="pfLine"><span id="pfSaved"></span>
        <button id="pfAuditToggle">小節検証</button><button id="pfUndo">↶ 元に戻す</button><button id="pfRedo">↷ やり直す</button>
        <button id="pfClose">解析に戻る</button></div>
    </header>
    <div class="pfLayout">
      <section class="pfLeft">
        <div class="pfToolbar">
          <div class="pfLine"><button id="pfPagePrev" aria-label="前のページ">‹</button>
            <select id="pfPage" aria-label="ページ"></select>
            <button id="pfPageNext" aria-label="次のページ">›</button>
            <select id="pfBarJump" aria-label="小節へ移動"></select>
            <button id="pfMinus" aria-label="縮小">−</button><button id="pfZoom" title="幅に合わせる"></button><button id="pfPlus" aria-label="拡大">＋</button>
          </div>
          <div class="pfLine"><label><input id="pfMarks" type="checkbox" checked> 色表示</label>
            <button id="pfAdd">＋ 音を追加</button><button id="pfFileOpen">PDFを選択</button>
            <input id="pfFile" type="file" accept=".pdf,application/pdf" hidden></div>
        </div>
        <div id="pfViewport">
          <div id="pfEmpty"><b>解析に使ったPDFを選択してください</b>
            <p>原譜のコピーは保存しません。音符は右の一覧からも選べます。</p>
            <button class="pfAccent" id="pfBrowse">原譜を選択</button></div>
          <div id="pfPaper" hidden>
            <img id="pfImage" alt="照合用の原譜" draggable="false">
            <div id="pfOverlay"></div>
          </div>
        </div>
        <div id="pfLegend"></div>
        <section id="pfAudit" hidden></section>
      </section>
      <aside>
        <div class="pfNavigate">
          <div class="pfLine"><select id="pfFilter" aria-label="確認する音の種類"></select>
            <button id="pfPrev" aria-label="前の該当音">‹ 前</button><button id="pfNext" aria-label="次の該当音">次 ›</button></div>
          <select id="pfList" aria-label="音符一覧"></select>
        </div>
        <div id="pfSide">
          <div class="pfLine"><b id="pfPosition"></b><span id="pfBadge"></span></div>
          <div id="pfEvidence"></div>
          <div id="pfProposal" hidden><small></small><button id="pfUseProposal">候補を入力</button></div>
          <form id="pfForm">
            <div class="pfGrid">
              <label>小節<select id="pfMeasure"></select></label>
              <label>音高（実音）<select id="pfPitch"></select></label>
              <label>開始（拍）<input id="pfStart" type="text" placeholder="例　0、1/2" required></label>
              <label>長さ（拍）<input id="pfLength" type="text" list="pfLengths" placeholder="例　1" required></label>
              <label>手<select id="pfHand"><option value="0">右手</option><option value="1">左手</option></select></label>
              <label>声部<input id="pfVoice" type="text" maxlength="20" placeholder="未指定"></label>
            </div>
            <datalist id="pfLengths"><option value="1/4">16分音符</option><option value="1/3">3連符</option>
              <option value="1/2">8分音符</option><option value="3/4">付点8分音符</option>
              <option value="1">4分音符</option><option value="3/2">付点4分音符</option>
              <option value="2">2分音符</option><option value="3">付点2分音符</option><option value="4">全音符</option></datalist>
            <label><input id="pfTie" type="checkbox"> 直後の同音へタイでつなぐ</label>
            <small>小節先頭は0拍。四分音符は1拍。1/12拍単位で入力。</small>
            <div class="pfLine"><button class="pfAccent" id="pfApply">修正を保存</button>
              <button type="button" id="pfReset">元の音に戻す</button>
              <button type="button" id="pfDelete">削除</button></div>
          </form>
          <div class="pfLine pfAudio"><label>BPM <input id="pfTempo" type="number" min="20" max="400"></label>
            <button id="pfSound">単音</button><button id="pfPlay">▶ 小節</button><button id="pfStop">停止</button></div>
          <details id="pfCheck"><summary>再検証</summary><div id="pfProblems"></div></details>
          <details><summary id="pfLogTitle"></summary><div id="pfHistory"></div><button id="pfDownload">履歴を保存（JSON）</button></details>
        </div>
      </aside>
    </div>
    <footer><div><div id="pfStatus" role="status"></div><div id="pfCount"></div></div>
      <div class="pfLine"><label id="pfConfirm"><input id="pfAgree" type="checkbox"><span></span></label>
        <button id="pfDraft" class="pfAccent">修正版を下書きへ →</button></div></footer>`;
  document.body.append(dialog);
  const el=key=>dialog.querySelector("#pf"+key);
  const click=(key,fn)=>{el(key).onclick=fn;};
  const msg=(s,err=false)=>{el("Status").textContent=s;el("Status").classList.toggle("pfBad",err);};
  const describe=r=>r ? "第"+(r.measure||"？")+"小節　"+(r.pitch?pitchName(r.pitch):"音高不明")+"　"+(proofBeats(r.start)||"—")+"拍" : "";
  const active=()=>pending||state.rows.get(selected);
  const formKeys=["Measure","Pitch","Start","Length","Hand","Voice","Tie"];
  const discarded=()=>!saving && (!dirty||confirm("保存していない入力を破棄して移動しますか？"));
  const barList=score.measures;
  const first=state.rows.get(job.focusCorrection)||state.ordered.find(r=>r.kind==="missing")||state.ordered.find(r=>r.urgent)||state.ordered[0];
  if(!first) {dialog.remove();throw Error("表示できる音符がありません。");}
  el("Name").textContent=job.name;
  el("BarJump").add(new Option("小節へ",""));
  for(const m of barList) el("BarJump").add(new Option("第"+m.measure+"小節",m.measure));
  el("BarJump").onchange=()=>{
    const m=Number(el("BarJump").value);
    const candidates=state.ordered.filter(r=>r.measure===m&&!r.removed);
    const r=candidates.find(n=>n.urgent)||candidates[0];
    if(r) selectRow(r.row);
    else if(m) {flip(model.bars.get(m).page);msg("この小節には符頭がありません。原譜を確認して追加できます。");}
    el("BarJump").value=active()?.measure||"";
  };
  el("Tempo").value=choices.bpm?.checked?choices.speed:"";
  el("Tempo").placeholder="仮120";
  el("Tempo").title="空欄時は試聴のみ120 BPM。登録前にエディターで入力します。";
  el("Pitch").add(new Option("選択",""));
  for(let i=108;i>=21;i--) el("Pitch").add(new Option(pitchName(i)+"　"+i,i));
  for(const [key,label] of Object.entries(proofNames)){
    const span=pdfText(el("Legend"),"span",label);
    span.dataset.kind=key;
  }
  const filters={urgent:"要確認すべて",missing:"未配置",duplicate:"重複",review:"照合・声部",edited:"手動修正",removed:"削除済み",all:"全音符"};
  let filtered=[];
  function navigation() {
    const filter=el("Filter").value||"urgent";
    const test=(r,k)=>k==="all"|| (k==="urgent"?r.urgent:k==="edited"?r.edited && !r.removed:r.kind===k);
    el("Filter").replaceChildren();
    for(const [k,label] of Object.entries(filters)) {
      const count=state.ordered.filter(r=>test(r,k)).length;
      el("Filter").add(new Option(label+"　"+count,k));
    }
    el("Filter").value=filter;
    filtered=state.ordered.filter(r=>test(r,filter));
    const list=el("List");
    list.replaceChildren(new Option(filtered.length?"音符を選択":"該当なし",""));
    const frag=document.createDocumentFragment();
    for(const r of filtered) frag.append(new Option("p."+r.page+"　"+describe(r)+"　#"+r.row,r.row));
    list.append(frag);
    el("Prev").disabled=el("Next").disabled=!filtered.length;
    el("List").value=filtered.some(n=>n.row===selected)?String(selected):"";
  }
  function pageButtons() {
    el("Page").replaceChildren();
    for(let p=1;p<=pages;p++) el("Page").add(new Option(p+" / "+pages+" ページ",p));
    el("Page").value=current;
    el("PagePrev").disabled=current<=1;
    el("PageNext").disabled=current>=pages;
    el("Add").disabled=!width;
    el("Zoom").textContent=Math.round(zoom*100)+"%";
    el("Paper").style.width=(100*zoom)+"%";
  }
  function markers() {
    const overlay=el("Overlay");
    overlay.replaceChildren();
    overlay.hidden=!el("Marks").checked;
    if(!width) return;
    const frag=document.createDocumentFragment();
    for(const r of [...state.ordered,...(pending?[pending]:[])]) {
      if(r.page!==current || (r.removed && r.row!==selected && el("Filter").value!=="removed")) continue;
      const dot=document.createElement("button");
      dot.type="button";
      dot.className="pfDot";
      dot.tabIndex=-1;
      dot.dataset.kind=r.kind||"edited";
      dot.dataset.id=r.row;
      dot.title=describe(r)+"　"+(proofNames[r.kind]||"追加");
      dot.style.cssText="left:"+100*r.x/width+"%;top:"+100*r.y/height+"%;width:"+100*r.size*.35/width+"%;height:"+100*r.size*.29/height+"%";
      if(r.row===selected) dot.setAttribute("aria-current","true");
      frag.append(dot);
    }
    overlay.append(frag);
  }
  function center() {
    const r=active(),vp=el("Viewport"),paper=el("Paper");
    if(!r||r.page!==current||!width) return;
    vp.scrollLeft=r.x/width*paper.offsetWidth-vp.clientWidth*.5;
    vp.scrollTop=r.y/height*paper.offsetHeight-vp.clientHeight*.43;
  }
  async function loadPage(page) {
    const seq=++request;
    current=page;
    width=0;
    pageButtons();
    el("Paper").hidden=true;
    el("Empty").hidden=false;
    if(!file) return;
    el("Empty").querySelector("b").textContent="原譜を表示しています…";
    try {
      const response=await fetch(root+"/page/"+page,{method:"POST",headers:{"Content-Type":"application/pdf"},body:file});
      if(!response.ok) throw Error((await response.json()).detail||"原譜を表示できません。");
      const blob=await response.blob();
      if(seq!==request) return;
      const image=el("Image");
      if(url) URL.revokeObjectURL(url);
      image.src=url=URL.createObjectURL(blob);
      await image.decode();
      if(seq!==request) return;
      width=Number(response.headers.get("X-Score-Width"));
      height=Number(response.headers.get("X-Score-Height"));
      pages=Number(response.headers.get("X-Score-Pages"));
      el("Paper").hidden=false;
      el("Empty").hidden=true;
      pageButtons();
      markers();
      center();
    } catch(e) {
      if(seq!==request) return;
      file=null;
      el("Empty").querySelector("b").textContent="元のPDFを選び直してください";
      msg(e.message,true);
    }
  }
  function inspect(r) {
    const evidence=el("Evidence");
    evidence.replaceChildren();
    const original=model.original.get(r.row);
    function line(label,str) {
      const div=pdfText(evidence,"div");
      pdfText(div,"small",label);
      pdfText(div,"span",str);
    }
    if(original) {
      line("解析時",(original.pitch?pitchName(original.pitch):"不明")+"　"+(original.onset||"—")+"拍 ／ "+(original.duration||"—")+"拍"+(original.shift?"　8"+(original.shift>0?"va":"vb"):""));
      if(original.shared!=null) line("共有符頭","#"+r.row+"・#"+original.shared+" は同じ打鍵");
    }
    if(r.xml) {
      line("XML",pitchName(r.xml.pitch)+"　"+r.xml.start+"拍 ／ "+r.xml.length+"拍　声部 "+r.xml.voice);
      if(!r.xml.grace && r.xml.pitch>=21 && r.xml.pitch<=108) {
        const button=pdfText(evidence,"button","XMLの音高・拍・声部を入力");
        button.id="pfUseXML";
        button.onclick=()=>{
          el("Pitch").value=r.xml.pitch;
          el("Start").value=r.xml.start;
          el("Length").value=r.xml.length;
          el("Voice").value=r.xml.voice;
          dirty=true;
          msg("XML候補を入力しました。原譜と照合し、保存してください。");
        };
      }
    }
    if(r.alerts.length) line("元の判定",r.alerts.join("・"));
    if(r.edited && !r.removed && r.xml) {
      const different=[];
      if(r.pitch!==r.xml.pitch) different.push("音高");
      if(proofBeats(r.start)!==r.xml.start) different.push("開始");
      if(proofBeats(r.length)!==r.xml.length) different.push("長さ");
      line("再照合",different.length?"XMLと異なる項目　"+different.join("・"):"音高・開始・長さがXMLと一致");
    }
    if(r.overlap) line("要確認",r.overlap);
    if(r.tie!=null) line("タイ","→ #"+r.tie);
    if(r.problem || r.tieSkipped) line("再検証",r.problem||"タイの条件が変わったため結合を保留");
    const peers=state.ordered.filter(n=>r.row!==n.row&&n.page===r.page&&Math.abs(n.x-r.x)<.3&&Math.abs(n.y-r.y)<.3);
    for(const n of peers) {
      const btn=pdfText(evidence,"button","同じ位置の音 #"+n.row+" を選ぶ");
      btn.onclick=()=>selectRow(n.row);
    }
    const extra=model.xmlOnly.get(r.measure);
    if(extra?.length) line("XMLのみ",extra.map(e=>pitchName(e.pitch)+"（"+e.start+"拍）").join("、"));
  }
  function fill() {
    const r=active();
    if(!r) return;
    el("Position").textContent=(pending?"追加する音":"第"+(r.measure||"？")+"小節　#"+r.row);
    el("Badge").textContent=proofNames[r.kind]||"新規";
    el("Badge").dataset.kind=r.kind||"edited";
    inspect(r);
    const proposal=job.feedback?.suggestions.find(e=>e.row===r.row);
    el("Proposal").hidden=!proposal||r.edited||!!pending;
    if(proposal){
      el("Proposal").querySelector("small").textContent="以前の修正　"+describePatch(proposal.patch)+"　";
      click("UseProposal",()=>{
        if(!discarded())return;
        fill();
        for(const [key,v] of Object.entries(proposal.patch)){
          el(key[0].toUpperCase()+key.slice(1)).value=["start","length"].includes(key)?proofBeats(v):v;
        }
        el("Form").dispatchEvent(new Event("input"));
      });
    }
    el("Measure").replaceChildren(new Option("選択",""));
    for(const m of barList) if(m.page===r.page) el("Measure").add(new Option("第"+m.measure+"小節",m.measure));
    el("BarJump").value=r.measure||"";
    el("Measure").value=r.measure||"";
    el("Pitch").value=r.pitch||"";
    el("Start").value=proofBeats(r.start);
    el("Length").value=proofBeats(r.length);
    el("Hand").value=r.hand;
    el("Voice").value=r.voice||"";
    el("Tie").checked=r.tie!=null;
    el("Delete").hidden=!!pending||!!r.removed;
    el("Reset").hidden=!r.edited && !pending;
    el("Reset").textContent=pending?"追加を中止":r.row<0?"追加を取り消す":"元の音に戻す";
    el("Apply").textContent=pending?"追加して保存":r.removed?"復元して保存":"修正を保存";
    el("List").value=filtered.some(n=>n.row===r.row)?String(r.row):"";
    dirty=false;
  }
  function selectRow(id,focus=true,force=false) {
    if(!force && !discarded()) {el("List").value=selected;return;}
    const r=state.rows.get(id);
    if(!r) return;
    stopPreview();
    pending=null;
    adding=false;
    el("Paper").classList.remove("pfAdding");
    selected=id;
    fill();
    msg("");
    if(current!==r.page) loadPage(r.page);
    else { markers(); if(focus) center(); }
  }
  function validation() {
    const count=Object.keys(journal.changes).length;
    el("Saved").textContent=count?"保存済み "+count+" 件":"修正なし";
    el("Undo").disabled=!journal.undo.length;
    el("Redo").disabled=!journal.redo.length;
    el("Agree").checked=false;
    el("Confirm").hidden=!state.missing.length;
    el("Confirm").querySelector("span").textContent=" 未配置 "+state.missing.length+" 件を除く";
    el("Draft").disabled=!!(state.errors.length || state.missing.length || !state.draft.notes.length);
    el("Count").textContent="下書き "+state.draft.notes.length.toLocaleString("ja-JP")+" 音　／　重複 "+state.collisions.length+" 件　／　タイ結合 "+state.joined+" 件";
    const problems=el("Problems");
    problems.replaceChildren();
    function jump(id,text) {
      const b=pdfText(problems,"button",text);
      b.onclick=()=>selectRow(id);
    }
    for(const e of state.errors) jump(e.row,"#"+e.row+" "+e.message);
    const missingByBar=new Map();
    for(const r of state.missing) {
      if(!missingByBar.has(r.measure)) missingByBar.set(r.measure,[]);
      missingByBar.get(r.measure).push(r);
    }
    for(const [m,rs] of [...missingByBar].sort((a,b)=>a[0]-b[0])) jump(rs[0].row,"第"+(m||"？")+"小節　未配置 "+rs.length+" 件");
    for(const [a,b] of state.collisions) jump(a,"重複　"+describe(state.rows.get(a))+"　#"+a+" / #"+b);
    for(const [a,b,label] of state.overlaps) jump(b,label+"　"+describe(state.rows.get(b))+"　#"+a+" / #"+b);
    for(const r of state.ordered) if(r.tieSkipped) jump(r.row,"タイ保留　"+describe(r));
    el("Check").querySelector("summary").textContent="再検証　未配置 "+state.missing.length+" 音・重なり "+state.overlaps.length+" 件・エラー "+state.errors.length+" 件";
    if(!problems.childElementCount) pdfText(problems,"p","未配置・同時刻の同音・タイの接続エラーはありません。");
    const history=el("History");
    history.replaceChildren();
    el("LogTitle").textContent="修正履歴　"+journal.history.length+" 件";
    const snapshot=(r,id)=>r?.removed?"削除":r?describe(r)+" ／ 長さ "+proofBeats(r.length)+"拍 "+(r.hand?"左":"右")+(r.voice?" 声部"+r.voice:"")+(r.tie!=null?" タイ→#"+r.tie:""):model.original.has(id)?"解析時 "+describe(model.original.get(id)):"追加前";
    for(const h of journal.history.slice().reverse()) {
      const item=pdfText(history,"div");
      if(h.items){
        pdfText(item,"b",({batch:"一括保存",undo:"一括取消",redo:"一括再実行"}[h.op])+"　"+h.items.length+" 件　"+new Date(h.at).toLocaleString("ja-JP"));
        const log=pdfText(item,"details");
        pdfText(log,"summary","各音の変更");
        log.ontoggle=()=>{
          if(log.open&&log.childElementCount===1)for(const v of h.items){
            const b=pdfText(log,"button","#"+v.row+"　"+snapshot(v.before,v.row)+" → "+snapshot(v.after,v.row));
            b.onclick=()=>selectRow(v.row);
          }
        };
        continue;
      }
      pdfText(item,"b","#"+h.row+" "+({set:"保存",remove:"削除",reset:"初期化",undo:"取消",redo:"再実行"}[h.op])+"　"+new Date(h.at).toLocaleString("ja-JP"));
      pdfText(item,"p",snapshot(h.before,h.row)+" → "+snapshot(h.after,h.row));
      if(state.rows.has(h.row)) pdfText(item,"button","表示").onclick=()=>selectRow(h.row);
    }
  }
  function readForm() {
    const r=active();
    const m=Number(el("Measure").value), pitch=Number(el("Pitch").value);
    const bar=model.bars.get(m);
    check(bar && pitch>=21 && pitch<=108,"音高と小節を指定してください。");
    const start=proofTicks(el("Start").value),length=proofTicks(el("Length").value);
    check(start>=0 && length>0 && start+length<=bar.length,"長さと開始位置が小節の範囲に収まるようにしてください。");
    const hand=Number(el("Hand").value);
    let tie=null;
    if(el("Tie").checked) {
      const next=start+length===bar.length;
      const options=state.ordered.filter(n=>n.row!==r.row && n.placed && n.measure===m+Number(next) &&
        n.start===(next?0:start+length) && n.pitch===pitch && n.hand===hand);
      check(options.length===1,"同じ手・音高で直後につながる音を1つに特定できません。");
      tie=options[0].row;
    }
    return {page:r.page,x:r.x,y:r.y,measure:m,pitch,start,length,hand,voice:el("Voice").value.trim(),tie};
  }
  async function commit(op,note=null) {
    if(saving) return;
    if(op!=="batch"&&refreshAudit?.pending()){
      msg("検証画面の補正候補を保存するか、選択解除してください。",true);
      return;
    }
    const row=selected;
    saving=true;
    dialog.setAttribute("aria-busy","true");
    msg("保存中…");
    try {
      const batch=op==="batch";
      const endpoint=batch?root+"/verification/"+job.comparison.id+"/batch":root+"/corrections";
      const result=await pdfRequest(endpoint,{method:"PUT",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({version:journal.version,...(batch?{rows:note}:{op,row,note})})});
      journal=result;
      state=model.build(journal.changes);
      const id=journal.history.at(-1).row;
      const next=state.rows.get(id)||state.ordered.find(n=>n.page===current)||state.ordered[0];
      navigation();
      selectRow(next.row,true,true);
      validation();
      if(state.errors.length) {
        el("Check").open=true;
        msg("保存しました。タイなどの接続を再確認してください。",true);
      } else msg("保存しました。");
      refreshAudit?.refresh();
    } catch(e) {
      msg(e.message,true);
    } finally {
      saving=false;
      dialog.removeAttribute("aria-busy");
    }
  }
  el("Form").oninput=()=>{dirty=true;msg("入力中です。「保存」で確定します。");};
  el("Form").onsubmit=ev=>{
    ev.preventDefault();
    try {
      const note=readForm();
      const test=model.build({...journal.changes,[selected]:note});
      const error=test.errors.find(e=>e.row===selected);
      if(error) throw Error(error.message);
      commit("set",note);
    } catch(e) {msg(e.message,true);}
  };
  click("Delete",()=>{if(discarded()) commit("remove");});
  click("Reset",()=>{
    if(pending) selectRow(state.ordered.find(n=>n.page===current)?.row??first.row,true,true);
    else if(discarded()) commit("reset");
  });
  for(const op of ["Undo","Redo"]) click(op,()=>{if(discarded()) commit(op.toLowerCase());});
  click("Download",()=>{
    const link=document.createElement("a");
    link.download="corrections-"+job.id+".json";
    link.href=URL.createObjectURL(new Blob([JSON.stringify({analysis:job.id,sha256:job.sha256,journal})],{type:"application/json"}));
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  });
  function move(step) {
    if(!filtered.length) return;
    let i=filtered.findIndex(n=>n.row===selected);
    if(i<0) {
      const index=state.ordered.findIndex(n=>n.row===selected);
      const ids=new Set(filtered.map(n=>n.row));
      const slice=step>0?state.ordered.slice(index+1):state.ordered.slice(0,index).reverse();
      const next=slice.find(r=>ids.has(r.row));
      selectRow((next||filtered[step>0?0:filtered.length-1]).row);
    } else selectRow(filtered[(i+step+filtered.length)%filtered.length].row);
  }
  click("Prev",()=>move(-1));
  click("Next",()=>move(1));
  el("Filter").onchange=()=>{
    navigation();
    if(filtered.length) selectRow(filtered[0].row);
  };
  el("List").onchange=e=>{if(e.target.value!=="") selectRow(Number(e.target.value));};
  function point(ev) {
    const box=el("Paper").getBoundingClientRect();
    return [(ev.clientX-box.left)*width/box.width,(ev.clientY-box.top)*height/box.height];
  }
  el("Paper").onclick=e=>{
    if(saving||!width) return;
    const [x,y]=point(e);
    const near=state.ordered.filter(n=>n.page===current&&!n.removed)
      .sort((a,b)=>Math.hypot(x-a.x,y-a.y)-Math.hypot(x-b.x,y-b.y));
    if(!adding) {
      const n=near[0];
      if(n && Math.hypot(x-n.x,y-n.y)<Math.max(n.size*.25,6*width/el("Paper").clientWidth)) selectRow(n.row,false);
      else if(e.target.dataset.id) selectRow(Number(e.target.dataset.id),false);
      return;
    }
    adding=false;
    el("Paper").classList.remove("pfAdding");
    const ref=near[0];
    const m=barList.find(b=>b.page===current && b.left<=x && x<=b.right && b.system===Math.ceil(Number(ref?.staff)/2));
    pending={page:current,measure:m?.measure||ref?.measure||0,x,y,row:-journal.version-1,hand:ref?.hand||0,
      pitch:null,length:12,start:null,alerts:[],size:ref?.size||16,voice:""};
    selected=pending.row;
    fill();
    markers();
    dirty=true;
    msg("追加する音の小節・音高・開始位置を指定してください。");
  };
  click("Add",()=>{
    if(!discarded()) return;
    adding=!adding;
    el("Paper").classList.toggle("pfAdding",adding);
    el("Marks").checked=true;
    markers();
    msg(adding?"原譜上で音を追加する位置をクリックしてください。":"");
  });
  el("Marks").onchange=markers;
  function resize(factor) {
    zoom=Math.min(5,Math.max(1,factor));
    pageButtons();
    center();
  }
  click("Plus",()=>resize(zoom+.4));
  click("Minus",()=>resize(zoom-.4));
  click("Zoom",()=>resize(1));
  function flip(page) {
    const r=state.ordered.find(n=>n.page===page && !n.removed)||state.ordered.find(n=>n.page===page);
    if(r) selectRow(r.row);
    else if(discarded()) loadPage(page);
    el("Page").value=current;
  }
  el("Page").onchange=e=>flip(Number(e.target.value));
  click("PagePrev",()=>flip(current-1));
  click("PageNext",()=>flip(current+1));
  for(const id of ["FileOpen","Browse"]) click(id,()=>el("File").click());
  el("File").onchange=e=>{
    if(!e.target.files.length) return;
    file=e.target.files[0];
    e.target.value="";
    msg("");
    loadPage(current);
  };
  function bpm() {
    const tempo=Number(el("Tempo").value||120);
    check(Number.isInteger(tempo)&&tempo>=20&&tempo<=400,"BPMは20〜400の整数で指定してください。");
    return tempo;
  }
  function play(single,override,measure) {
    try {
      const tempo=bpm(), m=measure??Number(el("Measure").value);
      const start=model.positions.get(m)?.[0]*48;
      check(Number.isFinite(start),"小節を指定してください。");
      let draft=override||state.draft;
      if(!override && !single && dirty) draft=model.build({...journal.changes,[selected]:readForm()}).draft;
      if(single) {
        const pitch=Number(el("Pitch").value);
        check(pitch>=21,"音高を指定してください。");
        draft={bars:1,notes:[[0,8,pitch,0,75]]};
      }
      const from=single?0:start+(start===0?base.pickup||0:0);
      const end=single?8:start+measureTicks(base,1+start/48);
      const notes=draft.notes.filter(n=>n[0]<end&&n[0]+n[1]>from);
      check(notes.length,"この小節に試聴できる音がありません。");
      const sample={...draft,bpm:tempo,notes,chords:[[from,"C"],[end,"C"]]};
      if(!single)applyExpression(job,sample);
      listen(0,sample,0);
      msg(single?"試聴　"+pitchName(notes[0][2]):"第"+m+"小節を試聴　"+notes.length+" 音");
    } catch(e) {msg(e.message,true);}
  }
  click("Play",()=>play(false));
  click("Sound",()=>play(true));
  click("Stop",()=>{stopPreview();msg("");});
  function finish(back) {
    ++request;
    stopPreview();
    if(url) URL.revokeObjectURL(url);
    dialog.close();
    dialog.remove();
    if(back) showPdf(null,job.id);
  }
  click("Close",()=>{if(discarded()) finish(true);});
  dialog.oncancel=e=>{e.preventDefault();el("Close").click();};
  el("Agree").onchange=()=>{el("Draft").disabled=!el("Agree").checked||!!state.errors.length||!state.draft.notes.length;};
  click("Draft",()=>{
    try {
      check(!dirty&&!saving,"入力中の音を保存してから下書きを開いてください。");
      check(!refreshAudit?.pending(),"小節検証で補正候補を保存するか、選択解除してください。");
      check(!state.missing.length||el("Agree").checked,"未配置の音を確認してください。");
      check(!state.errors.length,"再検証のエラーを確認してください。");
      stopPreview();
      openPdfDraft(job,structuredClone(state.draft),el("Tempo").value?bpm():null,{...state,count:Object.keys(journal.changes).length,version:journal.version,verification:refreshAudit?.snapshot()});
      if(panel.open) finish(false);
    } catch(e) {msg(e.message,true);}
  });
  dialog.onkeydown=e=>{
    if(e.target.matches("input,select,textarea")) return;
    if(e.key==="ArrowRight"||e.key==="ArrowLeft") {e.preventDefault();move(e.key==="ArrowRight"?1:-1);}
    if(e.ctrlKey&&e.key==="z") {e.preventDefault();el(e.shiftKey?"Redo":"Undo").click();}
  };
  clearTimeout(pdfTimer);
  ++pdfView;
  dialog.showModal();
  navigation();
  validation();
  pageButtons();
  selectRow(first.row,true,true);
  if(current===1 && !width) loadPage(1);
  const refreshAudit=verificationPanel(job,model,el,()=>({state,journal,dirty,saving}),
    (id,bar)=>{
      if(id!=null)selectRow(id);
      else if(discarded()){
        if(current!==bar.page)loadPage(bar.page);
        msg("第"+bar.measure+"小節に選択できる符頭がありません。");
      }
    },play,commit,msg);
}
