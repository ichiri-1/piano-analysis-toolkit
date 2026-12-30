const stageTitles=['','コード練習','骨格練習','伴奏練習','和音練習','完全演奏','内声練習']
const stageDialog=mk('dialog','stageDialog')
stageDialog.setAttribute('aria-label','段階別練習')
main.append(stageDialog)
stageDialog.innerHTML='<header><strong>段階別練習</strong><button type="button" id="closeStages">閉じる</button></header><div class="stageRow stageLabels"><span>練習内容</span><span>左手</span><span>右手</span></div>'
$('closeStages').onclick=()=>stageDialog.close()
const stageButton=btn('stageButton','',()=>{stageDialog.showModal();stageRows[stage].focus()})
stageButton.title='段階別練習を選択'
$('info').insertBefore(stageButton,$('now'))
const stageRows=[null]
for(let i=1;i<=6;i++){
 const row=btn('stage'+i,'',()=>{if(stage!==i)changeStage(i);stageDialog.close()})
 row.className='stageRow'
 row.innerHTML='<strong>'+i+'　'+stageTitles[i]+'</strong><span>'+(['','ベース','ベース','原譜','ベース','原譜','原譜'][i])+'</span><span>'+(['','基本和音','主旋律','主旋律','原譜','原譜','主旋律以外'][i])+'</span>'
 stageDialog.append(row);stageRows.push(row)
}
const scoreSwitch=mk('label','scoreSwitch')
scoreSwitch.innerHTML='<input type="checkbox" id="asWritten" checked> ① 原譜準拠の和音練習'
stageRows[1].after(scoreSwitch)
$('asWritten').onchange=()=>{if(stage===1)changeStage(1);else updateStageText()}
const guideLabel=mk('label','guideLabel')
guideLabel.innerHTML='<input id="guideOn" type="checkbox" checked> ①・⑥ 主旋律を自動再生'
stageDialog.append(mk('p','','⑥ は主旋律を除き、分散和音や単音も原譜のタイミングで弾きます。右手だけで練習するには左手をオフにしてください。'))
stageDialog.append(guideLabel,mk('small','guideHelp','主旋律は判定対象外です。「正解で進む」では正解すると次の打鍵位置までの旋律が流れます。'))
$('guideOn').onchange=()=>{
 guideEnabled=$('guideOn').checked
 if(melodyGuideStage()){if(guideEnabled&&waiting)audio();reset();updateStageText()}
}
function updateStageText(){
 const strict=get('asWritten')
 stageTitles[1]=strict?'原譜和音':'基本コード'
 stageRows[1].firstChild.textContent='1　'+stageTitles[1]
 stageRows[1].children[1].textContent=strict?'原譜の低音':'ベース'
 stageRows[1].lastChild.textContent=strict?'原譜の構成音':'基本和音'
 guidance.textContent=strict?'①は演奏データの低音と和音を抜き出し、分散音をまとめます。原譜にない音は補いません。低音が重なる時はMX61の範囲を優先。一部はオクターブ自由の利用を推奨。チェックを外すと理論上の基本コード。':'①は推定コードから基本和音を生成。原譜で省略された音を補う場合があります。'

 stageButton.textContent='練習 '+stage+' · '+stageTitles[stage]+(melodyGuideStage()&&guideEnabled&&guideNotes.length?' ♪':'')
}
const guidance=mk('p','stageGuide')
stageDialog.append(guidance)
stageDialog.append(mk('p','','切替時は今の小節の頭から。反復範囲・速度・左右の選択は維持します。原譜と楽曲JSONは完全版のまま、MIDI書き出しには選んだ段階を反映します。'))
function changeStage(i){
 stage=i
 if(melodyGuideStage()&&waiting&&guideEnabled)audio()
 const start=Math.max(bounds()[0],Math.floor((pos>=END?END-1:pos)/48)*48)
 buildStage();wipe();fresh.clear();pos=start;pre=0;reset()
 if(waiting)seekGoal(start)
 showHarmony()
}
// Choose close inversions without changing the harmonic bass.
function basicVoicing(ch,a,previous){
 const tones=Object.entries(chordKeys(ch,a)).filter(([,z])=>z.rank<4)
 const ids=tones.filter(([,z])=>tones.length<=3||z.rank!==2||z.name!=='5').map(([p])=>+p)
 let best=[],cost=Infinity
 for(const pc of ids){
  for(let low=48+mod(pc);low<=68;low+=12){
   const shape=ids.map(p=>low+mod(p-low)).sort((a,b)=>a-b)
   if(shape.at(-1)>77)continue
   const center=(low+shape.at(-1))/2
   const distance=shape.reduce((s,n,i)=>s+Math.abs(n-(previous[i]??n)),0)
   const score=distance+Math.abs(center-63)*1.35+(shape.at(-1)-low)*.65
   if(score<cost){cost=score;best=shape}
  }
 }
 return best
}
// Reduce a score slice to a bass and a playable right-hand shape.
// Keep pitches, octave and sounding MIDI number from the source note.
function scoreShape(notes,ch,a){
 const tones=chordKeys(ch,a)
 const low=notes.filter(e=>e[3]).sort((x,y)=>x[0]-y[0]||x[2]-y[2])
 const bass=low.find(v=>v[0]===low[0][0]&&v[2]>=36&&v[2]<=96&&mod(v[2])===mod(low[0][2]))||low[0]
 const candidates=notes.filter(e=>!e[3]&&(!bass||e[2]>bass[2]))
 const first=candidates[0]?.[0]
 const selected=new Map()
 for(const e of candidates){
  const pc=mod(e[2]),z=tones[pc]
  if(!z&&e[0]!==first)continue
  if(selected.has(pc))continue
  if(!z&&candidates.some(v=>v[0]===first&&tones[mod(v[2])]))continue
  if(e[0]!==first&&(selected.size>=3||e.lead&&z?.rank===4))continue
  selected.set(pc,e)
 }
 let pool=[...selected.values()].sort((x,y)=>x[2]-y[2]),best=[],score=-1
 for(const base of pool){
  const block=pool.filter(e=>e[2]>=base[2]&&e[2]-base[2]<=12)
  const rank=e=>(e[0]===first?20:0)+(tones[mod(e[2])]?9:0)-(tones[mod(e[2])]?.rank??4)
  const shape=block.sort((x,y)=>rank(y)-rank(x)).slice(0,4)
  const weight=shape.reduce((n,e)=>n+rank(e),0)
  if(weight>score){score=weight;best=shape}
 }
 return [bass,...best].filter(Boolean)
}
function buildStage(){
 signature=''
 const src=completeNotes
 const hasMelody=src.some(e=>e.lead)
 const noInner=!hasMelody||!src.some(e=>!e.lead&&!e[3])
 if((!hasMelody&&(stage===2||stage===3))||(stage===6&&noInner))stage=5
 guideNotes=melodyGuideStage()?src.filter(e=>e.lead).map(e=>[...e.slice(0,6),true]):[]
 $('guideOn').disabled=!hasMelody
 updateStageText()
 stageButton.classList.toggle('reduced',stage!==5)
 for(let i=1;i<=6;i++){
  stageRows[i].setAttribute('aria-pressed',String(stage===i))
  stageRows[i].disabled=(!hasMelody&&(i===2||i===3))||(i===6&&noInner)
 }
 guidance.textContent+=(hasMelody?'主旋律は指定優先。未指定音は右手の最高音から推定。':'この曲には主旋律の指定・推定音がありません。')
 data=arrangements.get(stage===1&&!get('asWritten')?0:stage)||src
}
const arrangements=new Map()
let issues=[],summaries=[],windows=[]
function inspectHarmony(){
 issues=[];windows=[]
 const src=completeNotes, annotations=new Map((song.analysis||[]).map(r=>[r.tick,r]))
 let cursor=0,held=[]
 for(const x of flow){
  const notes=[]
  for(let a=x.a,b;a<x.b;a=b){
   b=Math.min(x.b,(Math.floor(a/48)+1)*48)
   held=held.filter(e=>e[1]>=a)
   const start=cursor
   while(cursor<src.length&&src[cursor][0]<b)cursor++
   const hits=src.slice(start,cursor)
   windows.push({a,b,ch:x.ch,held:held.slice(),hits})
   if(a===x.a)notes.push(...held)
   for(const e of hits){notes.push(e);if(e[1]>=b)held.push(e)}
  }
  const pcs=new Set(notes.map(e=>mod(e[2]))),theory=chordKeys(x.ch,x.a)
  const missing=Object.keys(theory).filter(n=>!pcs.has(+n)).map(n=>note(+n,x.a))
  const actual=[...pcs].map(n=>note(n,x.a)).join('・')||'休符'
  const add=msg=>issues.push({t:x.a,kind:x.name,msg,actual,comment:annotations.get(x.a)?.comment||''})
  const leads=new Map()
  for(const e of notes)if(e.lead&&e[0]>=x.a)leads.set(e[0],(leads.get(e[0])||0)+1)
  if([...leads.values()].some(n=>n>1))add('主旋律が同時に複数指定されています')
  if(pcs.size&&missing.length===Object.keys(theory).length)add('構成音が一つも一致しません')
  else if(missing.length&&pcs.size)add('省略候補 '+missing.join('・'))
  const left=notes.filter(e=>e[3]),first=left[0]?.[0]
  const bass=left.filter(e=>e[0]<=Math.max(x.a,first)).sort((a,b)=>a[2]-b[2])[0]
  if(bass&&x.ch.includes('/')&&mod(bass[2])!==mod(rootOf(x.ch.split('/')[1])+shift(x.a)))add('指定ベースと低音が異なります')
  const meta=annotations.get(x.a)
  if(meta){
   if(meta.confidence!=null&&meta.confidence<.7)add('確信度 '+Math.round(meta.confidence*100)+'%')
   if(meta.bass!=null&&meta.bass!==bass?.[5])add('解析ベースと実音に差があります')
   if(meta.tones?.some(p=>!notes.some(e=>mod(e[5])===p)))add('解析上の構成音が不足')

  }
 }
}
function arrange(mode){
 if(mode===6)return completeNotes.filter(e=>!e.lead)
 if(mode===5)return completeNotes
 if(mode===3)return completeNotes.filter(e=>e.lead||e[3])
 const out=mode<2?[]:completeNotes.filter(e=>mode===4?!e[3]:e.lead)
 let previous=[]
 const last=new Map()
 for(const {a,b,ch,hits,held}of windows){
  const sustain=new Set(held.map(e=>e[3]+'/'+e[2]))
  for(const e of held){
   const old=last.get(e[3]+'/'+e[2])
   if(old&&old[1]===a-1)old[1]=Math.min(e[1],b-1)
  }
  if(!hits.length)continue
  function add(n,h,start,real,src){
   const id=h+'/'+n,old=last.get(id)
   if(sustain.has(id)&&!src?.explicit){
    const hit=hits.find(e=>e[2]===n&&e[3]===h)
    if(!hit){if(old&&old[1]>=a)old[1]=Math.min(b-1,held.find(e=>e[2]===n&&e[3]===h)[1]);return}
    start=hit[0]
   }
   if(old&&old[0]===start)return
   if(old&&old[1]>=start)old[1]=start-1
   const item=[start,b-1,n,h,h?66:77,real]
   item.lead=false;item.outside=!chordKeys(ch,start)[mod(n)];item.origin=src
   out.push(item);last.set(id,item)
  }
  if(mode===1){
   const block=scoreShape(hits,ch,a)
   const right=Math.min(...block.filter(e=>!e[3]).map(e=>e[0]))
   for(const e of block)add(e[2],e[3],(e[3]||e.explicit)?e[0]:right,e[5],e)
   for(const e of hits)if(e.explicit&&!block.includes(e)&&!held.some(v=>v[2]===e[2]&&v[3]===e[3]&&v[1]>=e[0])){
    const old=last.get(e[3]+'/'+e[2])
    if(!old||old[0]<e[0])add(e[2],e[3],e[0],e[5],e)
   }
   continue
  }
  const delta=$('key').value==='w'?local(a):-Number($('key').value)
  const t=hits[0][0]
  let bass=36+mod(rootOf(ch.split('/')[1]||ch)+shift(a))
  if(mode!==0&&hits.some(e=>(mode===4?!e[3]:e.lead)&&e[2]<=bass))bass-=12
  if(!held.some(e=>e[3])||hits.some(e=>e[3]&&e[0]===t))add(bass,1,t,bass+delta)
  if(mode===0){
   previous=basicVoicing(ch,a,previous)
   for(const n of previous)add(n,0,t,n+delta)
  }
 }
 return out.sort((a,b)=>a[0]-b[0]||b[3]-a[3]||a[2]-b[2])
}
function analyze(){
 arrangements.clear();summaries=[]
 inspectHarmony()
 for(const [a,b,label] of ($('key').value==='w'?song.white.groups:song.groups)||[]){
  if(song.sections.some(([m])=>a<(m-1)*48&&(m-1)*48<b))issues.push({t:a,kind:label,msg:'セクションをまたぐ進行',actual:'区切りを確認'})
  const pattern=label.trim()
  if(/^[1-7]{3,8}$/.test(pattern)){
   const z=flow.filter(x=>x.a>=a&&x.a<b)
   const digits=z.map(x=>x.digit).join('')
   const compact=z.filter((x,i)=>!i||rootOf(x.ch)!==rootOf(z[i-1].ch)).map(x=>x.digit).join('')
   if((digits!==pattern&&compact!==pattern)||z.some(x=>/aug|dim/.test(x.ch)&&x.digit!==7))issues.push({t:a,kind:label,msg:'進行名と和音を確認',actual:z.map(x=>x.degree).join(' → ')})
  }
 }
 for(const mode of [1,0,2,3,4,5,6]){
  const rows=arrange(mode),before=issues.length,prev=new Map()
  arrangements.set(mode,rows)
  const kind=['基本コード','原譜和音','骨格','伴奏','和音','完全','内声'][mode]
  let outside=0
  for(const e of rows){
   const [t,b,n,h,v,real]=e,id=h+'/'+n
   const report=msg=>issues.push({kind,t,msg,actual:pitchText(n)})
   if(t<0||b<t||b>=END||n<0||n>127||!Number.isFinite(real))report('音域または長さを確認')
   if(prev.get(id)>=t)report('同じ手と鍵盤の発音が重複')
   prev.set(id,b)
   if(mode===1&&(!e.origin||e.origin[2]!==n||e.origin[5]!==real||e.origin[3]!==h))report('原譜にない音')
   if(n<36||n>96)outside++
  }
  if(mode===1){
   const attacks=new Set(rows.map(e=>e[0]+'/'+e[2]+'/'+e[3]))
   for(const e of completeNotes)if(e.explicit&&!attacks.has(e[0]+'/'+e[2]+'/'+e[3]))
    issues.push({kind,t:e[0],msg:'指定された打ち直しがありません',actual:pitchText(e[2])})
  }
  let j=0
  for(const w of windows){
   while(j<rows.length&&rows[j][0]<w.a)j++
   for(let k=j;k<rows.length&&rows[k][0]<w.b;k++){
    const [t,,n,h]=rows[k]
    if(w.held.some(e=>e[2]===n&&e[3]===h&&e[1]>=t)&&!w.hits.some(e=>e[2]===n&&e[3]===h&&e[0]===t))
     issues.push({kind,t,msg:'保持中の再打鍵候補',actual:pitchText(n)})
   }
  }
  summaries.push({kind,count:rows.length,alerts:issues.length-before,outside})
 }
 issues.sort((a,b)=>a.t-b.t)
 $('auditOpen').textContent='点検結果 '+issues.length+'件'
}
c.addEventListener('click',e=>{let y=e.offsetY;let box=hit.find(r=>e.offsetX<r.w&&y>=r.t&&y<r.b);if(box)pick(box.i)})
// Audio remains authoritative. Only interpolate the moving layer between clock samples.
