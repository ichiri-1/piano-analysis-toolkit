function number(id){return Math.min(BARS,Math.max(1,Math.floor(+$(id).value)||1))}
$('start').onclick=play;$('seek').oninput=e=>setpos(+e.target.value);$('home').onclick=()=>{$('loop').checked=false;setpos(0)}
$('go').onclick=()=>{$('loop').checked=false;setpos((number('bar')-1)*48)}
$('jump').onchange=e=>{$('bar').value=e.target.value;$('go').click()}
$('loop').onchange=()=>{if($('loop').checked)setpos((number('from')-1)*48)}
for(const el of [...hands,$('sound')])el.onchange=reset;
$('speed').oninput=()=>{let v=+$('speed').value;tempo=BPM/5*v/100;$('rate').textContent=v+'% · '+Math.round(tempo*5)+' BPM';reset()};$('speed').oninput()
document.onkeydown=e=>{if(document.querySelector('dialog[open]')||$('wkDialog').open||$('settings').open||/INPUT|SELECT|BUTTON/.test(e.target.tagName))return;if(e.key==='Escape')big(false);if(e.code==='KeyF')$('full').click();if(e.code==='Space'){e.preventDefault();play()}if(e.key==='ArrowRight')setpos(pos+48);if(e.key==='ArrowLeft')setpos(pos-48)}
const chords=[]
const sharp='C C♯ D D♯ E F F♯ G G♯ A A♯ B'.split(' '),flat='C D♭ D E♭ E F G♭ G A♭ A B♭ B'.split(' '),scale=[0,2,4,5,7,9,11],roots='CDEFGAB',steps=['R','m2','2','m3','3','4','d5','5','m6','6','m7','7'],degrees=['I','♯I','II','♭III','III','IV','♯IV','V','♭VI','VI','♭VII','VII'];
function norm(s){return s.replaceAll("#","♯").replaceAll("b","♭")}
function concertKey(t){return norm(song.keys.findLast(r=>(r[0]-1)*48<=t)[1])} function local(t){return mod(rootOf(concertKey(t)))}
function shift(t){return $('key').value==='w'?0:local(t)+Number($('key').value)}
function mod(x){return (x%12+12)%12}
function namesAt(t){if($('key').value==='0'&&concertKey(t)==='F♯')return sharp;return [1,3,5,6,8,10].includes(mod(shift(t)))?flat:sharp}
function note(n,t){return namesAt(t)[mod(n)]}
function rootOf(ch){return scale[roots.indexOf(ch[0])]+(ch[1]==='♭'?-1:ch[1]==='♯'?1:0)}
function prettyQuality(q){return q==='maj♭5'||q==='♭5'?'(♭5)':q}
function roman(s){let [v,b]=s.split('/');return (v.startsWith('G♭')?'♭V':v.startsWith('G♯')?'♯V':degrees[mod(rootOf(v))])+prettyQuality(v.slice(/[♭♯]/.test(v[1])?2:1))+(b?'/'+((b==='G♯'||(b==='A♭'&&/^E(7|maj7)?$/.test(v)))?'♯V':degrees[mod(rootOf(b))]):'')}
function chordName(s,t){return s.split('/').map(v=>note(rootOf(v)+shift(t),t)+prettyQuality(v.slice(/[♭♯]/.test(v[1])?2:1))).join('/')}
function deg(n,ch,t){const z=chordKeys(ch,t)[mod(n)];return z?z.name:steps[mod(n-shift(t)-rootOf(ch))]}
function at(t){let lo=0,hi=chords.length;while(hi-lo>1){let m=(lo+hi)>>1;if(chords[m][0]<=t)lo=m;else hi=m}return lo}
function interval(n,ch,t){
 const bass=$('notation').value==='bass'&&ch.includes('/')
 const ref=bass?ch.split('/')[1]:ch
 const v=deg(n,ref,t)
 return bass&&v==='R'?'1':v
}
function label(n,t){if($('notation').value==='none')return '';if($('notation').value==='bass')return interval(n,chords[at(t)][1],t);return $('notation').value==='degree'?deg(n,chords[at(t)][1],t):$('notation').value==='key'?['1','m2','2','m3','3','4','♯4','5','m6','6','m7','7'][mod(n-shift(t))]:['ド','ド♯','レ','レ♯','ミ','ファ','ファ♯','ソ','ソ♯','ラ','ラ♯','シ'][mod(n)]}
function setText(id,value){const el=$(id);if(el.textContent!==value)el.textContent=value}
function showHarmony(){
 const tr=local(pos)>5?local(pos)-12:local(pos),rec=(tr>0?'＋':'')+tr;
 if($('zoomHint'))setText('zoomHint',($('key').value==='w'?'白鍵版':'運指 '+note(shift(pos),pos))+' ／ 実音 '+(concertKey(pos))+($('key').value==='w'?'':mod(shift(pos))===0?'　ハ長調':'　ハ長調は'+rec));
 const shiftValue=-Number($('key').value)
 const menuKey=$('key')
 if(menuKey.dataset.atKey!==concertKey(pos)||menuKey.firstElementChild?.dataset.fresh!=='1'){
  menuKey.dataset.atKey=concertKey(pos)
  for(const o of menuKey.options){
   o.dataset.fresh='1'
   if(!/^[+−-]?\d+\s*｜\s*[A-G][♯♭#b]?$/.test(o.textContent))continue
   const n=Number(o.value),k=mod(local(pos)+n)
   o.textContent=(n<0?'+':'')+(-n)+' ｜ '+(n===0?concertKey(pos):flat[k])
  }
 }
 setText('keyboardInfo','運指 '+note(shift(pos),pos)+' ／ 実音 '+concertKey(pos))
 const ix=at(pos),ch=chords[ix][1];let j=ix+1;while(j<chords.length&&chords[j][1]===ch&&shift(chords[j][0])===shift(pos))j++;
 const next=chords[j];setText('now',roman(ch)+'  ·  '+chordName(ch,pos));if($('upcoming'))setText('upcoming',next?'次　'+roman(next[1])+'  '+chordName(next[1],next[0]):'終止');setText('keyNow','現在 '+note(shift(pos),pos)+'メジャー');setText('then',next?'次  '+chordName(next[1],next[0])+'  ('+roman(next[1])+')  ·  第'+(1+Math.floor(next[0]/48))+'小節':'終止');
 for(let l=0;l<=1;l++){
 const ns=data.filter(e=>e[0]<=pos&&e[1]>=pos&&e[3]===l).sort((a,b)=>a[2]-b[2])
 const markup=hands[l].checked?ns.map(e=>'<span style="color:'+paintRole(e)+'">'+star(e)+note(e[2],pos)+'('+interval(e[2],ch,pos)+')</span>').join('  ')||'—':'オフ'
 const voice=$('voice'+l)
 if(voice._last!==markup){voice.innerHTML=markup;voice._last=markup}
}
}
const completeNotes=data
let stage=5
