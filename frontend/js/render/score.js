function visualTick(t){
 const old=frameAnchor
 frameAnchor={t,p:pos,raw:pos}
 if(!playing||pre>0||ac.state!=='running'||!old||pos<old.raw||t-old.t>100||t<=old.t)return pos
 const delta=(t-old.t)*tempo/1000*(activeClock?.factor(pos)??1)
 const estimate=old.p+delta
 const error=pos-estimate
 if(Math.abs(error)>tempo*.045)return pos
 const correction=error*(1-Math.exp(-(t-old.t)/125))
 frameAnchor.p=Math.max(old.p,Math.min(bounds()[1],estimate+correction,pos+tempo*.018))
 return frameAnchor.p
}
// Rasterize each label once, then move that bitmap with its note.
const glyphCache=new Map()
function noteText(str,x,y,size,col,max,bold){
 const ratio=Math.max(1,devicePixelRatio),fs=Math.round(size*2)/2
 const width=Math.max(1,Math.round(max*2)/2)
 const id=[str,fs,col,width,bold,ratio].join('|')
 let img=glyphCache.get(id)
 if(!img){
  img=document.createElement('canvas')
  const scale=ratio*2
  img.width=Math.ceil((width+4)*scale);img.height=Math.ceil((fs*1.6+4)*scale)
  const pen=img.getContext('2d')
  pen.translate(img.width/2,img.height/2);pen.scale(scale,scale)
  pen.font=bold+' '+fs+'px system-ui,sans-serif';pen.textAlign='center';pen.textBaseline='middle';pen.fillStyle=col
  pen.fillText(str,0,0,width)
  if(glyphCache.size>512)glyphCache.clear()
  glyphCache.set(id,img)
 }
 const w=img.width/(2*ratio),h=img.height/(2*ratio)
 ctx.drawImage(img,x-w/2,y-h/2,w,h)
}
function render(w,h,t){
 const scrollPos=studio?.dragView()??visualTick(t)
 ribbon(w)
 let ix=current(),ch=flow[ix],members=visibleTones(ch.ch,pos)
 const id=ch.name+ch.key+ch.ch+get('tension')+Object.keys(members).join(',')
 if($('members').dataset.key!==id){
 $('members').dataset.key=id
 let root=mod(rootOf(ch.ch)+shift(pos))
 $('members').innerHTML=Array.from({length:12},(_,i)=>mod(i+root)).filter(n=>members[n]&&(get('tension')||members[n].rank!==4)).sort((a,b)=>Number(members[a].rank===4)-Number(members[b].rank===4)).map(n=>'<span style="background:'+members[n].color+';color:'+contrast(members[n])+'">'+note(n,pos)+' · '+members[n].name+'</span>').join('')+(ch.name.includes('/')?'<small style="align-self:center;color:#a9cee8">Bass '+ch.name.split('/')[1].replace(/[^A-G#♯♭b]/g,'')+'</small>':'')
 }
 let sig=[w,spanMenu.selectedIndex,$('lo').value,$('hi').value,$('key').value,get('lane')].join()
 const L=get('lane')?Math.min(108,w*.14):0
 if(signature!==sig){
 signature=sig
 let nn=data.map(e=>e[2]),[lo,hi]=[[Math.min(...(nn.length?nn:[36])),Math.max(...(nn.length?nn:[96]))],[36,96],[12,108],[Math.min(val('lo'),val('hi')),Math.max(val('lo'),val('hi'))]][spanMenu.selectedIndex]
 while(!scale.includes(mod(lo)))lo--
 while(!scale.includes(mod(hi)))hi++
 visible=keys.filter(n=>n>=lo&&n<=hi)
 centres={}
 let step=(w-L)/visible.length
 visible.forEach((n,i)=>{centres[n]=L+(i+.5)*step;if(i&&n-visible[i-1]===2)centres[n-1]=L+i*step})
 }
 const showRoman=keyNames.selectedIndex===3
 const k=(w-L)/visible.length,H=Math.min(h*.31,Math.max(showRoman?60:42,h*val('heightKeys')/100)),hist=get('history'),Y=h-H-(hist?h*val('pastSize')/100:0),s=Y/(48*barsAhead()),y=q=>Y+(scrollPos-q)*s,low=scrollPos-(h-Y)/s,high=scrollPos+Y/s
 const themeNo=theme.selectedIndex,base=['#101927','#1a1b20','#050912'][themeNo],past=val('pastAlpha')/100
 const rect=(x,y,w,h,col)=>{ctx.fillStyle=col;ctx.fillRect(x,y,w,h)}
 function txt(str,x,y,size,col,max,bold=650){
 ctx.fillStyle=col;ctx.textAlign='center';ctx.textBaseline='middle';ctx.font=bold+' '+size+'px system-ui,sans-serif';ctx.fillText(str,x,y,Math.max(1,max))
 }
 function outline(x,y,w,h,col,width=1){ctx.strokeStyle=col;ctx.lineWidth=width;ctx.strokeRect(x,y,w,h)}
 rect(0,0,w,h,base)
 if(get('shadeBars'))for(let q=48+96*Math.floor((low-48)/96);q<high;q+=96){
 if(q>=0&&q<END)rect(L,y(q+48),w-L,48*s,'#cfe1ff0e')
 }
 if(get('shadeBlack'))for(const n in centres)if(!scale.includes(mod(+n))){
 rect(centres[n]-k*.305,0,k*.61,h,'#00030b59')
 }
 for(let n of visible)rect(centres[n]-k/2,0,1,h,n%12===0?'#52647b':'#d4e4ff1b')
 for(let q=Math.max(0,Math.ceil(low/12)*12);q<high&&q<=END;q+=12){
 let line=y(q);rect(L,line,w-L,q%48?1:2,q%48?'#d7e7ff2b':'#d7e7ff69')
 if(q%48===0&&q<END)txt(q/48+1,L+14,line-10,12,'#d4e4f7',26)
 }
 hit=[]
 for(let i=0;i<flow.length;i++){
 let f=flow[i];if(f.b<low||f.a>high)continue
 let top=y(f.b),bottom=y(f.a),a=Math.max(top,0),b=Math.min(bottom,h),len=b-a
 if(top>0){ctx.save();ctx.setLineDash([7,6]);ctx.strokeStyle='#9bcaffb0';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(L,top+2);ctx.lineTo(w,top+2);ctx.stroke();ctx.restore()}
 if(!L)continue
 rect(0,a,L-2,len,i===ix?'#345775':i<ix?'#151e2b':'#202c3c')
 rect(0,bottom-1,L-2,2,'#080f1b')
 if(f.group&&studio?.checked('brace')){
 const ink=f.group===ch.group?'#addbff':'#7291af'
 rect(3,a,2,len,ink);if(f.a===f.group.a)rect(3,bottom-3,8,2,ink);if(f.b===f.group.b)rect(3,top+1,8,2,ink)
 }
 hit.push({w:L,t:a,b,i})
 if(len>10){
 const cy=i===ix?Math.max(a+Math.min(25,len/2),Math.min(b-Math.min(25,len/2),Y-28)):(a+b)/2
 txt(f.degree,L*.5-(get('showPed')?5:0),cy-(len>41?8:0),Math.min(25,len*.68),i<ix?'#8493aa':'#f3f7ff',L-(get('showPed')?16:8))
 if(len>41)txt(f.name,L*.5,cy+13,13,i<ix?'#8695ae':'#d9e7f4',L-6,500)
 }}
 geo={L,Y,H,s,k,scrollPos};boxes=[];let active={},tags=[]
 function bar(e,start,end){
 let [a,b,n,l]=e,mid=centres[n],black=!scale.includes(mod(n)),width=Math.min(65,k*(black?.55:.82)),ink=paintRole(e)
 let top=y(end),bottom=y(start)
 if(bottom<0||top>h)return
 boxes.push({e,start,end,mid,width,top,bottom})
 // A single key attack owns one contour, including across harmony and history boundaries.
 const shape=new Path2D()
 shape.roundRect(mid-width/2,top,width,bottom-top,Math.min(4,width/4,(bottom-top)/2))
 function paint(alpha){
 ctx.globalAlpha=alpha;ctx.fillStyle=ink;ctx.fill(shape);ctx.strokeStyle='#071322';ctx.lineWidth=1.1;ctx.stroke(shape);ctx.globalAlpha=1
 }
 if(bottom<=Y)paint(1)
 else if(top>=Y){if(hist)paint(past)}
 else{
 const edge=Math.round(Y*devicePixelRatio)/devicePixelRatio
 ctx.save();ctx.beginPath();ctx.rect(0,0,w,edge);ctx.clip();paint(1);ctx.restore()
 if(hist){ctx.save();ctx.beginPath();ctx.rect(0,edge,w,h-edge);ctx.clip();paint(past);ctx.restore()}
 }
 const upcoming=top<Y,limit=upcoming?Math.min(Y,bottom):bottom
 const span=limit-Math.max(0,top)
 if((upcoming||hist)&&width>6&&span>8){
 const tick=Math.max(start,Math.min(end-1,Math.floor(pos)))
 const mark=chordKeys(chords[at(tick)][1],tick)[mod(n)]
 let title=label(n,tick)
 if(title&&get('outside')&&!mark)title+='*'
 if(title)tags.push([title,mid,limit-Math.min(12,span/2),Math.min(16,Math.max(10,width*.56),span-1),width,upcoming?1:past])
 }
 }
 let below=false,above=false
 for(let e of data){
 const [a,b,n,l]=e
 if(a>high)break
 if(b+1<low||!hands[l].checked)continue
 if(centres[n]==null){if(b+1>=pos){if(n<visible[0])below=true;else above=true}continue}
 if(a<=pos&&b+1>pos)active[n]=paintRole(e)
 bar(e,a,b+1)
 }
 if(aiSweep()&&hands[1].checked&&high>=5844&&low<=5856){
 const from=data.find(e=>e[0]===5832&&e[5]===23&&e[3])
 const to=completeNotes.find(e=>e[0]===5856&&e[5]===54)
 const x0=from&&centres[from[2]]||L+6,x1=to&&centres[to[2]]||L+10
 const y0=y(5844),y1=y(5856)
 ctx.save();ctx.beginPath();ctx.rect(L,0,w-L,Y);ctx.clip()
 ctx.lineJoin='round';ctx.lineCap='round';ctx.beginPath()
 for(let i=0;i<=96;i++){
 let u=i/96
 ctx.lineTo(x0+(x1-x0)*u,y0+(y1-y0)*u+Math.sin(u*Math.PI*24)*2.7)
 }
 ctx.lineWidth=5;ctx.strokeStyle='#091627';ctx.stroke()
 ctx.lineWidth=2;ctx.strokeStyle='#67ecd4';ctx.stroke()
 const x=Math.max(L+64,Math.min(w-64,(x0+x1)/2)),cy=(y0+y1)/2
 rect(x-59,cy-10,118,20,'#0c2635');txt('↗ グリッサンド',x,cy,12,'#86fce6',112)
 ctx.restore()
 }
 studio?.lines();const used=[]
 for(let [str,x,cy,size,width,alpha] of tags){
 ctx.globalAlpha=alpha
 let tw=Math.min(k*.95,Math.max(width-2,str.length*size*.58+4))
 let ty=cy
 for(let n=0;n<3&&used.some(([a,b,z])=>Math.abs(a-x)<(z+tw)/2&&Math.abs(b-ty)<size+.99);n++)ty-=size+2
 if(ty!==cy||tw>width){rect(x-tw/2,ty-size*.56,tw,size*1.12,'#172431');noteText(str,x,ty,size,'white',tw-1,650)}
 else noteText(str,x,ty,size,'#050b17',width-2,850)
 used.push([x,ty,tw])
 }
 ctx.globalAlpha=1
 if(waiting){active={};for(let n of targets)active[n]=[...fresh].some(v=>matchKey(v)===matchKey(n))?'#51dabc':'#ffcc67'}
 if(!hist)rect(L,Y,w-L,H,base)
 const alpha=val('keyAlpha')/100
 let keyLabels=[]
 const bright=get('brighter'),upcoming=new Map()
 if(get('previewNext')){
 const [a,b]=bounds()
 let next=data.find(e=>e[0]>pos+.001&&e[0]<b&&hands[e[3]].checked)
 if(!next&&get('loop'))next=data.find(e=>e[0]>=a&&e[0]<b&&hands[e[3]].checked)
 if(next)for(const e of data){
 if(e[0]>next[0])break
 if(e[0]===next[0]&&hands[e[3]].checked)upcoming.set(e[2],e[3]?'#78aff4':'#b39aed')
 }
 }
 function key(n,black){
 let mid=centres[n],W=k*(black?.61:1),x=mid-W/2,hh=black?H*.57:H
 let z=get('tint')?members[mod(n)]:null
 if(z?.rank===4&&!get('tension'))z=null
 ctx.globalAlpha=alpha
 rect(x,Y,W,hh,black?'#070f1d':'#e6edf5')
 if(z)rect(x+1,Y+1,W-2,hh-2,z.color)
 ctx.globalAlpha=1
 outline(x+.5,Y,W-1,hh,'#08111ee6',black?2:1)
 if(black)rect(x+1,Y+1,W-2,hh*.24,'#071020d9')
 let on=active[n]
 if(on&&bright){
 // Keep the chord badge and the player's outer mint outline independent.
 const inset=Math.min(W*.17,down.has(n)?4:1.5),bw=W-2*inset
 const grad=ctx.createLinearGradient(0,Y,0,Y+hh)
 grad.addColorStop(0,on);grad.addColorStop(.48,on+'df');grad.addColorStop(1,on+'68')
 rect(x+inset,Y+1,bw,hh-2,grad)
 outline(x+inset,Y+1,bw,hh-2,'#0a172b',2.5)
 outline(x+inset+1,Y+2,Math.max(1,bw-2),hh-4,on,2)
 }else if(on){rect(x+1,Y+(black?1:hh*.58),W-2,Math.max(3,hh*.07),on);outline(x+1,Y+1,W-2,hh-2,on,1.6)}
 keyLabels.push({n,black,z,mid,W,x,hh})
 }
 for(let n of visible)key(n,false)
 for(let n in centres)if(!scale.includes(mod(+n)))key(+n,true)
 let time=playing?scrollPos:tick(),mint='#50edc6'
 trail=trail.filter(r=>r.b===null||time-r.b<(h-Y)/s+2)
 if(hist)for(let r of trail){
 let x=centres[r.n];if(x==null)continue
 let bh=Math.max(2,((r.b??time)-r.a)*s),top=Y+(time-(r.b??time))*s,W=Math.max(2,Math.min(k*.23,10))
 ctx.globalAlpha=r.b===null?1:val('liveAlpha')/100
 rect(x-W/2,top,W,bh,mint);outline(x-W/2,top,W,bh,r.bad?'#ff545f':'#043e3d',r.bad?2:1);ctx.globalAlpha=1
 }
 const tonicPC=mod(shift(pos)),tonicText=note(tonicPC,pos)
 const romanNames=['Ⅰ','Ⅱ','Ⅲ','Ⅳ','Ⅴ','Ⅵ','Ⅶ']
 let bad=waiting?checkSet().wrong:[]
 for(let {n,black,z,mid,W,x,hh} of keyLabels){
 if(bright&&active[n]){
 const ink=active[n],cap=Y+(black?.17:.43)*hh
 const sw=Math.max(4,Math.min(W*(black?.84:.46),18)),sh=Math.max(5,H*.09)
 ctx.save();ctx.shadowColor=ink;ctx.shadowBlur=9
 rect(mid-sw/2,cap,sw,sh,'#071120')
 rect(mid-sw/2+1,cap+1,sw-2,sh-2,'#ffffff')
 ctx.restore()
 }
 if(down.has(n)){
 const err=bad.includes(n)
 outline(x+1.5,Y+1.5,W-3,hh-3,err?'#ff5b68':mint,3)
 let cy=Y+(showRoman?(black?.17:.605):(black?.32:.66))*hh
 ctx.beginPath();ctx.arc(mid,cy,Math.min(showRoman?hh*.1:6,W*.26),0,7);ctx.fillStyle=mint;ctx.fill();ctx.strokeStyle='#052d2e';ctx.lineWidth=1.3;ctx.stroke()
 if(err)txt('×',mid,Y-12,19,'#ff6b72',20)
 }
 let baseY=Y+hh
 if(showRoman){
 const diatonic=scale.indexOf(mod(n-tonicPC))
 if(diatonic>=0&&W>5){
 const fs=Math.min(13,W*.91,hh*(black?.34:.19)),yy=baseY-(black?.19:.103)*hh
 const width=Math.min(W-1,fs*1.65)
 rect(mid-width/2,yy-fs*.55,width,fs*1.1,diatonic===0?'#ffe29b':'#102033e8')
 txt(romanNames[diatonic],mid,yy,fs,diatonic===0?'#101c2a':'#edf6ff',width-1,diatonic===0?850:600)
 }
 }
 if(z&&W>7){
 let fs=showRoman?Math.min(13,hh*(black?.28:.17)):Math.min(13,hh*.25),yy=baseY-(showRoman?hh*(black?.54:.306):(black?9:hh>63?21:10))
 rect(mid-Math.min(W-2,25)/2,yy-fs*.6,Math.min(W-2,25),fs*1.2,z.color)
 txt(z.name,mid,yy,fs,contrast(z),W-2,800)
 }
 if(keyNames.selectedIndex===0&&mod(n)===tonicPC){
 const upper=black||(z&&hh<=63)
 const space=upper?Math.min(hh-(z?17:2),H*.48):hh
 const size=Math.min(12,space-4,W*1.1)
 if(size>=7){
 const yy=upper?Y+size*.5+3:baseY-7
 ctx.lineWidth=2.6;ctx.strokeStyle='#101c2a';ctx.font='750 '+size+'px system-ui,sans-serif';ctx.textBaseline='middle';ctx.textAlign='center'
 ctx.strokeText(tonicText,mid,yy,W-2);txt(tonicText,mid,yy,size,'white',W-2,750)
 }else rect(x+1,Y+2,W-2,2,'#ffffff')
 }
 if(keyNames.selectedIndex===1&&!black&&(!z||hh>63)&&W>10){let yy=baseY-7
 ctx.lineWidth=2.6;ctx.strokeStyle='#0e1929';ctx.font='650 10px system-ui,sans-serif';ctx.textBaseline='middle';ctx.textAlign='center'
 let name=n%12===0?'C'+(n/12-1):names[pitch(n)]
 ctx.strokeText(name,mid,yy,W-2);txt(name,mid,yy,10,'white',W-2)
 }
 }
 if(pedDown.size&&pedStart===null)pedStart=time
 pedPast=pedPast.filter(r=>time-r[1]<(h-Y)/s+2)
 const seePed=get('showPed')
 if(pedals.hidden===seePed)pedals.hidden=!seePed
 if(seePed){
 const px=L?L-11:1
 let scoreDown=false
 rect(px,0,10,h,'#090f1bad')
 for(let j=0;j<pedalMarks.length;j++){
 const [a,on]=pedalMarks[j]
 if(a>high)break
 const b=pedalMarks[j+1]?.[0]??END
 if(!on||b<low)continue
 if(a<=pos&&pos<b)scoreDown=true
 const top=Math.max(0,y(b)),end=Math.min(hist?h:Y,y(a))
 if(end>top)rect(px+1,top,4,Math.max(1,end-top-1),'#c4d6ed')
 if(y(a)>=0&&y(a)<(hist?h:Y))rect(px,y(a)-2,6,2,'#ffffff')
 }
 if(pedals.children[1].hidden!==!pedalMarks.length)pedals.children[1].hidden=!pedalMarks.length
 pedals.children[1].classList.toggle('lit',scoreDown)
 pedals.children[2].classList.toggle('lit',!!pedDown.size)
 if(hist)for(const [a,b]of pedPast)rect(px+6,Y+(time-b)*s,4,Math.max(1,(b-a)*s),mint)
 if(pedDown.size)rect(px+6,Y-5,4,5+(hist?(time-pedStart)*s:0),mint)
 }
 takes?.velocity(centres,Y,H,k);rect(0,Y-1.5,w,3,'#f1f7ff');if(playing&&pre>0&&studio?.counting)txt(Math.ceil(pre*tempo/12000),w/2,Y*.42,52,'white',90)
 if(bright)for(const {n,mid,W}of keyLabels){
 if(!active[n])continue
 const width=Math.min(k*.85,W,40)
 ctx.save()
 ctx.shadowColor=active[n];ctx.shadowBlur=13
 rect(mid-width/2,Y-4,width,7,active[n])
 rect(mid-width*.36,Y-2,width*.72,3,'#fff')
 ctx.restore()
 }
 for(const [n,ink] of upcoming){
 const x=centres[n],width=Math.min(16,k*.52)
 if(x==null)continue
 rect(x-width/2-1,Y+2,width+2,5,'#09101e')
 rect(x-width/2,Y+3,width,3,ink)
 }
 for(let n of down){if(n<visible[0])below=true;if(n>visible.at(-1))above=true}
 if(below||above)txt((below?'◀ 低音 ':'')+(above?'高音 ▶':''),L+55,14,12,'#ffcb78',105)
 if(hist&&!playing&&!frozen&&trail.length){rect(w-144,h-22,144,22,'#0b1826ed');txt('入力は実時間・比較停止',w-72,h-11,11,mint,140)}
}

const pickJSON=mk('input','jsonFile');pickJSON.type='file';pickJSON.accept='.json';pickJSON.hidden=true
const titleBtn=btn('songOpen','曲を開く',()=>$('songs').showModal())
topTitle.after(titleBtn)
const dlg=mk('dialog','songs')
dlg.innerHTML='<header><b>楽曲の切り替え</b><button onclick="this.closest(\'dialog\').close()">閉じる</button></header><p>内蔵曲を選択すると練習画面に戻ります。追加4曲はPDFから採譜した試作版です。音価・主旋律・和声には推定を含みます。</p><div class="row" id="io"></div><p id="msg"></p>'
main.append(dlg);dlg.append(pickJSON)
$('io').append(btn('openFile','JSON 読込',()=>pickJSON.click()),btn('etude','保持と打ち直し',()=>install(study)),btn('demo','旧形式の練習曲',()=>install(example)),btn('saveJSON','現在の解析データを保存',saveSong),btn('restore','八月、某、月明かりに戻る',()=>install(null)))
const study=JSON.parse(document.getElementById("study").textContent)
const example=JSON.parse(document.getElementById("demoData").textContent)
