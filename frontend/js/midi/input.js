function midiEvent({data:bytes}){
 let [cmd,n,v]=bytes,op=cmd&240;if(!calibrating)takes?.input(cmd,n,v)
 if(op===176&&(n===64||n===121)){
 const prev=pedDown.size
 if(n===64&&v>=64)pedDown.add(cmd&15);else pedDown.delete(cmd&15)
 if(!prev&&pedDown.size){if(frozen)wipe();pedStart=tick()}
 if(prev&&!pedDown.size&&pedStart!==null){pedPast.push([pedStart,tick()]);pedStart=null}
 return
 }
 if(op===176&&(n===120||n===123)){clearKeys();return}
 if(op!==144&&op!==128)return
 const id=(cmd&15)*128+n
 if(op===144&&v){
 if(calibrating){
 trim=60-n-($('key').value==='w'?0:Number($('key').value))
 calibrating=false;clearKeys();linkInfo();$('played').textContent='● 中央ドに調整済み';return
 }
 if(heldInputs.has(id))return
 const key=n+offset()
 heldInputs.set(id,key)
 if(down.has(key))return
 down.add(key);if(waiting)fresh.add(key);capture(key,true)
 }else{
 if(!heldInputs.has(id))return
 const key=heldInputs.get(id);heldInputs.delete(id)
 if([...heldInputs.values()].includes(key))return
 capture(key,false);down.delete(key);fresh.delete(key)
 }
 liveText()
 if(!waiting||!targets.length)return
 let r=checkSet();studio?.log(r,bytes)
 if(!r.missing.length&&!r.wrong.length){
 const start=pos,limit=bounds()[1]
 seekGoal(pos+.01)
 guidePhrase(start,waiting&&pos>start?pos:limit)
 }
 else promptNotes()
}
function detach(msg){
 sessionNo++;if(port){port.onmidimessage=null;port.close().catch(()=>{});port=null}
 calibrating=false;trim=0;clearKeys();linkInfo();endWait(msg);$('waitMode').disabled=true;$('connectMidi').textContent='MIDI接続';$('connectMidi').title='MIDI接続'
}
async function bindPort(){
 const input=access.inputs.get($('port').value)
 if(input===port&&port)return
 detach('接続中…')
 if(!input){endWait('入力機器を選択してください');return}
 const id=sessionNo
 try{await input.open();if(id!==sessionNo)return
 port=input;linkInfo();port.onmidimessage=midiEvent;$('waitMode').disabled=false;$('connectMidi').textContent='MIDI 接続中';$('connectMidi').title='クリックして接続解除';liveText()
 if(playing)endWait('');else beginWait()
 }catch{if(id===sessionNo)detach('入力を開けません。Cubaseを閉じて再接続してください')}
}
function refreshPorts(){
 const inputs=[...access.inputs.values()].filter(p=>p.state!=='disconnected')
 const sel=$('port');sel.replaceChildren();sel.hidden=!inputs.length
 for(const p of inputs)sel.append(new Option(p.name||p.id,p.id))
 if(port&&inputs.includes(port)){sel.value=port.id;return}
 if(!inputs.length){detach('MIDI入力なし。USB接続と本体のMIDI設定を確認');return}
 const mx=inputs.find(p=>/MX/i.test(p.name)&&/[- ]1\s*$/i.test(p.name))||inputs.find(p=>/MX/i.test(p.name))||inputs[0]
 sel.value=mx.id;bindPort()
}
$('connectMidi').onclick=async()=>{
 if(port){access.onstatechange=null;$('port').hidden=true;detach('接続を解除しました');return}
 if(!navigator.requestMIDIAccess){endWait('Chromeで開いてください。Web MIDIを利用できません');return}
 try{
 $('connectMidi').disabled=true
 access=await navigator.requestMIDIAccess({sysex:false})
 access.onstatechange=e=>{if(e.port.type==='input'&&((e.port.state==='disconnected'&&port===e.port)||(!port&&e.port.state==='connected'&&e.port.connection==='closed')))refreshPorts()}
 refreshPorts()
 }catch{endWait('MIDI接続を許可してください。Chromeのサイト設定も確認してください')}
 finally{$('connectMidi').disabled=false}
}
$('port').onchange=bindPort
$('waitMode').onchange=()=>$('waitMode').checked?beginWait():endWait('')
$('clearKeys').onclick=()=>{calibrating=false;trim=0;clearKeys();linkInfo()}
$('anyOct').onchange=()=>{fresh.clear();promptNotes()}
for(const el of hands)el.onchange=()=>waiting?seekGoal(pos):reset()
$('key').onchange=()=>{anchor=null;selecting=false;calibrating=false;trim=0;clearKeys();transpose();linkInfo();if(waiting)seekGoal(pos)}

