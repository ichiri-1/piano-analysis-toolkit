;studio=(()=>{
 const panel=mk('dialog','studyPanel');main.append(panel)
 panel.innerHTML='<header><b>和声と練習記録</b><button id="finishStudy">閉じる</button></header><div class="studynav" id="tabs"></div><div class="studynav"><label>声部の線 <select id="linesMode"><option>停止中</option><option>常時</option><option>なし</option></select></label><label>対象 <select id="voicesView"><option>全声部</option><option>ベースのみ</option><option>主旋律のみ</option></select></label><label><input id="brace" type="checkbox" checked>進行の区切り</label></div><div id="studyList"></div>'
 const list=$('studyList'),checked=id=>$(id).checked
 $('finishStudy').onclick=()=>panel.close()
 const opts=mk('div','practiceOpt')
 for(const [id,label] of [['countBars','カウント'],['introBars','反復前'],['outroBars','反復後']]){
 let l=mk('label','',label);l.append(menu(id,'なし|1小節|2小節'));opts.append(l)}
 $('loops').querySelector('header').after(opts)
 opts.after(mk('small','','カウントは自動再生の開始時。前後の小節は自動再生の反復に含み、正解待ちでは指定範囲のみ練習します。'))
 const num=id=>$(id).selectedIndex
 let stats={},since=0,mark=null,key='',prev='',drag=null
 function goal(){since=performance.now()}
 function log(r,bytes){
 let t=Math.floor(pos/48)+1,stat=stats[t]??={bad:0,ok:0,ms:0}
 if((bytes[0]&240)===144&&bytes[2]&&r.wrong.includes(bytes[1]+offset()))stat.bad++
 if(!r.missing.length&&!r.wrong.length){stat.ok++;stat.ms+=Math.max(0,performance.now()-since)}
 }
 const tabs=['進行一覧','正解待ちの記録','操作ガイド']
 function show(i=0){
 list.replaceChildren()
 for(const [j,b] of [...$('tabs').children].entries())b.classList.toggle('on',i===j)
 const para=t=>list.append(mk('p','',t))
 function row(t,text,here){const b=btn('','',()=>{panel.close();cancelLoop();setpos(t)});b.textContent=text;if(here)b.className='here';list.append(b)}
 if(i===0){
 para('行を押して移動。進行名からの反復は演奏画面上部で選べます。')
 let lastSection=''
 for(let n=0;n<flow.length;){
 let x=flow[n],m=1+Math.floor(x.a/48),section=song.sections.findLast(a=>a[0]<=m)[1]
 if(section!==lastSection){para(section+'　／　運指 '+x.key);lastSection=section}
 let j=n+1
 while(j<flow.length&&(x.group?flow[j].group===x.group:!flow[j].group&&flow[j].a<x.a+192&&local(flow[j].a)===local(x.a)&&!song.sections.some(a=>(a[0]-1)*48===flow[j].a)))j++
 let z=flow.slice(n,j),end=z.at(-1).b
 row(x.a,m+'–'+Math.ceil(end/48)+' 小節　'+(x.group?.pat||'')+'　 '+z.map(a=>a.degree+' ('+a.name+')').join(' → '),pos>=x.a&&pos<end);n=j}
 }else if(i===1){
 para('小節ごとに全段階を集計。誤入力は余分な押鍵、待ち時間は課題が出てから正解までの実時間です。休憩時間も含みます。')
 let rows=Object.entries(stats).sort((a,b)=>b[1].bad-a[1].bad||a[0]-b[0])
 if(!rows.length)para('まだ記録がありません。MIDI接続後に「正解で進む」を使うと記録します。')
 for(const [m,r] of rows)row((m-1)*48,m+' 小節　 正解 '+r.ok+' 回　 誤入力 '+r.bad+' 回　 平均 '+(r.ok?(r.ms/1000/r.ok).toFixed(2)+' 秒':'—'))
 if(rows.length)list.append(btn('','この曲の記録を消去',()=>{if(confirm('この曲の練習記録を消去しますか？')){stats={};save();show(1)}}))
 }else{
 para('一本のバーは一度の打鍵から離鍵までを示します。破線は別の打鍵への声部進行の候補です。声部IDと保持音を優先し、音域・手・旋律・移動距離から接続を推定します。ベースは指定音または左手の低音から推定します。原譜の声部指定とは限りません。停止中にノートをクリックすると詳細を確認できます。')
 para('上下ドラッグ　反復範囲を指定（再生中はそのまま試聴）\nShift ＋ ドラッグ　演奏位置を移動し停止\nAlt ＋ ドラッグ　16分音符単位で反復\nドラッグ中のホイール　表示範囲を移動　　Esc　選択を取り消す\nホイール　拍移動 ／ Shift で小節移動\nCtrl + ホイール　縦ズーム ／ Alt で音域変更\n中クリック　3小節・曲の音域に戻す\nSpace　再生・停止　　← →　前後の音\nShift + ← →　小節移動　　Ctrl + ← →　コード移動\n↑ ↓　速度　　1〜6　段階切替　　M　主旋律ガイド\nR　小節反復　　Shift + R　進行反復\nA　始点を記録　　B　現在のコード末まで反復\nEsc　反復解除　　H　上部開閉　　F　全画面　　V　線の切替')
 para('設定と位置はブラウザ内に保存します。外部曲は同じJSONを再度開くと復帰します。')
 }
 if(!panel.open)panel.showModal()
 list.scrollTop=0;list.querySelector('.here')?.scrollIntoView({block:'center'})
 }
 tabs.forEach((t,i)=>$('tabs').append(btn('',t,()=>show(i))))
 $('members').after(btn('studyOpen','分析',()=>show()))
 function detail(box,t){
 const {e}=box,n=e[2],x=flow.find(f=>t>=f.a&&t<f.b)||flow.at(-1),member=chordKeys(x.ch,t)[mod(n)]
 const src=e.origin||e,meta=song.notes[completeNotes.indexOf(src)]?.[6]
 const voice=data.filter(q=>q[3]===e[3]&&!!q.lead===!!e.lead)
 const near=u=>{let a=voice.filter(q=>q[0]===u);return a.length===1?pitchText(a[0][2]):a.length?'和音':'—'}
 const prev=voice.findLast(q=>q[0]<e[0]),next=voice.find(q=>q[0]>e[0])
 show(2);list.replaceChildren(mk('b','',Math.floor(t/48)+1+' 小節　'+x.degree+'　'+x.name),mk('p','',(e[3]?'左手':'右手')+'　運指 '+pitchText(n)+'　実音 '+pitchText(e[5])+'　'+(e.lead?'主旋律':'')+'\n根音から '+(member?.name||['R','♭2','2','m3','3','4','♭5','5','♯5','6','m7','7'][mod(n-rootOf(x.ch)-shift(t))]+'＊ コード外音')+'\n同じ手・旋律区分の前後　'+near(prev?.[0])+' → '+pitchText(n)+' → '+near(next?.[0])+'\n'+(meta?.nonChord||(!member?'非和声音の種類は未指定です。':''))))
 }
 function lines(){
 if(!takes||num('linesMode')===2||(!num('linesMode')&&playing))return
 const {Y,k}=geo
 ctx.save();ctx.beginPath();ctx.rect(0,0,c.clientWidth,Y);ctx.clip()
 for(let i=Math.max(1,current());i<flow.length;i++){
 const t=flow[i].a,cy=Y+(geo.scrollPos-t)*geo.s
 if(cy<0)break;if(cy>Y)continue
 let a=boxes.filter(z=>z.end<=t&&z.end>=t-($('voicesView').selectedIndex===1?48:6)),b=boxes.filter(z=>z.start>=t&&z.start<t+($('voicesView').selectedIndex===1?48:6))
 for(const [u,v] of takes.pairs(a,b,t)){
 let height=Math.min(10,k*.52,(u.bottom-u.top)*.45,(v.bottom-v.top)*.45)
 const path=()=>{ctx.beginPath();ctx.moveTo(u.mid,u.top+height);ctx.lineTo(v.mid,v.bottom-Math.min(4,height));ctx.stroke()}
 ctx.setLineDash([]);ctx.strokeStyle='#081729bf';ctx.lineWidth=3.6;path()
 ctx.strokeStyle='#f4fbff';ctx.lineWidth=1.65;if(u.e!==v.e)ctx.setLineDash([4,2]);path()
 }
 }
 ctx.restore()
 }
 function extra([a,b]){return [Math.max(0,a-num('introBars')*48),Math.min(END,b+num('outroBars')*48)]}
 function count(){
 this.counting=false
 if(get('loop')&&pos===rawBounds()[0]&&num('introBars')){pos=bounds()[0];reset()}
 if(!num('countBars'))return
 this.counting=true;pre=num('countBars')*48000/tempo
 for(let i=0;i<num('countBars')*4;i++){
 const o=ac.createOscillator(),g=ac.createGain(),t=ac.currentTime+i*12/tempo
 o.frequency.value=i%4?780:1140;g.gain.setValueAtTime(.15,t);g.gain.exponentialRampToValueAtTime(.0001,t+.07)
 o.connect(g);g.connect(bus);o.start(t);o.stop(t+.08)}
 }
 const fields=['dragSnap','voicesView','preset','zoom','spanMenu','lo','hi','notation','view','theme','keyNames','anyOct','roles','tint','vol','speed','left','right','guideOn','asWritten','key','countBars','introBars','outroBars','linesMode','brace',...Object.keys(checks),...Object.keys(sliders)]
 function save(){
 if(!key)return
 try{
 const vals=Object.fromEntries(fields.map(id=>[id,$(id).type==='checkbox'?checked(id):$(id).value]))
 let str=JSON.stringify({vals,stats,stage,trim,pos:Math.floor(pos),loop:get('loop')?rawBounds():null})
 if(str!==prev){localStorage.setItem(key,str);prev=str}
 }catch{}
 }
 function load(){
 mark=null;stats={};prev='';let hash=0
 for(const e of song.notes)for(const v of e.slice(0,4))hash=(hash*31+v)|0
 key='studio3:'+song.title+':'+BARS+':'+hash
 try{
 const v=JSON.parse(localStorage.getItem(key));if(!v){trim=0;linkInfo();return}
 stats=v.stats||{};trim=v.trim||0
 for(const id of fields){let el=$(id),x=v.vals[id];if(x==null)continue
 if(el.type==='checkbox')el.checked=x
 else if(!el.options||[...el.options].some(o=>o.value===x))el.value=x
 if(el.type==='range')el.oninput?.()}
 guideEnabled=checked('guideOn');applyLayout();transpose();changeStage(v.stage)
 if(v.loop)repeatAt(...v.loop)
 setpos(v.pos>=END?0:v.pos);linkInfo()
 }catch(err){console.warn(err)}
 }
 function zoom(step){$('zoom').value=step===0?33:val('zoom')+step*5;$('zoom').oninput();preset.selectedIndex=4}
 function moveTo(t){if(playing)play();setpos(Math.min(END,Math.max(0,Math.round(t))))}
 c.addEventListener('wheel',e=>{
 e.preventDefault();const dir=Math.sign(e.deltaY)
 if(drag){if(drag.moved&&!drag.pan){drag.base=Math.max(0,Math.min(END-1,drag.base-dir*(e.shiftKey?48:12)));dragRange(drag)}return}
 if(visible.length<2&&e.altKey)return;if(e.ctrlKey)zoom(-dir)
 else if(e.altKey){
 const mid=Object.entries(centres).sort((a,b)=>Math.abs(a[1]-e.offsetX)-Math.abs(b[1]-e.offsetX))[0]
 if(!mid)return
 let l=visible[0],r=visible.at(-1),p=+mid[0]
 if(dir<0&&r-l<14)return
 $('lo').value=Math.max(12,l-dir*Math.round(6*(p-l)/(r-l)))
 $('hi').value=Math.min(108,r+dir*Math.round(6*(r-p)/(r-l)))
 spanMenu.selectedIndex=3;applyLayout()
 }else moveTo(pos-dir*(e.shiftKey?48:12))
 },{passive:false})
 c.title='上下ドラッグで反復 ｜ Shift で位置移動 ｜ Alt で16分音符単位';const snapMenu=menu('dragSnap','1拍|半拍|16分音符|1小節|1 tick')
 const snapLabel=mk('label','','ドラッグ単位 ');snapLabel.append(snapMenu);opts.append(snapLabel)
 opts.after(mk('p','','MIDI画面を上下にドラッグして反復。Shift で位置移動、Alt で16分音符単位。範囲が画面に収まらないときは、押したままホイールで移動できます。'))
 const tip=mk('div','rangeGuide')
 tip.style.cssText='position:fixed;z-index:15;pointer-events:none;background:#102833f5;border:1px solid #66d8c3;border-radius:8px;padding:7px 12px;color:#dcfff6;font:600 13px system-ui;box-shadow:0 4px 16px #0005;transform:translateX(-50%);white-space:nowrap'
 main.append(tip);tip.hidden=true
 const short=t=>Math.floor(t/48)+1+'.'+(1+Math.floor(t%48/12))+(t%12?'+'+t%12:'')
 const describe=([a,b])=>a%48===0&&b%48===0?(1+a/48)+(b-a===48?'':'–'+b/48)+' 小節':short(a)+' → '+(b===END?'曲末':short(b))
 const valAt=(z,y)=>Math.max(0,Math.min(END,z.base+(z.line-y)/z.scale))
 function dragRange(z){
 const q=z.step,p=z.start,r=valAt(z,z.last)
 const snap=t=>Math.round(t/q)*q
 let a=snap(Math.min(p,r)),b=snap(Math.max(p,r))
 if(b===a){a=Math.min(END-q,Math.floor(Math.min(p,r)/q)*q);b=a+q}
 z.pair=[a,b]
 }
 function drawRange(w,h){
 const d=drag?.moved&&!drag.pan?drag:null
 if(!d&&!get('loop'))return
 let [a,b]=d?d.pair:rawBounds()
 const {Y,s,scrollPos,L}=geo,top=Y+(scrollPos-b)*s,bot=Y+(scrollPos-a)*s
 if(!d){
 const label=describe([a,b])
 $('repeat').title='反復解除　'+label+' （小節.拍）'
 
 }
 if(bot<0||top>h)return
 ctx.save()
 ctx.fillStyle=d?'#4bdabe30':'#5ce6ce0b'
 ctx.fillRect(0,top,w,bot-top)
 ctx.fillStyle='#77ead6';ctx.fillRect(0,top,3,bot-top)
 for(const [y,str,sgn] of [[top,'B',1],[bot,'A',-1]]){
 if(y<0||y>h)continue
 ctx.fillStyle=d?'#8ffce1':'#70d6c6'
 ctx.fillRect(0,y-1,w,2)
 let mid=Math.min(h-9,Math.max(9,y+sgn*10))
 if(bot-top<20)mid=y-sgn*10
 const x=L>25?L-22:1
 ctx.fillRect(x,mid-8,17,16);ctx.fillStyle='#0b2530';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 12px Arial';ctx.fillText(str,x+8.5,mid)
 }
 ctx.restore()
 }
 let ignore=false
 c.addEventListener('click',e=>{if(ignore){e.stopImmediatePropagation();ignore=false}},true)
 function resumeDrag(z){
 if(z.resume&&!playing&&!waiting){playing=true;pre=0;reset();$('start').textContent='Ⅱ 一時停止'}
 }
 function clearDrag(){
 let z=drag;drag=null;tip.hidden=true;c.style.cursor=''
 if(z&&c.hasPointerCapture(z.id))c.releasePointerCapture(z.id)
 return z
 }
 function abortDrag(){if(!drag)return;const z=clearDrag();ignore=true;resumeDrag(z)}
 c.onpointerdown=e=>{
 if(!geo||drag||!e.isPrimary)return
 ignore=false
 if(e.button===1){e.preventDefault();zoom(0);spanMenu.selectedIndex=0;applyLayout();return}
 if(e.button||e.offsetY>geo.Y+7&&e.offsetY<=geo.Y+geo.H)return
 let z=drag={id:e.pointerId,y:e.offsetY,p:pos,base:geo.scrollPos,line:geo.Y,scale:geo.s,pan:e.shiftKey,step:e.altKey?3:[12,6,3,48,1][snapMenu.selectedIndex]}
 z.start=valAt(z,z.y);c.setPointerCapture(e.pointerId)
 }
 c.onpointermove=e=>{
 if(!drag||drag.id!==e.pointerId)return
 const z=drag,d=e.offsetY-z.y
 if(!z.moved&&Math.abs(d)<5)return
 if(!z.moved){
 z.moved=true;ignore=true
 if(!z.pan){z.resume=playing;if(playing)play()
 const r=c.getBoundingClientRect();tip.style.left=(r.left+r.width/2)+'px';tip.style.top=(r.top+9)+'px'
 tip.hidden=false;c.style.cursor='ns-resize'}
 }
 if(z.pan){moveTo(z.p+d/z.scale);return}
 z.last=e.offsetY;dragRange(z)
 const [a,b]=z.pair
 tip.textContent='↻  '+describe(z.pair)+'　／　'+Number(((b-a)/12).toFixed(2))+' 拍　 ·　'+(waiting?'正解で反復':z.resume?'離して試聴':'離して確定')
 }
 c.onpointercancel=abortDrag;c.onlostpointercapture=abortDrag
 window.addEventListener('blur',abortDrag)
 c.onpointerup=e=>{
 if(!drag||drag.id!==e.pointerId)return
 if(Math.abs(e.offsetY-drag.y)>=5||drag.moved)c.onpointermove(e)
 let z=clearDrag()
 if(z.moved){
 if(z.pan)return
 mark=null;repeatAt(...z.pair)
 if(z.resume&&bounds()[0]<z.pair[0])setpos(bounds()[0])
 resumeDrag(z);return}
 if(playing||e.offsetX<geo.L)return
 let box=boxes.find(b=>Math.abs(e.offsetX-b.mid)<=b.width/2&&e.offsetY>=b.top&&e.offsetY<b.bottom)
 if(box)detail(box,box.start)}
 document.onkeydown=e=>{
 if(drag){if(e.key==='Escape')abortDrag();e.preventDefault();return}
 if(e.key==='Escape'&&!document.querySelector('dialog[open]')&&get('loop')){cancelLoop();mark=null;return}
 if(document.querySelector('dialog[open]')||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||e.metaKey||e.altKey||e.ctrlKey&&!['ArrowLeft','ArrowRight'].includes(e.code))return
 const dir=e.code==='ArrowLeft'?-1:1
 switch(e.code){
 case 'Space':play();break
 case 'KeyF':$('full').click();break
 case 'KeyH':foldTop.click();break
 case 'KeyV':$('linesMode').selectedIndex=(num('linesMode')+1)%3;break
 case 'KeyM':$('guideOn').click();break
 case 'Escape':mark=null;cancelLoop();big(false);break
 case 'ArrowLeft':case 'ArrowRight':
 if(e.ctrlKey)setpos(flow[Math.max(0,Math.min(flow.length-1,current()+dir))].a)
 else if(e.shiftKey)setpos(pos+dir*48)
 else $(dir<0?'previous':'next').click();break
 case 'ArrowUp':case 'ArrowDown':$('speed').value=val('speed')+(e.code==='ArrowUp'?5:-5);$('speed').oninput();break
 case 'KeyR':$(e.shiftKey?'runGroup':'repeat').click();break
 case 'KeyA':mark=flow[current()]; $('selectRange').textContent='A ✓　Bで確定';break
 case 'KeyB':if(mark!=null){const f=flow[current()];repeatAt(Math.min(mark.a,f.a),Math.max(mark.b,f.b));mark=null}break
 default:if(/^Digit[1-6]$/.test(e.code))changeStage(+e.code.at(-1));else return
 }e.preventDefault()}
 setInterval(save,1500);addEventListener('pagehide',save)
 return {extra,load,save,lines,goal,log,count,checked,describe,drawRange,dragView:()=>drag?.moved&&!drag.pan?drag.base:null}
})()
studio.load()
