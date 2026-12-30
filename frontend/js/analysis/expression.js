// PDF候補の選択状態は下書きごとに保持し、解析履歴は書き換えない。
function expressionOptions(job,parent) {
  if(!job.expression)return;
  const box=pdfText(parent,"details");
  box.id="pdfExpression";
  const title=pdfText(box,"summary");
  const {events,excluded}=job.expression, selected=new Set();
  const update=()=>title.textContent="演奏記号を選ぶ　"+selected.size+" 件選択 ／ "+events.length+" 候補";
  pdfText(box,"p","選んだ記号を原譜の小節試聴・下書き・練習・MIDI出力に反映します。打鍵の採点対象は変わりません。強弱や速度の変化量は近似です。");
  const groups=pdfText(box,"div");
  const where=e=>"第"+(1+Math.floor(e.tick/48))+"小節　"+proofBeats(e.tick%48)+"拍から"+(e.hand==null?"":e.hand?" 左":" 右");
  for(const [kind,name] of Object.entries(scoreKinds)){
    const entries=events.filter(e=>e.kind===kind);
    if(!entries.length)continue;
    const row=pdfText(groups,"div"),all=pdfOption(row,"pdfMark-"+kind,name+"　"+entries.length);
    const detail=pdfText(row,"details");
    pdfText(detail,"summary","箇所を選択");
    const list=pdfText(detail,"div");
    const items=[];
    for(const e of entries){
      const check=pdfOption(list,"",where(e)+"　p."+e.page+"　"+(e.rest?"休符":e.value??""));
      if(kind==="trill"){
        const interval=pdfText(check.parentNode,"select");
        interval.add(new Option("半音上",1));interval.add(new Option("全音上",2));
        interval.onchange=()=>e.value=+interval.value;
        e.value=1;
      }
      items.push([e,check]);
      check.onchange=()=>{
        if(check.checked)selected.add(e);else selected.delete(e);
        const n=items.filter(([,c])=>c.checked).length;
        all.indeterminate=n>0&&n<items.length;all.checked=n===items.length;
        update();
      };
    }
    all.onchange=()=>{
      for(const [e,c] of items){
        c.checked=all.checked;
        if(c.checked)selected.add(e);else selected.delete(e);
      }
      update();
    };
  }
  if(excluded.length){
    const skip=pdfText(box,"details");
    pdfText(skip,"summary","反映を保留した記号　"+excluded.length+" 件");
    const ul=pdfText(skip,"ol");
    for(const e of excluded)pdfText(ul,"li","p."+e.page+"　x="+e.x+"　"+(scoreKinds[e.kind]||"ペダル")+" "+(e.value??"")+"　"+e.reason);
  }
  const manual=pdfText(box,"details");
  pdfText(manual,"summary","記号を手動で追加");
  pdfText(manual,"p","演奏順の小節と開始位置を入力します。先頭は0拍で、1/3などの分数も使えます。");
  const form=pdfText(manual,"div");form.className="markForm";
  function field(name,tag,value){
    const input=pdfText(pdfText(form,"label",name+" " ),tag);
    if(value!=null)input.value=value;
    return input;
  }
  const kind=field("記号","select"),bar=field("小節","input","1"),beat=field("開始","input","0"),span=field("長さ（拍）","input","1");
  for(const [k,name] of Object.entries(scoreKinds))kind.add(new Option(name,k));
  const hand=field("手","select"),pitch=field("対象MIDI音高","input","60"),value=field("設定","input");
  hand.add(new Option("右",0));hand.add(new Option("左",1));
  const hints={tempo:["BPM",120],dynamic:["強弱（p、mf、ffなど）","mf"],trill:["上の音までの半音数（1か2）",1],tremolo:["交互に鳴らすMIDI音高",62],repeat:["斜線数（1〜4）",2]};
  kind.onchange=()=>{
    const hint=hints[kind.value];
    value.parentNode.hidden=!hint;
    if(hint){value.parentNode.firstChild.nodeValue=hint[0]+" ";value.value=hint[1];}
    pitch.parentNode.hidden=!["trill","repeat","tremolo"].includes(kind.value);
    hand.parentNode.hidden=!["accent","staccato","tenuto","arp","slur","trill","repeat","tremolo"].includes(kind.value);
  };
  kind.onchange();
  const add=pdfText(form,"button","追加"),notice=pdfText(manual,"p"),extra=pdfText(manual,"div");
  notice.className="pdfWarning";
  add.onclick=()=>{
    try{
      const t=proofTicks(beat.value);
      if(!Number.isInteger(+bar.value)||t>=48)throw Error("小節・開始位置を確認してください。");
      const tick=(Number(bar.value)-1)*48+t,e={kind:kind.value,tick,end:tick+proofTicks(span.value)};
      if(!value.parentNode.hidden)e.value=e.kind==="dynamic"?value.value.trim():+value.value;
      if(!hand.parentNode.hidden)e.hand=+hand.value;
      if(!pitch.parentNode.hidden)e.pitch=+pitch.value;
      if(e.kind==="repeat"&&![1,2,3,4].includes(e.value))throw Error("斜線は1〜4本で指定してください。");
      checkExpression({...job.summary,bars:job.interpretation?.barCount||job.summary.measures,scoreExpression:[e]});
      const row=pdfText(extra,"div",where(e)+"　"+scoreKinds[e.kind]+" "+(e.value??"")+"　");
      pdfText(row,"button","取り消す").onclick=()=>{row.remove();selected.delete(e);update();};
      notice.textContent="";selected.add(e);update();
    }catch(err){notice.textContent=err.message;}
  };
  job.selectedMarks=selected;
  update();
}
function applyExpression(job,track){
  if(!job.selectedMarks?.size)return;
  const marks=Array.from(job.selectedMarks,e=>({...e})).sort((a,b)=>a.tick-b.tick);
  const pedal=[];
  for(const e of marks){
    if(e.row!=null){
      const n=track.notes.find(n=>n[6]?.pdfRow===e.row&&n[0]===e.tick);
      if(n)e.hand=n[3];
    }
    if(e.kind==="pedal"){
      if(pedal.length&&pedal.at(-1)[0]>e.tick)throw Error("ペダルの範囲が重なっています。選択を確認してください。");
      pedal.push([e.tick,1],[e.end,0]);
    }
  }
  track.scoreExpression=marks;
  checkExpression(track);
  if(pedal.length)track.pedal=pedal;
}

