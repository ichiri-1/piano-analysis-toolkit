;takes=(()=>{
 const dialog=mk('dialog','review');main.append(dialog)
 dialog.innerHTML=`<header><b>演奏レビュー</b><span id="takeMeta"></span><button id="exitReview">閉じる</button></header>
 <div class="tools"><button id="recordNow">● 録音を開始</button><button id="retro">直前5分を取り込む</button><select id="takeList" aria-label="録音一覧"></select><button id="midiOut">MIDI 保存</button><button id="delTake">削除</button></div>
 <p id="hint"></p><section id="result">
 <div class="tools"><button id="listen">▶ 再生</button><select id="source"><option>比較</option><option>自分</option><option>お手本</option></select><select id="which"><option>全入力</option><option>左手</option><option>右手</option></select><span id="seconds"></span><span style="margin-left:auto;color:#abbbeb">━ お手本</span><span style="color:#70e5c2">━ 自分</span></div>
 <canvas id="scope"></canvas><input id="scrub" type="range" min="0" step="1" aria-label="録音位置">
 <div id="summary"></div><div class="tools"><label>遅延補正 <input id="delay" type="number" min="-500" max="500" step="5" value="0"> ms</label><small>＋で入力を早めて比較。差は＋が遅れ、−が先行。下段は打鍵の強さ。途中で切れた音の離鍵差は除外。</small></div>
 <div id="rows"></div></section><p>録音はこのページを閉じるまで保持します。必要な演奏はMIDI保存してください。比較は自動再生中のみ。左右は一致した譜面音から推定します。</p>`
 const red=btn('recBtn','録音',()=>recording?finish():openReview())
 $('player').append(red);red.title='録音・直前5分の取り込み・演奏レビュー'
 const live=mk('label','');live.innerHTML='<input id="velLive" type="checkbox">押鍵の強さ';$('options').append(live)
 const now=()=>performance.now(),history=[],clips=[],vel=new Map(),lookup=new WeakMap()
 let sheet=null;let recording=null,session=null,currentTake=null,notes=[],score=[],active=[],playback=null,anim=0,clipNo=0
 function meta(e){let q=e.origin||e;if(!lookup.has(q))lookup.set(q,song.notes[completeNotes.indexOf(q)]?.[6]||{});return lookup.get(q)}
 function pairs(a,b,t){
 const mode=$('voicesView').selectedIndex
 const bass=z=>z.filter(q=>meta(q.e).role==='bass').sort((x,y)=>x.e[2]-y.e[2])[0]||z.filter(q=>q.e[3]).sort((x,y)=>x.e[2]-y.e[2])[0]
 if(mode===1){let i=flow.findIndex(f=>f.a===t),x=bass(a.filter(z=>z.end>flow[i-1].a)),y=bass(b.filter(z=>z.start<flow[i].b));return x&&y?[[x,y]]:[]}
 const pool=[],out=[]
 for(let x of a)for(let y of b){
 let p=x.e,q=y.e,u=meta(p).voiceId,v=meta(q).voiceId,d=Math.abs(p[2]-q[2]),specified=u!=null&&u===v
 if(mode===2&&!(p.lead&&q.lead)||u!=null&&v!=null&&!specified)continue
 if(!specified&&p!==q&&(p[3]!==q[3]||!!p.lead!==!!q.lead||d>(p.lead?7:4)))continue
 pool.push([x,y,p===q?-100:specified?-50:d*4+(y.start-x.end)/3+(meta(p).role!==meta(q).role?3:0)])}
 for(let [x,y] of pool.sort((a,b)=>a[2]-b[2]))if(!out.some(([l,r])=>x===l||y===r||x.e[3]===l.e[3]&&(x.mid-l.mid)*(y.mid-r.mid)<0))out.push([x,y])
 return out
 }
 function velocity(xs,y,h,k){
 if(!$('velLive').checked)return
 for(let n of down){let x=xs[n],v=vel.get(n);if(x==null||!v)continue
 ctx.fillStyle='#102d32';ctx.fillRect(x-k*.34,y+h-3,k*.68,5);ctx.fillStyle='#43f5c7';ctx.fillRect(x-k*.34,y+h-3,k*.68*v/127,5)}
 }
 function push(x){history.push(x);if(recording)recording.push(x);while(history.length&&history[0].t<x.t-300000)history.shift()}
 function cue(){
 if(!playing&&!session)return
 const t=now(),rate=tempo/1000
 if(playing&&sheet?.src!==data)sheet={src:data,notes:Array.from(data)}
 session=playing?{t,at:activeClock?.at||realTick,start:pos,zero:t+pre,rate,end:bounds()[1],range:bounds(),data:sheet.notes,mask:hands.map(h=>h.checked),title:song.title,shift:$('key').value,stage}:null
 push({t,cue:session})
 }
 function input(cmd,n,v){
 let op=cmd&240
 if(![128,144].includes(op)&&!(op===176&&[64,120,121,123].includes(n)))return
 if(op===144&&v)vel.set(n+offset(),v)
 push({t:now(),cmd,n,v,session,mode:playing?'自動':waiting?'正解待ち':'自由',title:song.title,range:bounds(),shift:$('key').value,bpm:tempo*5*(activeClock?.factor(pos)??1),at:pos,stage})
 }
 function stop(){
 if(playback){playback.g.disconnect();for(let o of playback.voices)try{o.stop()}catch{}playback=null}
 cancelAnimationFrame(anim);$('listen').textContent='▶ 再生'
 }
 function finish(){
 if(!recording)return
 let buffer=recording;recording=null;red.classList.remove('live');red.textContent='録音';make(buffer,buffer[0].t)
 }
 function make(events,start){
 if(playing)play()
 let rows=events.filter(x=>x.cmd!=null&&x.t>=start),first=rows.find(x=>(x.cmd&240)===144&&x.v)
 if(!first){openReview('押鍵がありません。MIDI接続を確認してください。');return}
 const end=now(),segments=events.filter(x=>'cue'in x),ref=[]
 if(!segments.length||segments[0].t>first.t)segments.unshift({t:start,cue:first.session})
 for(let i=0;i<segments.length;i++){
 const s=segments[i].cue;if(!s)continue
 const until=Math.min(end,segments[i+1]?.t??end,s.zero+(s.at(s.end)-s.at(s.start))/s.rate)
 for(let e of s.data){
 if(!s.mask[e[3]]||e[0]<s.start)continue
 let a=s.zero+(s.at(e[0])-s.at(s.start))/s.rate;if(a>=until)break
 if(a<start)continue
 ref.push({a:a-start,b:Math.min(until,s.zero+(s.at(e[1]+1)-s.at(s.start))/s.rate)-start,cut:s.zero+(s.at(e[1]+1)-s.at(s.start))/s.rate>until+1,n:e[5],h:e[3],v:e[4],role:e.lead?'主旋律':e[3]?'左手':'右手',bar:1+Math.floor(e[0]/48)})}}
 const clip={events:rows.map(x=>({...x,session:null,t:x.t-start})),first:{...first,session:null},ref,length:end-start,id:++clipNo}
 clips.unshift(clip);openReview()
 }
 $('recordNow').onclick=()=>{stop();dialog.close();recording=[{t:now(),cue:session}];red.textContent='停止';red.classList.add('live')}
 $('retro').onclick=()=>{let z=history.filter(x=>x.t>=now()-300000),first=z.find(x=>x.cmd!=null);make(z,first?Math.max(now()-300000,first.t-350):now())}
 $('exitReview').onclick=()=>dialog.close();dialog.onclose=stop
 function openReview(msg=''){
 stop();if(playing)play()
 $('takeList').replaceChildren(...clips.map(x=>new Option('Take '+x.id+' · '+(x.length/1000).toFixed(1)+'秒',x.id)))
 $('hint').textContent=msg||'「録音を開始」で画面に戻り、下部の「停止」で確定。直前の入力は録音ボタンを押す前でも取り込めます。'
 if(!dialog.open)dialog.showModal();select()
 }
 $('takeList').onchange=select
 $('delTake').onclick=()=>{if(currentTake&&confirm('このテイクを削除しますか？')){clips.splice(clips.indexOf(currentTake),1);openReview()}}
 function select(){
 stop();currentTake=clips[$('takeList').selectedIndex]
 $('result').hidden=$('midiOut').disabled=$('delTake').disabled=!currentTake
 if(!currentTake){$('takeMeta').textContent='';return}
 let {first:f,length,events,ref}=currentTake
 $('takeMeta').textContent=f.title+'　'+f.mode+'　'+Math.round(f.bpm)+' BPM　移調 '+(f.shift==='w'?'白鍵':-Number(f.shift))+'　'+(1+Math.floor(f.range[0]/48))+'–'+Math.ceil(f.range[1]/48)+' 小節'
 $('scrub').max=Math.ceil(length);$('scrub').value=0
 let held=new Map();notes=[];score=ref
 for(let x of events){
 let op=x.cmd&240,ch=x.cmd&15,id=ch*128+x.n
 if(op===176){if([120,123].includes(x.n))for(const [k,r]of held)if(r.ch===ch){r.b=x.t;held.delete(k)};continue}
 if(held.has(id)){held.get(id).b=x.t;held.delete(id)}
 if(op===144&&x.v){let o={ch,a:x.t,b:length,n:x.n,v:x.v,auto:x.mode==='自動'};held.set(id,o);notes.push(o)}}
 for(let o of notes){
 let pedal=events.filter(x=>(x.cmd&240)===176&&(x.cmd&15)===o.ch&&[64,121].includes(x.n))
 let z=pedal.findLast(x=>x.t<=o.b)
 o.off=z?.n===64&&z.v>=64?(pedal.find(x=>x.t>o.b&&(x.n===121||x.v<64))?.t??length):o.b}
 $('source').selectedIndex=score.length?0:1;$('which').selectedIndex=0;analyzeTake()
 }
 const sign=n=>Number.isFinite(n)?(Math.round(n)>0?'+':'')+Math.round(n):'—'
 const avg=a=>a.reduce((x,y)=>x+y,0)/a.length
 function analyzeTake(){
 stop();const delay=Math.min(500,Math.max(-500,+$('delay').value)),used=new Set(),pool=[]
 const index=new Map()
 for(let q of score){if(!index.has(q.n))index.set(q.n,[]);index.get(q.n).push(q)}
 for(let o of notes){o.match=null;o.x=o.a-delay;o.y=o.b-delay
 if(o.auto)for(let q of index.get(o.n)||[]){const d=Math.abs(q.a-o.x);if(d<=240)pool.push([d,o,q])}}
 for(let [d,o,q] of pool.sort((a,b)=>a[0]-b[0]))if(!o.match&&!used.has(q)){o.match=q;used.add(q)}
 let pick=$('which').selectedIndex,src=$('source').selectedIndex
 const filter=h=>!pick||h===2-pick
 const mine=notes.filter(o=>filter(o.match?.h)),model=score.filter(q=>filter(q.h)),hits=mine.filter(o=>o.match)
 active=[...src===1?[]:model.map(q=>({...q,x:q.a,y:q.b,off:q.b,ref:true})),...src===2?[]:mine.map(q=>({...q,off:q.off-delay}))].sort((a,b)=>a.x-b.x)
 const group=new Map()
 for(let o of hits){let k=o.match.a;if(!group.has(k))group.set(k,[]);group.get(k).push(o.a)}
 let spread=[...group.values()].filter(a=>a.length>1).map(a=>Math.max(...a)-Math.min(...a))
 const box=$('summary');box.replaceChildren()
 function card(label,s){let b=mk('div','',label);b.append(mk('strong','',s));box.append(b)}
 card('照合音数',hits.length+' / '+model.length)
 card('平均打鍵誤差 ms',sign(avg(hits.map(o=>Math.abs(o.x-o.match.a)))).replace('+',''))
 card('平均離鍵差 ms',sign(avg(hits.filter(o=>!o.match.cut&&o.b<currentTake.length).map(o=>o.y-o.match.b))))
 card('左 ／ 右 打鍵差 ms',[1,0].map(h=>sign(avg(hits.filter(o=>o.match.h===h).map(o=>o.x-o.match.a)))).join(' ／ '))
 card('和音の打鍵幅 ms',sign(avg(spread)).replace('+',''))
 card('平均ベロシティ',sign(avg(mine.map(o=>o.v))).replace('+',''))
 const rows=$('rows');rows.innerHTML='<table><thead><tr><th>秒</th><th>小節</th><th>実音</th><th>区分</th><th>強さ</th><th>打鍵 ms</th><th>離鍵 ms</th><th>長さの差 ms</th></tr></thead><tbody></tbody></table>'
 const body=rows.querySelector('tbody')
 let shown=0
 function more(){
 const stopAt=Math.min(shown+300,mine.length)
 for(;shown<stopAt;shown++){let o=mine[shown],q=o.match,tr=body.insertRow()
 for(let v of [(o.a/1000).toFixed(2),q?.bar??'—',pitchText(o.n),q?.role??(o.auto?'未照合':'自由・待ち'),o.v,sign(o.x-q?.a),q?.cut||o.b===currentTake.length?'—':sign(o.y-q?.b),q?.cut||o.b===currentTake.length?'—':sign(o.b-o.a-(q?.b-q?.a))])tr.insertCell().textContent=v
 tr.onclick=()=>{stop();$('scrub').value=Math.max(0,o.x-350);paint()}}
 }
 more();rows.scrollTop=0;rows.onscroll=()=>{if(rows.scrollTop+rows.clientHeight>=rows.scrollHeight-40)more()}
 paint()
 }
 function paint(){
 const cv=$('scope'),g=cv.getContext('2d'),w=cv.clientWidth,h=cv.clientHeight,d=devicePixelRatio
 if(cv.width!==Math.round(w*d)||cv.height!==Math.round(h*d)){cv.width=Math.round(w*d);cv.height=Math.round(h*d)}
 g.setTransform(d,0,0,d,0,0);g.fillStyle='#0a111c';g.fillRect(0,0,w,h)
 const t=+$('scrub').value,left=Math.max(0,t-1800),x=v=>46+(v-left)*(w-50)/6000
 $('seconds').textContent=(t/1000).toFixed(1)+' / '+(currentTake.length/1000).toFixed(1)+' s'
 let z=active.filter(o=>o.y>=left&&o.x<left+6000)
 let lo=Math.min(55,...active.map(o=>o.n)),hi=Math.max(67,...active.map(o=>o.n)),dy=(h-55)/(hi-lo+1)
 g.font='11px Arial'
 for(let n=lo;n<=hi;n++){let y=(hi-n+.5)*dy;g.fillStyle=n%12?'#172332':'#304158';g.fillRect(42,y,w-42,1);if(n%12===0){g.fillStyle='#acc0d7';g.fillText(pitchText(n),7,y+4)}}
 g.fillStyle='#819ab3';g.fillText('VEL',7,h-16)
 let lastBar=-20;for(let o of z){let a=Math.max(43,x(o.x)),b=x(o.y),y=(hi-o.n+.5)*dy
 g.fillStyle=o.ref?(o.h?'#5785c4':'#947dcc'):'#62e2c2'
 const thick=Math.min(o.ref?11:4,dy*(o.ref?.92:.45));g.fillRect(a,y-thick/2,Math.max(2,b-a),thick)
 if(!o.ref&&o.x>=left){lastBar=Math.max(a,lastBar+4);g.fillRect(lastBar,h-4,3,-42*o.v/127)}}
 g.fillStyle='#fff';g.fillRect(x(t),0,1.5,h)
 }
 $('delay').onchange=$('which').onchange=$('source').onchange=analyzeTake
 $('scrub').oninput=()=>{stop();paint()}
 $('listen').onclick=()=>{
 if(playback){stop();return}
 audio();if(+$('scrub').value>=currentTake.length-2)$('scrub').value=0
 let start=+$('scrub').value,g=ac.createGain(),voices=[]
 g.connect(volume);playback={g,voices};$('listen').textContent='Ⅱ 停止'
 const zero=ac.currentTime+.08-start/1000
 let i=0
 function frame(){
 if(!playback)return
 let t=(ac.currentTime-zero)*1000
 while(i<active.length&&active[i].x<t+500){
 let o=active[i++];if(o.off<=start)continue
 let z=builtin(o.n),b=ac.createBufferSource(),a=ac.createGain(),at=Math.max(ac.currentTime,zero+Math.max(start,o.x)/1000),end=Math.max(at+.02,zero+o.off/1000)
 b.buffer=z.b;b.playbackRate.value=2**((o.n-z.root)/12)
 a.gain.setValueAtTime((o.ref?.19:.33)*(o.v/90)**1.45,at);a.gain.setTargetAtTime(0,end,.035)
 b.connect(a);a.connect(g);b.start(at);b.stop(end+.2);voices.push(b)}
 $('scrub').value=Math.max(start,t);paint()
 if(t>=currentTake.length){stop();return}anim=requestAnimationFrame(frame)}
 frame()
 }
 $('midiOut').onclick=()=>{
 const {events,first,length}=currentTake
 const bytes=(n,k)=>Array.from({length:k},(_,i)=>n>>>(8*(k-1-i))&255)
 const vl=n=>{let a=[n&127];while(n>>=7)a.unshift(128|(n&127));return a}
 const ascii=s=>Array.from(s,c=>c.charCodeAt(0))
 const mpq=Math.round(60000000/first.bpm),track=[0,255,81,3,...bytes(mpq,3)],channels=new Set()
 let last=0
 function write(t,...msg){let q=Math.round(t*480000/mpq);track.push(...vl(q-last),...msg);last=q}
 for(let x of events){channels.add(x.cmd&15);write(x.t,x.cmd,x.n,x.v)}
 for(let ch of channels){write(length,176+ch,64,0);write(length,176+ch,123,0)}
 track.push(0,255,47,0)
 const raw=new Uint8Array([...ascii('MThd'),0,0,0,6,0,0,0,1,1,224,...ascii('MTrk'),...bytes(track.length,4),...track])
 const a=mk('a','');a.href=URL.createObjectURL(new Blob([raw],{type:'audio/midi'}));a.download=first.title+'_Take'+currentTake.id+'.mid';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
 }
 return {cue,input,velocity,pairs,finish,changeSong(){finish();history.length=0;sheet=null;vel.clear()}}
})()
 
