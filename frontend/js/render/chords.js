function pitch(n){return scale.indexOf(mod(n))}
const shades=['#325a78','#6189a6','#90b2ca','#bfd2e0','#e1ebf2'],cache=new Map()
function contrast(z){return z.rank<2?'white':'#102135'}
function visibleTones(ch,t){
 const all=chordKeys(ch,t)
 if(stage!==1||!get('asWritten'))return all
 const x=flow[current()]
 if(!x)return all
 if(!x.written){
  const pcs=new Set(completeNotes.filter(e=>e[0]<x.b&&e[1]>=x.a).map(e=>mod(e[2])))
  x.written=Object.fromEntries(Object.entries(all).filter(([n])=>pcs.has(+n)))
 }
 return x.written
}
function chordKeys(s,t){
 const root=mod(rootOf(s)+shift(t)),id=s+'@'+root
 if(cache.has(id))return cache.get(id)
 const r={},v=s.split('/')[0].replace(/^[A-G][♭♯]?/,'').replaceAll('b','♭').replaceAll('#','♯'),dim=/dim|ø/.test(v)
 const put=(n,name,rank)=>r[mod(n+root)]={name,rank,color:shades[rank]}
 put(0,'R',0)
 if(v==='5'){put(7,'5',2);cache.set(id,r);return r}
 if(/sus2/.test(v))put(2,'2',1)
 else if(/sus/.test(v))put(5,'4',1)
 else if(dim||/^m(?!aj)/.test(v))put(3,'m3',1)
 else put(4,'3',1)
 if(dim||v.includes('♭5'))put(6,'♭5',2)
 else if(/aug|♯5/.test(v))put(8,'♯5',2)
 else put(7,'5',2)
 const core=v.replace(/(?:add|[♯♭])(9|11|13)/g,'')
 if(/dim7/.test(v))put(9,'d7',3)
 else if(/ø|7|9|11|13/.test(core)) /maj|M/.test(core)&&!v.includes('♭7')?put(11,'7',3):put(10,'m7',3)
 if(/6/.test(v))put(9,'6',3)
 for(const [n,num] of [[2,9],[5,11],[9,13]]){
 if(v.includes('♭'+num))put(n-1,'♭'+num,4)
 else if(v.includes('♯'+num))put(n+1,'♯'+num,4)
 else if((v.includes(num)||num===9&&/11|13/.test(core)||num===11&&/13/.test(core))&&!r[mod(root+n)])put(n,String(num),4)
 }
 cache.set(id,r);return r
}
let flow=[],stamp='',exact=null,anchor=null,selecting=false
function buildFlow(){
 const groups=$('key').value==='w'?song.white.groups:song.groups
 flow=[];stamp=''
 for(const [a,ch] of chords){
 let prev=flow.at(-1)
 if(prev&&prev.ch===ch&&!song.analysis?.some(r=>r.tick===a)&&local(prev.a)===local(a)&&!groups?.some(g=>g[0]===a||g[1]===a))continue
 if(prev)prev.b=a
 flow.push({a,b:END,ch,degree:roman(ch),name:chordName(ch,a),key:note(shift(a),a),digit:scale.indexOf(mod(rootOf(ch)))+1})
 }
 const sections=new Set(Array.from($('jump').options,o=>(+o.value-1)*48))
 const group=(z,pat)=>{
  if(!z.length||z.some(x=>x.group||local(x.a)!==local(z[0].a)))return
  const g={pat,a:z[0].a,b:z.at(-1).b}
  for(const x of z)x.group=g
 }
 if(groups){for(const [a,b,pat] of groups)group(flow.filter(x=>x.a>=a&&x.a<b),pat);return}
 // Unannotated imports: standard major-key patterns with quality checks.
 const shapes=['15634145','15634125','4736251','4536','4561','4516','1564','6415','4156','5641','6451','1645','1625','6251','4365','4565','251','451','456']
 const fits=(x,i)=>{
  const q=x.ch.split('/')[0].replace(/^[A-G][♭♯]?/,'')
  if(i&&sections.has(x.a))return false
  if(x.digit===7)return /^(ø|dim|m7♭5)/.test(q)
  if([2,3,6].includes(x.digit))return /^m(?!aj)/.test(q)&&!q.includes('♭5')
  return !/^(m(?!aj)|dim|aug|ø)/.test(q)&&!/[♯♭]5/.test(q)&&(!/sus/.test(q)||x.digit===5)
 }
 for(let i=0;i<flow.length;i++)for(const pat of shapes){
  const z=flow.slice(i,i+pat.length)
  if(z.map(x=>x.digit).join('')!==pat||!z.every(fits)||z.some(x=>local(x.a)!==local(z[0].a)))continue
  const label=pat==='4536'?'4536 · 王道':pat==='251'?'251 · ツーファイブワン':pat.startsWith('15634')?'カノン系 '+pat:pat
  group(z,z.some(x=>x.ch.includes('sus'))?pat+' · sus':label)
  i+=z.length-1;break
 }
}
function current(){return Math.max(0,flow.findLastIndex(x=>x.a<=pos))}
function star(e){return get('outside')&&!chordKeys(chords[at(pos)][1],pos)[mod(e[2])]?'＊':''}
function assignRoles(){
 let heldRight=[],i=0
 while(i<data.length){
  const t=data[i][0],keyset=chordKeys(chords[at(t)][1],t)
  let j=i
  heldRight=heldRight.filter(e=>e[1]>t)
  while(j<data.length&&data[j][0]===t){if(!data[j][3])heldRight.push(data[j]);j++}
  const high=Math.max(...heldRight.map(e=>e[2]))
  for(;i<j;i++){
   const e=data[i]
   e.explicit=song.notes[i][6]?.attack==='hit';e.role=song.notes[i][6]?.role;e.lead=e.role?e.role==='lead':song.notes[i][5]??(e[3]===0&&e[2]===high)
   e.outside=!keyset[mod(e[2])]
  }
 }
}
function paintRole(e){return $('roles').checked&&e.lead?'#f3cb68':e[3]?'#78aff4':'#b39aed'}
$('show').onclick=()=>$('settings').showModal()
$('close').onclick=()=>$('settings').close()
function big(flag){document.body.classList.toggle('big',flag);$('full').title=flag?'元に戻す':'全画面';$('full').setAttribute('aria-label',$('full').title)}
$('full').onclick=async()=>{
 if(document.fullscreenElement){await document.exitFullscreen();big(false);return}
 if(document.body.classList.contains('big')){big(false);return}
 big(true);try{await document.documentElement.requestFullscreen()}catch{}
}
document.addEventListener('fullscreenchange',()=>big(!!document.fullscreenElement))
function step(dir){
 if(playing)play()
 let p=dir===1?data.find(e=>e[0]>pos+.001&&hands[e[3]].checked):data.findLast(e=>e[0]<pos-.001&&hands[e[3]].checked)
 if(!p)return
 if($('loop').checked){let [a,b]=bounds();if(p[0]<a||p[0]>=b)return}
 audio();setpos(p[0]);for(const e of data)if(e[0]===pos)tone(e,0)
}
$('previous').onclick=()=>step(-1);$('next').onclick=()=>step(1)