const correctionLabels={measure:"小節",pitch:"音高",start:"開始",length:"長さ",hand:"手",voice:"声部指定",tie:"タイ指定",added:"追加",removed:"削除"};
function describePatch(patch){
  return Object.entries(patch).map(([key,v])=>correctionLabels[key]+" "+(
    key==="hand"?(v?"左":"右"):["start","length"].includes(key)?proofBeats(v)+"拍":v)).join(" ／ ");
}
function feedbackPanel(job,parent){
  const info=pdfText(parent,"details");
  info.id="pdfFeedback";
  pdfText(info,"summary","修正履歴の集計・同じPDFの修正候補");
  const content=pdfText(info,"div");
  info.ontoggle=async()=>{
    if(!info.open)return;
    content.textContent="集計中…";
    try{
      const url=pdfApi+"/"+job.id+"/feedback",data=await pdfRequest(url);
      job.feedback=data;
      content.replaceChildren();
      pdfText(content,"p","保存中の修正　全"+data.files+" 件の解析で "+data.changes+" 音。元に戻した操作は含めません。");
      pdfText(content,"p",Object.entries(data.fields).map(([k,v])=>correctionLabels[k]+" "+v+" 件").join(" ／ "));
      pdfText(content,"p","同一PDF・同じ符頭の候補 "+data.suggestions.length+" 件 ／ 再解析で一致 "+data.matched+" 件 ／ 競合で保留 "+data.conflicts+" 件。候補は原譜画面で保存すると反映されます。");
      if(data.suggestions.length){
        const list=pdfText(content,"ol");
        for(const item of data.suggestions){
          const line=pdfText(list,"li","p."+item.page+" 第"+item.measure+"小節　"+describePatch(item.patch)+"　");
          pdfText(line,"button","原譜で確認").onclick=()=>{
            job.focusCorrection=item.row;
            pdfEl("Proof").click();
          };
        }
      }
      const link=pdfText(content,"a","判定別の集計と候補を保存（JSON）");
      link.href=url;link.download="feedback-"+job.id+".json";
    }catch(err){content.textContent=err.message;}
  };
}
