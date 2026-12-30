// 登録前の原調・全パートを対象にする。アプリの終端は包含、MIDIは終了時点。
function finalPerformanceCheck(track){
  const problems=[],last=new Map(),expected=new Map(),seen=new Set(),ids=new Map();
  const issue=(t,reason,pitch,row)=>problems.push({tick:t,bar:Math.floor(t/48)+1,reason,pitch,row});
  const review=track.review,ref=review.attackMap||[];
  for(const [t,d,p,h,i,links] of ref){
    expected.set(i+"/"+t,[d,p,h,links]);
    for(const j of links||[])ids.set(j,i);
  }
  for(const [a,d,p,h,,,{pdfRow:i,tieRows:ties=[]}={}] of track.notes){
    const end=a+d,prev=last.get(p);
    if(prev&&prev.end>a)issue(a,prev.t===a?"同時刻の同音":"保持中の同音を再打鍵",p,i);
    if(!prev||prev.end<=end)last.set(p,{t:a,end});
    if(inBarGap(track,a)||inBarGap(track,end-1)||a<(track.pickup||0)||end>48*track.bars)
      issue(a,"小節長・弱起の範囲外",p,i);
    if(Math.floor(a/48)!==Math.floor((end-1)/48)&&!ties.length)issue(a,"小節を越える保持音",p,i);
    const key=i+"/"+a,base=expected.get(key);
    if(i!=null&&ids.has(i))issue(a,"タイ後続音を再打鍵",p,i);
    if(ref.length){
      if(!base)issue(a,"新規または移動した打鍵",p,i);
      else if(seen.has(key))issue(a,"同じ解析行から複数回打鍵",p,i);
      else if(d!==base[0]||p!==base[1]||h!==base[2]||JSON.stringify(ties)!==JSON.stringify(base[3]))
        issue(a,base[3]?.length?"タイの音価・接続・手を再確認":"下書き作成後の変更",p,i);
    }
    seen.add(key);
  }
  for(const [t,,p,,i] of ref)if(!seen.has(i+"/"+t))issue(t,"削除または移動した打鍵",p,i);
  const source=track.notes.map(([t,len,p,h,v])=>[t,t+len-1,p,h,v,p]);
  const {bytes}=encodePerformance(track,source,[],true,true);
  const {tracks,header}=parseMidi(bytes);
  const scale=header.ticksPerBeat/12,units=t=>Math.round(realTick(Math.min(t,track.bars*48),track)*scale);
  const events=expressNotes(source,track);
  const counts=new Map(),midi=[];
  function count(key,delta){
    const k=key.join("/");counts.set(k,(counts.get(k)||0)+delta);
  }
  for(const [a,b,p,h,v] of events){
    count([units(a),"on",h,p,v],1);
    count([units(b+1),"off",h,p],1);
  }
  const changes=expressionClock(track).changes;
  for(const [t,bpm] of changes.length?changes:[[0,track.bpm]])
    count([units(t),"tempo",Math.round(60000000/bpm)],1);
  const channels=new Set([0,1]);
  for(const stream of tracks)for(const e of stream)if(e.type==="noteOn")channels.add(e.channel);
  for(const e of track.scoreExpression||[])if(e.kind==="pedal")for(const h of channels){
    count([units(e.tick),"pedal",h,127],1);
    count([units(e.end),"pedal",h,0],1);
  }
  let on=0,off=0;
  const active=new Set();
  for(const [index,stream] of tracks.entries()){
    let t=0;
    for(const e of stream){
      t+=e.deltaTime;
      const key=e.channel+"/"+e.noteNumber;
      if(e.type==="noteOn"){
        if(active.has(key))count([t,"overlap",e.channel,e.noteNumber],-1);
        active.add(key);
        on++;count([t,"on",index-1,e.noteNumber,e.velocity],-1);
      }
      if(e.type==="noteOff"){
        if(!active.delete(key))count([t,"orphan",e.channel,e.noteNumber],-1);
        off++;count([t,"off",index-1,e.noteNumber],-1);
      }
      if(e.type==="controller"&&e.controllerType===64)count([t,"pedal",e.channel,e.value],-1);
      if(e.type==="setTempo")count([t,"tempo",e.microsecondsPerBeat],-1);
    }
  }
  for(const [key,n] of counts)if(n){
    const [at,kind,ch,p,v]=key.split("/");
    const tick=gridTick(Number(at)/scale,track);
    midi.push({tick,bar:1+Math.floor(tick/48),kind,channel:ch,number:p,velocity:v,count:n});
  }
  const summary={attacks:source.length,playback:events.length,on,off,midiDiff:midi.reduce((s,e)=>s+Math.abs(e.count),0),
    warnings:problems.length,unplaced:review.omittedCount??null};
  return {summary,problems,midi,analysis:review.pdfAnalysisId,version:review.correctionVersion||0,comparison:review.comparisonId};
}

const finalDialog=mk("dialog","mxCheckDesk");
document.body.append(finalDialog);
function inspectDraft(){
  const result=finalPerformanceCheck(prepare(o)),s=result.summary;
  finalDialog.replaceChildren();
  const header=pdfText(finalDialog,"header");
  pdfText(header,"b","演奏データの最終検証");
  const close=pdfText(header,"button","閉じる");
  close.id="mxCheckClose";close.onclick=()=>finalDialog.close();
  pdfText(finalDialog,"p","下書き "+s.attacks+" 音 ／ 演奏 "+s.playback+" 音 ／ Note On "+s.on+"・Off "+s.off+
    " ／ MIDI差分 "+s.midiDiff+" 件").id="mxCheckSummary";
  pdfText(finalDialog,"p","原調・両手・選択した演奏記号を含むMIDIを読み戻し、発音・終了・強さ・速度・ペダルを照合しました。差分は不足と余分なイベントの合計です。");
  pdfText(finalDialog,"p","下書き作成時の未配置 "+(s.unplaced??"不明")+" 音 ／ 打鍵の変更・要確認 "+s.warnings+" 件。意図した変更や別声部の同音も含みます。");
  const list=pdfText(finalDialog,"ol");
  for(const e of [...result.problems,...result.midi].sort((a,b)=>a.tick-b.tick)){
    const line=pdfText(list,"li");
    const b=pdfText(line,"button","第"+e.bar+"小節　"+(e.reason||"MIDI "+e.kind+(e.count>0?" 不足":" 余分"))+
      (e.pitch?"　"+pitchName(e.pitch):"")+(e.row!=null?"　#"+e.row:""));
    b.onclick=()=>{
      finalDialog.close();
      select(Math.max(0,o.chords.findLastIndex(c=>c[0]<=e.tick)));
    };
  }
  const download=pdfText(finalDialog,"button","検証結果を保存（JSON）");
  download.onclick=()=>{
    const a=document.createElement("a");
    a.download="performance-check.json";
    a.href=URL.createObjectURL(new Blob([JSON.stringify(result)],{type:"application/json"}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  finalDialog.showModal();
}
click("FinalCheck",inspectDraft);
