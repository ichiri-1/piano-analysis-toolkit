function verifySong(o){
 const check=(q,msg)=>{if(!q)throw Error(msg)},num=(n,l,h)=>Number.isInteger(n)&&n>=l&&n<=h,arr=Array.isArray,str=x=>typeof x==='string'&&x.trim().length&&x.length<=80
 check(o&&[1,2].includes(o.version)&&str(o.title)&&num(o.bars,1,2000)&&num(o.bpm,20,400),'version、title、bars、bpm を確認してください')
 let end=o.bars*48
 for(const [key,max] of [['keys',2000],['sections',2000],['chords',12000],['notes',60000],['groups',2000]]){
 if(key==='groups'&&o.groups===undefined)continue
 const rows=o[key]
 check(arr(rows)&&rows.length<=max&&(key==='groups'||rows.length),key+' の配列を確認してください')
 let last=-1
 for(const r of rows){
 check(arr(r),key+' の各行は配列です')
 let [a,b,c,d,v,lead]=r
 check(a>last||key==='notes'&&a===last,key+' は開始順で指定してください')
 last=a
 if(key==='notes')check(num(a,0,end-1)&&num(b,1,end-a)&&num(c,21,108)&&(d===0||d===1)&&num(v,1,127)&&(lead===undefined||typeof lead==='boolean'),'notes の音高、長さ、手、強さ、主旋律指定を確認してください')
 if(key==='chords')check(num(a,0,end-1)&&str(b)&&/^[A-G][♯♭#b]?(?:maj|m|dim|aug|ø|sus|add|[0-9♯♭#b])*(?:\/[A-G][♯♭#b]?)?$/.test(b),'chords のコード名を確認してください')
 if(key==='keys'||key==='sections')check(num(a,1,o.bars)&&str(b)&&(key==='sections'||/^[A-G][♯♭#b]?$/.test(b)),key+' の小節・名称を確認してください')
 if(key==='groups')check(num(a,0,end-1)&&num(b,a+1,end)&&str(c)&&c.length<=18,'groups の開始・終了・名称を確認してください')
 }}
 check(o.keys[0][0]===1&&o.sections[0][0]===1&&o.chords[0][0]===0,'調・区間は第1小節、コードは0から開始してください')
 let edges=new Set(o.chords.map(r=>r[0]).concat(end))
 for(let [m] of o.keys)check(edges.has((m-1)*48),'転調位置にコードが必要です')
 let prev=0
 for(let [a,b]of o.groups||[]){check(prev<=a&&edges.has(a)&&edges.has(b)&&!o.keys.some(([m])=>(m-1)*48>a&&(m-1)*48<b),'進行の重複・境界・転調を確認してください');prev=b}
 return o
}
function saveSong(){
 let o=rawSong
 let a=mk('a','');a.href=URL.createObjectURL(new Blob([JSON.stringify(o)],{type:'application/json'}));a.download=o.title+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function absoluteChord(ch,change){return ch.split('/').map(z=>{
 const pc=mod(rootOf(z)+change),q=z.slice(/[♭♯]/.test(z[1])?2:1)
 return (pc===8&&(q==='maj♭5'||ch.includes('aug/'))?'G♯':flat[pc])+q
 }).join('/')}
function prepare(input){
 verifySong(input)
 if(input.scoreExpression)checkExpression(input)
 if(input.shortBar!=null&&(!Number.isInteger(input.shortBar)||input.shortBar<1||input.shortBar>input.bars))throw Error('短縮小節を確認')
 if(input.shortBarTicks!=null&&(!input.shortBar||![24,36].includes(input.shortBarTicks)))throw Error('短縮小節の長さを確認')
 if(input.shortBarTicks===36 && (input.notes.some(([t])=>inBarGap(input,t))||input.chords.some(([t])=>inBarGap(input,t))))throw Error('短縮小節の空き部分に音符やコードを配置できません')
 if(input.pickup!=null&&(!Number.isInteger(input.pickup)||input.pickup<0||input.pickup>47))throw Error('弱起を確認')
 const end=input.bars*48,ok=(x,msg)=>{if(!x)throw Error(msg)}
 const tick=t=>Number.isInteger(t)&&t>=0&&t<=end
 ok(!input.meter||JSON.stringify(input.meter)==='[4,4]','4/4 拍子に対応')
 if(input.white)ok(Array.isArray(input.white.pitches)&&Array.isArray(input.white.chords),'白鍵データの形式を確認')
 const merged=[],last=new Map()
 for(const [i,r] of input.notes.entries()){
  const [t,len,p,h,v,lead,meta]=r,id=h+'/'+p
  if(meta!=null){
   if(meta.nonChord!=null)ok(typeof meta.nonChord==='string'&&meta.nonChord.length<=64,'非和声音の注記を確認')
   ok(typeof meta==='object'&&!Array.isArray(meta),'音符の付加情報を確認')
   ok(!meta.role||['lead','inner','bass','counter','accomp'].includes(meta.role),'役割を確認')
   ok(!meta.attack||['tie','hit'].includes(meta.attack),'打鍵指定を確認')
   if(meta.spelling!=null)ok(typeof meta.spelling==='string'&&/^[A-G][♯♭#b]?$/.test(meta.spelling)&&mod(rootOf(norm(meta.spelling)))===mod(p),'音名と音高が不一致')
  }
  if(meta?.attack==='tie'){
   const prev=last.get(id)
   ok(prev&&prev[0]+prev[1]===t,'第'+(1+Math.floor(t/48))+'小節のタイが同じ手・同音の直前音につながりません')
   prev[1]+=len
  }else{const copy=r.slice();last.set(id,copy);merged.push(copy)}
 }
 const o={...input,notes:merged}
 if(o.artMarks!=null)ok(typeof o.artMarks==='object'&&!Array.isArray(o.artMarks),'奏法記号を確認')
 for(const k of ['pedal','dynamics','ramps','boost','rolls','sheets','analysis','options'])if(o[k]!=null)ok(Array.isArray(o[k]),k+' は配列')
 for(const [k,len] of Object.entries({pedal:2,dynamics:2,ramps:3,boost:2,rolls:3})){
  let prior=-1
  for(const r of o[k]||[]){
   ok(Array.isArray(r)&&r.length===len&&r.every(Number.isFinite),k+' の数値を確認')
   const [a,b,c]=r
   if(k==='pedal')ok(tick(a)&&a>=prior&&[0,1].includes(b),'ペダル位置・順序を確認')
   if(k==='rolls')ok(tick(a)&&tick(b)&&a<b&&[0,1,2].includes(c),'アルペジオ範囲を確認')
   if(k==='ramps')ok(a<b,'強弱範囲を確認')
   prior=a
  }
 }
 if(o.dynamics?.length)ok(o.dynamics[0][0]===1,'強弱は1小節から指定')
 if(o.artMarks)for(const [k,v] of Object.entries(o.artMarks))ok(/^\d+\/[01]$/.test(k)&&[0,1,2,3].includes(v),'奏法記号を確認')
 const edges=new Set(o.chords.map(e=>e[0]))
 for(const x of o.analysis||[]){
  ok(edges.has(x.tick)&&(x.confidence==null||Number.isFinite(x.confidence)&&x.confidence>=0&&x.confidence<=1),'解析位置または確信度が無効')
  ok(x.bass==null||Number.isInteger(x.bass)&&x.bass>=0&&x.bass<=127,'低音はMIDI番号で指定')
  ok(x.tones==null||Array.isArray(x.tones)&&x.tones.every(n=>Number.isInteger(n)&&n>=0&&n<12),'構成音は0〜11')
  ok(x.comment==null||typeof x.comment==='string','注記を確認')
 }
 if(o.white){
  ok(merged.length===o.white.pitches.length&&o.white.pitches.every(n=>Number.isInteger(n)&&n>=12&&n<=108),'白鍵版の音数または音域が不一致')
  verifySong({...o,chords:o.white.chords,groups:o.white.groups})
 }
 if(o.options)for(const entry of o.options)ok(Array.isArray(entry)&&entry.length===2&&entry.every(x=>typeof x==='string'),'移調選択肢を確認')
 const used=new Set()
 for(const [page,bars,png,ratio] of o.sheets||[]){
  ok(Number.isInteger(page)&&Array.isArray(bars)&&typeof png==='string'&&png.startsWith('iVBOR')&&Number.isFinite(ratio)&&ratio>0,'原譜画像を確認')
  for(const [m,x,w] of bars){ok(Number.isInteger(m)&&m>=1&&m<=o.bars&&!used.has(m)&&Number.isFinite(x)&&Number.isFinite(w)&&x>=0&&w>0&&x+w<101,'原譜の小節位置を確認');used.add(m)}
 }
 ok(!used.size||used.size===o.bars,'原譜は全小節の範囲を指定してください')
 return o
}
const auditDlg=mk('dialog','auditDlg')
main.append(auditDlg)
auditDlg.innerHTML='<header><b>楽曲の点検</b><button id="auditClose">閉じる</button></header><div id="totals"></div><p>鍵域外は MX61 の C2〜C7 を基準にした音数です。省略候補には意図的に省いた音も含みます。下の行を押すと移動します。</p><div id="findings"></div>'
$('auditClose').onclick=()=>auditDlg.close()
$('io').append(btn('auditOpen','点検結果',()=>{
 dlg.close()
 const box=$('totals')
 box.replaceChildren()
 for(const label of ['段階','音数','要確認','鍵域外'])box.append(mk('b','',label))
 for(const line of summaries)for(const v of Object.values(line))box.append(mk('span','',String(v)))
 const pane=$('findings');pane.replaceChildren()
 for(const {t,kind,msg,actual} of issues.slice(0,500)){
  const row=btn('','',()=>{auditDlg.close();if(playing)play();cancelLoop();setpos(t)})
  row.append(mk('b','',Math.floor(t/48)+1+' 小節　'+kind),mk('span','',msg),mk('small','','演奏音　'+actual))
  pane.append(row)
 }
 if(issues.length>500)pane.append('先頭500件を表示しています。')
 if(!issues.length)pane.textContent='自動点検で該当箇所はありません。'
 auditDlg.showModal()
}))
const saveAudit=btn('saveAudit','点検結果を保存',()=>{
 const report={title:song.title,shift:$('key').value,stages:summaries,findings:issues.map(x=>({...x,bar:Math.floor(x.t/48)+1,tickInBar:x.t%48}))}
 const a=mk('a','');a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));a.download=song.title+'_点検.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
})
$('totals').after(saveAudit)

function install(o){
 const raw=o||defaultSong,prepared=prepare(raw)
 takes?.changeSong();studio?.save();if(playing)play();endWait('');clearKeys();cancelLoop();cache.clear()
 rawSong=raw;song=prepared;BARS=song.bars;END=BARS*48;BPM=song.bpm;keyBars=song.keys.map(r=>r[0]-1)
 original=song.notes.map(([a,len,n,l,v])=>[a,a+len-1,n,l,v])
 stage=5;data=completeNotes;data.length=0;for(const e of original)data.push(e.slice())
 sounding.length=0;pos=song.pickup||0;shown=rowIndex=-1;signature=''
 sheets=song.sheets||[];byBar.length=0
 sheets.forEach(([,bars],i)=>bars.forEach(([m])=>byBar[m]=i))
 $('marks').replaceChildren();$('score').removeAttribute('src');$('sheetid').textContent=''
 pedalMarks=song.pedal||[];artMarks=song.artMarks||{};dynamics=song.dynamics?.length?song.dynamics:[[1,0]]
 ramps=song.ramps||[];boost=song.boost||[];rolls=song.rolls||[]
 $('jump').replaceChildren();for(const [m,title]of song.sections)$('jump').add(new Option(title,m))
 $('key').replaceChildren()
 const labels=new Map(song.options||[])
 const shifts=[...new Set([...keyBars.map(m=>-local(m*48)).map(n=>n< -5?n+12:n),0,1,2,3,4,5,6,7,-1,-2,-3,-4])]
 for(const v of shifts)if(original.every(r=>r[2]+v>=12&&r[2]+v<=108))$('key').add(new Option(labels.get(String(v))||((v<0?'+':'')+(-v)+' ｜ '+flat[mod(local(0)+v)]),v))
 if(song.white)$('key').add(new Option('全曲白鍵（簡略）','w'))
 $('key').value=Array.from($('key').options).some(x=>x.value===String(song.defaultShift))?song.defaultShift:'0'
 $('key').title='本体と同じ移調値を選択'
 const ranges=$('keyRanges');ranges.replaceChildren()
 const hints=[]
 for(let i=0;i<keyBars.length;i++){
  const m=keyBars[i]+1,n=keyBars[i+1]||BARS
  const opt=Array.from($('key').options).find(x=>x.value!=='w'&&mod(local((m-1)*48)+Number(x.value))===0)
  if(!opt)continue
  const label=(Number(opt.value)<0?'+':'')+(-Number(opt.value))+' ｜ '+m+'〜'+n+'小節'
  ranges.append(btn('',label,()=>moveKey(opt.value,m)));hints.push(label)
 }
 $('keyHelp').textContent='ハ長調の運指（臨時記号を除く）　'+hints.join('　')
 $('scoreHelp').textContent=song.help||'タイは保持、同音の新しい打鍵は別に判定します。'
 $('section').innerHTML=$('jump').innerHTML
 $('view').disabled=!sheets.length
 $('pedal').closest('label').hidden=!pedalMarks.length
 topTitle.textContent=song.title;document.title=song.title+' ｜ 和声スタジオ'
 for(let id of ['bar','from','to','where']){$(id).max=BARS;$(id).value=id==='to'?Math.min(BARS,4):1}
 $('seek').max=END;$('speed').oninput();$('key').onchange();applyLayout();$('msg').textContent='';dlg.close();studio?.load()
}
pickJSON.onchange=async()=>{try{let f=pickJSON.files[0];if(!f)return;if(f.size>36000000)throw Error('36 MB 以下のファイルを選択してください');install(JSON.parse(await f.text()))}catch(e){$('msg').textContent='読み込みエラー　'+e.message}finally{pickJSON.value=''}}
install(null)
