function matchKey(n){return $('anyOct').checked?mod(n):n}
function checkSet(){
 const got=new Set([...fresh].map(matchKey)),need=new Set(targets.map(matchKey))
 return {missing:targets.filter(n=>!got.has(matchKey(n))),wrong:[...fresh].filter(n=>!need.has(matchKey(n)))}
}
function promptNotes(){
 if(!waiting)return
 let {missing,wrong}=checkSet()
 const label=ns=>[...new Set(ns.map(n=>$('anyOct').checked?sharp[mod(n)]:pitchText(n)))].join('  ')
 $('goalNotes').textContent=targets.length?'あと  '+(label(missing)||'余分な音を離す')+(wrong.length?'　× '+wrong.map(pitchText).join(' '):''):'この範囲に音がありません。左右の選択を確認'
 $('goalNotes').style.color=wrong.length?'#ff9b8b':'#88e9d4'
}
let calibrating=false,trim=0
const heldInputs=new Map()
function offset(){return ($('key').value==='w'?0:Number($('key').value))+trim}
function linkInfo(){
 const delta=offset()
 $('align').disabled=!port
 $('align').textContent=calibrating?'調整を中止':'中央ドで調整'
 $('linkInfo').textContent=calibrating?'中央のドを1回弾いてください':(trim?'手動補正 '+(delta>0?'+':'')+delta+' 半音':'MX61本体も'+(delta<0?'＋':'')+(-delta))
}
$('align').onclick=()=>{calibrating=!calibrating;clearKeys();linkInfo()}
linkInfo()
function liveText(){
 $('played').textContent=down.size?'●  '+([...down].sort((a,b)=>a-b).map(pitchText).join('  ')||'—'):''
}
function clearKeys(){pedDown.clear();wipe();heldInputs.clear();down.clear();fresh.clear();liveText();promptNotes()}
function endWait(msg){
 if(waiting&&melodyGuideStage())reset()
 if(waiting)wipe();waiting=false;targets=[];fresh.clear();$('waitMode').checked=false;$('start').textContent=playing?'Ⅱ 一時停止':'▶ 再生'
 $('goalNotes').textContent=msg;$('goalNotes').style.color=''
}
function seekGoal(t){
 fresh.clear()
 let loop=$('loop').checked,[a,b]=bounds()
 const findAt=start=>data.find(e=>e[0]>=start&&e[0]<b&&hands[e[3]].checked)
 let event=findAt(Math.max(t,a))||(loop&&findAt(a))
 if(!event){
 if(loop){pos=a;reset()}targets=[]
 if(!loop&&hands.some(el=>el.checked)){endWait('最後まで弾きました');return}
 promptNotes();return
 }
 if(event[0]<pos||loop&&t>pos&&event[0]===pos)wipe();pos=event[0];studio?.goal();pre=0;reset()
 targets=[...new Set(data.filter(e=>e[0]===pos&&hands[e[3]].checked).map(e=>e[2]))].sort((a,b)=>a-b)
 promptNotes()
}
function beginWait(){
 if(!port)return
 if(melodyGuideStage()&&guideEnabled)audio()
 if(playing)play()
 if(get('loop')&&exact)pos=exact[0];wipe();waiting=true;$('waitMode').checked=true;$('start').textContent='▶ 自動再生'
 seekGoal(pos>=END?0:pos)
}
const pedDown=new Set()
let pedPast=[],pedStart=null