let sheets=[]
let shown=-1,rowIndex=-1
const byBar=[]
function here(){return Math.min(BARS,Math.floor(pos/48)+1)}
function jumpTo(m){exact=null;anchor=null;$('loop').checked=false;setpos((Math.min(BARS,Math.max(1,m))-1)*48);shown=-1}
$('section').innerHTML=$('jump').innerHTML
$('section').onchange=e=>jumpTo(+e.target.value)
$('where').onchange=()=>jumpTo(number('where'))
$('where').onkeydown=e=>{if(e.key==='Enter')e.target.blur()}
$('where').onblur=()=>shown=-1
$('prevBar').onclick=()=>jumpTo(here()-1)
$('nextBar').onclick=()=>jumpTo(here()+1)
$('repeat').onclick=()=>{if($('loop').checked){cancelLoop();return}
 $('from').value=$('to').value=here();$('loop').checked=true;$('loop').onchange()}
$('view').onchange=()=>{shown=-1;let v=$('view').selectedIndex;document.body.classList.toggle('roll',v===2);document.body.classList.toggle('large',v===1)}
function syncScore(){
 let m=here(),i=byBar[m],on=$('loop').checked
 const txt=on&&exact&&studio?'↻ '+studio.describe(exact)+' ×':on?'反復解除 '+number('from')+'–'+number('to'):'↻ 小節反復'
 if($('repeat').textContent!==txt){if(!on)$('repeat').title='現在の小節を反復 ／ MIDI画面をドラッグして区間指定';$('repeat').textContent=txt;$('repeat').classList.toggle('on',on)}
 if(m===shown)return
 shown=m
 if(document.activeElement!==$('where'))$('where').value=m
 $('section').value=Array.from($('section').options).filter(o=>o.value<=m).at(-1).value
 if(i==null)return;const [p,bars,png]=sheets[i]
 if(i!==rowIndex&&$('view').selectedIndex!==2){
 rowIndex=i;$('line').style.aspectRatio=sheets[i][3];$('score').src='data:image/png;base64,'+png
 $('sheetid').textContent='原譜  '+p+' / '+sheets.at(-1)[0]+' ページ　・　小節をクリックして移動'
 $('marks').replaceChildren()
 for(const [n,x,w] of bars){
 let b=document.createElement('button');b.style.left=x+'%';b.style.width=w+'%';b.innerHTML='<span>'+n+'</span>';b.title='第'+n+'小節へ';b.onclick=()=>jumpTo(n);$('marks').append(b)
 }}
 Array.from($('marks').children).forEach((b,j)=>b.classList.toggle('active',bars[j][0]===m))
}

let access=null,port=null,waiting=false,sessionNo=0,targets=[],down=new Set(),fresh=new Set()
const pitchText=n=>sharp[mod(n)]+(Math.floor(n/12)-1)
