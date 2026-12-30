// 小節の確認記録と音符の修正は別に保存する。
const auditLabels={...compareLabels,octave:"オクターブ",accidental:"臨時記号",dots:"付点",tuplet:"連符",
  voice:"声部",hand:"左右の手",tie:"タイ",slur:"スラー",rest:"休符",repeat:"反復",
  dynamic:"強弱",art:"奏法",pedal:"ペダル",removed:"削除・移動",structure:"小節・声部の警告"};
const auditState={open:"未確認",stale:"変更後に再確認",checked:"確認済み",hold:"保留"};
function verificationPanel(job,model,el,read,go,play,commit,msg) {
  const panel=el("Audit"),toggle=el("AuditToggle");
  if(!job.comparison){toggle.hidden=true;return;}
  const report=job.comparison,url=pdfApi+"/"+job.id+"/verification/"+report.id;
  const xml=new Map(),original=new Map(),groups=new Map();
  for(const e of report.ledger){
    if(e.xml)xml.set(e.xml.index,e.xml);
    if(e.pdf)original.set(e.pdf.row,e.pdf);
  }
  for(const g of report.measures)if(g.measure)groups.set(g.measure,g);
  panel.innerHTML=`
    <div class="pfLine"><strong id="pfProgress"></strong>
      <select id="pfScope" aria-label="確認状況"></select>
      <select id="pfReason" aria-label="不一致の種類"></select>
      <button id="pfBackBar">前</button><select id="pfAuditBar" aria-label="検証小節"></select>
      <button id="pfNextBar">次</button><button id="pfAuditSave">台帳を保存</button>
    </div>
    <div id="pfAuditContent">
      <div class="pfLine"><b id="pfDiff"></b><button id="pfBefore">▶ 修正前</button><button id="pfAfter">▶ 修正後</button>
        <input id="pfMemo" aria-label="確認メモ" maxlength="300" placeholder="確認メモ（任意）">
        <button id="pfChecked" class="pfAccent">確認済みにする</button><button id="pfHold">保留</button><button id="pfReopen">未確認に戻す</button>
      </div>
      <div id="pfReasons"></div>
      <div id="pfRows"><table><thead><tr><th>判定・対象</th><th>PDF解析</th><th>MusicXML</th><th>修正後・選択中</th><th>差分・候補</th></tr></thead><tbody id="pfEntries"></tbody></table></div>
    </div>
    <div class="pfLine"><button id="pfSelectTies">全曲の高信頼タイを選択</button><button id="pfClearBatch">選択解除</button>
      <button id="pfBatch" class="pfAccent"></button><small id="pfBatchHint"></small>
    </div>
    <small id="pfMethod"></small>`;
  let data,bar,list=[],token=0;
  const chosen=new Map(),candidates=new Map();
  const scope=el("Scope"),reason=el("Reason"),menu=el("AuditBar");
  const labels=keys=>keys.map(k=>auditLabels[k]||k).join("・");
  for(const [k,label] of Object.entries({todo:"要確認",all:"全小節",proposal:"補正候補",edited:"修正あり",new:"新たな不一致",...auditState}))
    scope.add(new Option(label,k));
  for(const [k,label] of Object.entries({all:"全項目",...auditLabels}))reason.add(new Option(label,k));
  function editable(){
    if(read().dirty||read().saving){msg("入力中の音を保存してから操作してください。",true);return false;}
    if(!data||data.version!==read().journal.version){msg("検証結果を再取得してください。",true);return false;}
    return true;
  }
  function filter(m){
    if(reason.value!=="all"&&!m.reasons.includes(reason.value))return false;
    switch(scope.value){
      case "all":return true;
      case "proposal":return m.entries.some(e=>candidates.has(e.row));
      case "todo":return m.status!=="checked"&&(m.reasons.length||m.status!=="open");
      case "edited":return m.edited;
      case "new":return m.introduced>0;
      default:return m.status===scope.value;
    }
  }
  function rebuild(prefer,move){
    const done=data.measures.filter(m=>m.status==="checked").length;
    list=data.measures.filter(filter);
    el("Progress").textContent="確認済み "+done+" / "+data.measures.length+"　該当 "+list.length;
    menu.replaceChildren();
    for(const m of list)menu.add(new Option("第"+m.measure+"小節　"+auditState[m.status],m.measure));
    if(list.some(m=>m.measure===prefer))menu.value=prefer;
    if(!list.length)menu.add(new Option("該当なし",""));
    show(move);
  }
  function sample(r){
    if(!r)return "—";
    if(r.removed)return "削除";
    return (r.pitch?pitchName(r.pitch):"不明")+"　"+(r.start||"—")+" / "+(r.length||"—")+
      (r.staff?" "+(r.staff===1?"上":"下"):"")+(r.voice?" 声部"+r.voice:"");
  }
  function preview(changes){
    return model.build({...read().journal.changes,...Object.fromEntries(changes)});
  }
  function summary(){
    const ties=[...chosen.values()].filter(n=>n.tie!=null).length;
    el("Batch").textContent="選択した "+chosen.size+" 件を保存";
    el("Batch").disabled=!chosen.size;
    el("BatchHint").textContent="タイ "+ties+" 件 ／ 手の推定 "+(chosen.size-ties)+" 件。保存後は「元に戻す」で一括取消。";
    el("SelectTies").disabled=![...candidates.values()].some(n=>n.tie!=null);
    el("ClearBatch").disabled=!chosen.size;
  }
  function show(move){
    const same=bar&&bar===list[menu.selectedIndex];
    const scroll=same?el("Rows").scrollTop:0;
    if(bar)bar.unsavedMemo=el("Memo").value;
    bar=list[menu.selectedIndex];
    el("AuditContent").hidden=!bar;
    el("BackBar").disabled=el("NextBar").disabled=list.length<2;
    summary();
    if(!bar)return;
    const g=groups.get(bar.measure),rows=read().state.rows;
    const status=bar.status;
    const entries=bar.entries.slice().sort((a,b)=>Number(!!b.diff.length)-Number(!!a.diff.length)||Number(original.get(a.row)?.x)-Number(original.get(b.row)?.x));
    if(move){
      const first=entries.find(e=>rows.has(e.primary)&&(scope.value!=="proposal"||candidates.has(e.row)));
      go(first?.primary,bar);
    }
    el("Memo").value=bar.unsavedMemo??bar.memo;
    el("Diff").textContent="第"+bar.measure+"小節　4項目の差分 "+bar.before+" → "+bar.after+" 件"+(bar.introduced?"（新規 "+bar.introduced+"）":"");
    const notes=bar.marks.map(([key,p,x])=>{
      const [k,v]=key.split(":");
      return (scoreKinds[k]||auditLabels[k]||k)+(v?" "+v:"")+" "+p+"/"+x;
    });
    if(bar.reasons.includes("rest")){
      const rests=items=>items.map(r=>(+r.staff===1?"上":"下")+r.length).join("・")||"なし";
      notes.push("休符（拍） PDF "+rests(g.rests)+" ／ XML "+rests(g.xmlRests));
    }
    el("Reasons").textContent=[labels(bar.reasons),...g.alignment,...g.pdfProblems,...g.xmlProblems,...notes].filter(Boolean).join("　")||"差分なし";
    const tbody=el("Entries");
    tbody.replaceChildren();
    for(const e of entries){
      const tr=pdfText(tbody,"tr"),td=pdfText(tr,"td"),n=rows.get(e.primary);
      const option=candidates.get(e.row);
      if(option){
        const c=pdfText(td,"input");c.type="checkbox";c.checked=chosen.has(e.row);
        c.setAttribute("aria-label","補正候補 "+e.row);
        c.onchange=()=>{if(c.checked)chosen.set(e.row,option);else chosen.delete(e.row);show(false);};
      }
      if(n){
        const b=pdfText(td,"button",e.confidence+" #"+e.row);
        b.onclick=()=>go(e.primary,bar);
      }else td.textContent=e.confidence;
      const source=original.get(e.row),x=xml.get(e.xml);
      pdfText(tr,"td",sample(source));
      pdfText(tr,"td",sample(x));
      const r=chosen.get(e.row)||n;
      pdfText(tr,"td",r&&e.row===e.primary?(r.removed?"削除":sample({...r,staff:null,start:proofBeats(r.start),length:proofBeats(r.length)})+
        (r.hand?" 左":" 右")+(r.tie!=null?" → #"+r.tie:"")+(r.measure!==bar.measure?" 第"+r.measure+"小節":"")):n?"共有 #"+e.primary:"—");
      const text=option?(option.tie!=null?"両資料のタイ → #"+option.tie:"連桁から"+(option.hand?"左":"右")+"手を推定"):"";
      pdfText(tr,"td",[labels(e.diff),e.introduced?.length?"新規 "+labels(e.introduced):"",text].filter(Boolean).join(" ／ ")||"一致");
      if(e.diff.length)tr.className="pfBad";
    }
    el("Rows").scrollTop=scroll;
    el("Checked").textContent=status==="checked"?"確認メモを更新":"確認済みにする";
  }
  function step(delta){
    if(!editable()||!list.length)return;
    menu.selectedIndex=(menu.selectedIndex+delta+list.length)%list.length;
    show(true);
  }
  menu.onchange=()=>{if(editable())show(true);else menu.value=bar?.measure;};
  scope.onchange=reason.onchange=()=>{if(editable())rebuild(null,true);};
  el("BackBar").onclick=()=>step(-1);
  el("NextBar").onclick=()=>step(1);
  el("Before").onclick=()=>play(false,model.build({}).draft,bar.measure);
  el("After").onclick=()=>play(false,preview(chosen).draft,bar.measure);
  el("ClearBatch").onclick=()=>{chosen.clear();show(false);};
  el("SelectTies").onclick=()=>{
    if(!editable())return;
    for(const [i,n] of candidates)if(n.tie!=null)chosen.set(i,n);
    scope.value="proposal";reason.value="all";rebuild(bar?.measure,true);
  };
  el("Batch").onclick=()=>{
    if(!editable()||!chosen.size)return;
    const test=preview(chosen);
    if(test.errors.length||test.collisions.length>read().state.collisions.length||test.overlaps.length>read().state.overlaps.length)
      return msg("候補にタイや重なりの問題があります。選択を見直してください。",true);
    commit("batch",Array.from(chosen.keys()));
  };
  for(const [id,status] of [["Checked","checked"],["Hold","hold"],["Reopen","open"]]){
    el(id).onclick=async()=>{
      if(!editable()||!bar)return;
      if(chosen.size)return msg("一括候補を保存するか、選択を解除してください。",true);
      const active=bar,version=data.version,revision=data.revision,memo=el("Memo").value;
      try{
        const result=await pdfRequest(url,{method:"PUT",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({measure:active.measure,version,revision,status,memo})});
        if(!data||data.version!==version)return;
        data.revision=result.revision;
        Object.assign(active,result.item);
        data.history.push({...result.item,measure:active.measure});
        for(const e of active.entries)e.confidence=status==="checked"?"確認済み":e.automatic;
        const next=list.find(m=>m.measure>active.measure&&filter(m));
        rebuild(status==="checked"&&scope.value==="todo"?next?.measure:active.measure,true);
        msg("第"+active.measure+"小節を「"+auditState[status]+"」で保存しました。");
      }catch(err){msg(err.message,true);}
    };
  }
  el("AuditSave").onclick=()=>{
    if(!editable())return;
    const a=document.createElement("a");
    a.download="verification-"+job.id+".json";
    a.href=URL.createObjectURL(new Blob([JSON.stringify({...data,journal:read().journal,ledger:report.ledger,source:report.measures})],{type:"application/json"}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  async function refresh(move=false){
    if(panel.hidden)return;
    const seq=++token;
    const prev=bar?.measure;
    data=null;chosen.clear();candidates.clear();
    panel.inert=true;
    el("Progress").textContent="再照合中…";
    try{
      const result=await pdfRequest(url);
      if(seq!==token)return;
      if(result.version!==read().journal.version)throw Error("別の画面で修正されました。原譜を開き直してください。");
      data=result;
      const rows=read().state.rows;
      for(const m of data.measures)for(const e of m.entries){
        const n=rows.get(e.row);
        if(!n||!n.placed||n.edited||n.duplicate||n.problem||n.tie!=null)continue;
        const tie=e.tie??null;
        if(tie!=null&&rows.get(tie)?.hand!==n.hand)continue;
        if(tie!=null||e.hand!=null&&e.hand!==n.hand)candidates.set(e.row,{...n,tie,hand:e.hand??n.hand});
      }
      el("Method").textContent="開始 / 長さは拍。記号数はPDF / XML。確認済みは小節単位の手動判定。"+
        (data.extended?"":"記号の詳細照合にはMXLを再選択してください。")+
        (data.xmlOnlyBars.length?" 対応する原譜がないXML小節 "+data.xmlOnlyBars.join("、"):"");
      if(!prev&&!data.measures.some(filter))scope.value="all";
      if(prev&&scope.value==="proposal"&&!candidates.size)scope.value="all";
      rebuild(prev,move);
      panel.inert=false;
    }catch(err){msg(err.message,true);}
  }
  toggle.onclick=()=>{
    panel.hidden=!panel.hidden;
    toggle.textContent=panel.hidden?"小節検証":"検証を閉じる";
    if(!panel.hidden){
      if(data&&data.version===read().journal.version)show(true);
      else refresh(true);
    }
  };
  if(job.openAudit)toggle.click();
  function snapshot(){
    if(!data||data.version!==read().journal.version)return null;
    return {revision:data.revision,checked:data.measures.filter(m=>m.status==="checked").map(m=>m.measure),
      hold:data.measures.filter(m=>m.status==="hold"||m.status==="stale").map(m=>m.measure),
      introduced:data.measures.filter(m=>m.introduced).map(m=>m.measure)};
  }
  return {refresh,snapshot,pending:()=>chosen.size>0};
}
