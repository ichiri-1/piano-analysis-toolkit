function moveKey(v,m){
 $('wkDialog').close()
 $('loop').checked=false
 if($('key').value!==v){
 $('key').value=v;calibrating=false;trim=0;clearKeys();transpose();linkInfo()
 }
 jumpTo(m)
}
function whiteRanges(v){
 const ok=Array(BARS+1).fill(true),played=Array(BARS+1).fill(false)
 for(let i=0;i<original.length;i++){
 const [a,b,n,l]=original[i];if(!hands[l].checked)continue
 const white=scale.includes(mod(v==='w'?song.white.pitches[i]:sounding[i]+Number(v)))
 for(let m=1+Math.floor(a/48);m<=1+Math.floor(b/48);m++){played[m]=true;if(!white)ok[m]=false}
 }
 let list=[]
 for(let m=1;m<=BARS;m++)if(ok[m]&&played[m]){
 if(list.length&&list.at(-1)[1]===m-1)list.at(-1)[1]=m
 else list.push([m,m])
 }
 return list
}
$('wkClose').onclick=()=>$('wkDialog').close()
$('wkOpen').onclick=()=>{
 const list=$('wkList');list.replaceChildren()
 let values=[...new Set([$('key').value,...Array.from($('key').options,o=>o.value)])]
 const side=hands[0].checked?(hands[1].checked?'両手':'右手'):(hands[1].checked?'左手':'左右ともオフ')
 for(const v of values){
 const row=document.createElement('section'),heading=document.createElement('b'),ranges=whiteRanges(v)
 const option=Array.from($('key').options).find(o=>o.value===v)
 heading.textContent=(v===$('key').value?'選択中　':'')+option.textContent.split(' ｜ 白鍵')[0].split('｜全')[0]+'　'+side+'　'+ranges.reduce((n,[a,b])=>n+b-a+1,0)+'小節'
 row.append(heading)
 for(const [a,b] of ranges){
 const btn=document.createElement('button')
 btn.textContent=a===b?String(a):a+'〜'+b
 btn.onclick=()=>moveKey(v,a)
 row.append(btn)
 }
 list.append(row)
 }
 $('wkDialog').showModal()
}

const get=id=>$(id).checked,val=id=>Number($(id).value),main=document.querySelector('main'),head=main.querySelector('header'),mk=(tag,id,txt)=>{let el=document.createElement(tag);el.id=id;el.textContent=txt||'';return el}
function move(parent,...nodes){for(let el of nodes){if(typeof el==='string')el=$(el);parent.append(el.closest('label')||el)}}
function btn(id,name,run){let b=mk('button',id,name);b.onclick=run;return b}
function menu(id,str){let s=mk('select',id);for(let a of str.split('|'))s.add(new Option(a,a));s.title=str.split('|')[0];return s}
const preset=menu('preset','和声学習|演奏集中|楽譜練習|演奏分析|カスタム'),spanMenu=menu('spanMenu','曲の音域|MX61|全音域|指定音域'),theme=menu('theme','ネイビー|チャコール|高コントラスト')
const keyNames=menu('keyNames','主音のみ|全白鍵（ドレミ）|なし|調の度数（Ⅰ〜Ⅶ）')
const nameChoice=mk('label','')
keyNames.selectedIndex=3
nameChoice.append('鍵盤の表示 ',keyNames)
keyNames.title='ローマ数字は運指の調の度数。R・3・5などはコードの根音からの度数'
$('options').append(nameChoice)
const checks={brighter:'お手本の鍵盤を強調',shadeBars:'小節の濃淡',shadeBlack:'黒鍵の縦背景',showPed:'ペダル（譜面・入力）',previewNext:'次の打鍵を上端に予告',strip:'上部の進行',lane:'コードレーン',history:'演奏履歴',tension:'テンションの色',outside:'コード外音 ＊',detailsOn:'和声の詳細'}
const sliders={keyAlpha:['鍵盤の不透明度',10,100,74],pastAlpha:['過去の楽譜',0,100,25],liveAlpha:['自分の履歴',5,100,96],heightKeys:['鍵盤の高さ',6,24,13],pastSize:['履歴の高さ',5,48,23]}
for(let [id,txt] of Object.entries(checks)){let l=mk('label',''),e=mk('input',id);e.type='checkbox';e.checked=true;l.append(e,txt);$('options').append(l)}
$('previewNext').checked=false
$('previewNext').parentNode.title='次に弾く音だけを鍵盤上端の短い線で示します'
const pedals=mk('span','pedals')
pedals.innerHTML='<b>Ped.</b> <span>譜</span> <span>自</span>'
pedals.title='左の細線と「譜」は内蔵曲のペダル指示、右のミント色と「自」は実際のペダル入力（CC64）'
for(let [id,[txt,min,max,v]]of Object.entries(sliders)){let l=mk('label',''),e=mk('input',id),o=mk('small','');e.type='range';Object.assign(e,{min,max,value:v});l.append(txt,e,o);e.oninput=()=>o.textContent=e.value+'%';e.oninput();$('options').append(l)}
for(let i=12;i<=108;i++)for(let id of ['lo','hi'])$(id).add(new Option(pitchText(i),i))
$('lo').value=36;$('hi').value=96
$('notation').add(new Option('度数なし','none'))
$('notation').options[1].text='根音からの度数'
$('view').options[2].text='原譜を隠す'
$('zoom').min=25;$('zoom').step=1
const barsAhead=()=>val('zoom')===33?3:100/val('zoom')
const zoomOut=mk('output','zoomOut')
$('zoom').after(zoomOut)
$('zoom').oninput=()=>{zoomOut.textContent=+barsAhead().toFixed(2)+'小節';$('zoom').setAttribute('aria-valuetext',zoomOut.textContent)}

let topTitle=head.querySelector('h1')
const settingsBtn=btn('preferences','表示・設定',()=>$('prefs').showModal())
move($('devices'),'port','anyOct','align','linkInfo','clearKeys')
move($('more'),'wkOpen','view','roles','tint',theme)
move($('extras'),'legend','harmony')
$('advanced').onclick=()=>{$('prefs').close();$('settings').showModal()}
move($('bars'),'from','to','loop')
$('bars').insertBefore(document.createTextNode('開始 '),$('from'));$('bars').insertBefore(document.createTextNode(' 終了 '),$('to'))
const rangeBtn=btn('selectRange','範囲選択',()=>{anchor=null;selecting=!selecting;stamp=''})
move($('transport'),'home','previous','start','next','left','right','speed','rate','repeat',btn('rangeOpen','反復設定',()=>$('loops').showModal()),rangeBtn,'vol','level')
move($('info'),'now','members',mk('span','legendMini','左手　右手　主旋律　自分　＊ コード外'),'goalNotes','played')
$('legendMini').innerHTML='<i>左手</i><i>右手</i><i>主旋律</i><i>自分</i>＊ コード外'
move(head,'section','prevBar','where','nextBar',preset,'connectMidi','waitMode',settingsBtn,'full')
move($('nav'),'notation',spanMenu,'zoom')
move($('more'),'sheetid')
move($('extras'),'show')
$('show').hidden=true
const aux=mk('div','aux');aux.className='row';head.after(aux)
move(aux,'key','nav')
aux.hidden=true
const foldTop=btn('foldTop','上部 ▲',()=>{
 head.hidden=!head.hidden
 foldTop.textContent=head.hidden?'⌄':'⌃'
 foldTop.setAttribute('aria-expanded',String(!head.hidden))
})
foldTop.title='曲名と操作欄を折りたたむ／開く'
const toggleZoom=btn('toggleZoom','移調・ズーム ▾',()=>{
 aux.hidden=!aux.hidden
 toggleZoom.textContent=aux.hidden?'移調・ズーム ▾':'移調・ズーム ▴'
 toggleZoom.setAttribute('aria-expanded',String(!aux.hidden))
})
$('info').prepend(foldTop);$('info').append(pedals)
$('info').append($('keyboardInfo'),toggleZoom)
aux.append(btn('threeBars','3小節に戻す',()=>{$('zoom').value=33;$('zoom').oninput();preset.selectedIndex=4}))

$('midibar').remove();$('controls').remove()
$('goalNotes').textContent=''
$('goalNotes').title='正解待ちでは不足音と余分な音を表示'
$('settings').querySelector('header').append(btn('backPrefs','表示設定',()=>{$('settings').close();$('prefs').showModal()}))
function applyLayout(){document.body.classList.toggle('external',!sheets.length);
 document.body.dataset.theme=theme.selectedIndex
 $('flow').hidden=!get('strip');$('info').classList.toggle('less',!get('detailsOn'))
 $('view').onchange()
 $('customRange').hidden=spanMenu.selectedIndex!==3
 stamp=''
}
function choose(){
 const p=preset.selectedIndex;if(p===4)return
 $('view').selectedIndex=p===2?0:2
 $('notation').value='degree'
 Object.entries({strip:p!==1,lane:p!==1,history:p!==2,detailsOn:p===0,tint:p!==1,roles:true,tension:true,outside:p!==1}).forEach(([id,v])=>$(id).checked=v)
 for(let [id,v]of Object.entries({keyAlpha:p===3?54:74,pastAlpha:25,liveAlpha:96,heightKeys:13,pastSize:p===3?38:16,zoom:p===3?85:33})){ $(id).value=v;if($(id).oninput)$(id).oninput()}
 applyLayout()
}
preset.onchange=choose
for(let id of [...Object.keys(checks),...Object.keys(sliders),'view','theme','notation','tint','roles','zoom','spanMenu','lo','hi']){
 $(id).addEventListener('change',()=>{preset.selectedIndex=4;applyLayout()})
}
choose()
function bounds(){let d=rawBounds();return studio&&get("loop")&&!waiting?studio.extra(d):d}
function rawBounds(){return get('loop')?exact||[(number('from')-1)*48,Math.max(number('from'),number('to'))*48]:[0,END]}
function cancelLoop(){exact=null;$('loop').checked=false;anchor=null;selecting=false;stamp='';reset();if(waiting&&!targets.length)seekGoal(pos)}
function repeatAt(a,b){
 exact=[a,b];$('from').value=Math.floor(a/48)+1;$('to').value=Math.ceil(b/48)
 $('loop').checked=true;selecting=false;anchor=null;stamp='';setpos(a)
}
$('loop').onchange=()=>{exact=null;if(get('loop'))setpos(bounds()[0]);else cancelLoop()}
$('runBars').onclick=()=>{$('loops').close();$('loop').checked=true;$('loop').onchange()}
$('stopLoop').onclick=()=>{$('loops').close();cancelLoop()}
$('rangeOpen').addEventListener('click',()=>{
 const panel=$('phraseList');panel.replaceChildren()
 for(const x of flow){
 const g=x.group;if(!g||g.a!==x.a)continue
 const row=btn('','',()=>{repeatAt(g.a,g.b);$('loops').close()})
 if(pos>=g.a&&pos<g.b)row.className='here'
 row.append(mk('span','',(1+Math.floor(g.a/48))+'–'+Math.ceil(g.b/48)),mk('b','',g.pat),mk('small','',flow.filter(v=>v.group===g).map(v=>v.degree).join(' → ')))
 panel.append(row)
 }
 if(!panel.children.length)panel.textContent='この曲には登録されたまとまりがありません。'
})
$('runGroup').onclick=()=>{let x=flow[current()];let {a,b}=x.group||x;repeatAt(a,b);$('loops').close()}
for(let id of ['from','to'])$(id).onchange=()=>{exact=null;if(get('loop'))$('loop').onchange()}
function pick(i){
 let x=flow[i]
 if(!selecting){cancelLoop();setpos(x.a)}
 else if(anchor===null){anchor=i;stamp=''}
 else repeatAt(Math.min(flow[anchor].a,x.a),Math.max(flow[anchor].b,x.b))
}
function ribbon(w){
 const ix=current(),limit=w<560?5:w<950?8:12
 const [a,b]=rawBounds(),id=[ix,w,a,b,anchor,selecting].join('/')
 if(id===stamp)return
 stamp=id;rangeBtn.textContent=!selecting?'範囲選択':anchor===null?'始点を選択 ×':'終点を選択 ×'
 rangeBtn.setAttribute('aria-pressed',String(selecting));if(!get('strip')&&selecting)$('flow').hidden=false
 else $('flow').hidden=!get('strip')
 const strip=$('flow')
 if(strip.hidden||!flow.length)return
 const width=strip.clientWidth
 if(!width)return
 let r=ribbon.layout
 if(!r||r.source!==flow||r.width!==width){
  const track=mk('div','phraseTrack'),cells=[],blocks=[],stops=[]
  const unit=(width-24)/(width>=1450?12:width>=1090?10:width>=810?8:width>=630?6:width>=460?5:4)
  let x=0
  for(let i=0;i<flow.length;){
   const g=flow[i].group,cluster=mk('div','')
   cluster.className=g?'cluster grouped':'cluster'
   const first=i,left=x
   let tag=null
   if(g){
    tag=btn('',g.pat+'  ↻',()=>repeatAt(g.a,g.b))
    tag.title=g.pat+' ／ 第'+(1+Math.floor(g.a/48))+'〜'+Math.ceil(g.b/48)+'小節を反復'
    cluster.append(tag)
   }
   x+=2
   do{
    const j=i++,y=flow[j],cell=btn('','',()=>pick(j))
    const span=Math.round(64*Math.max(Math.min(58,unit*.72),Math.min(unit*2,width*.43,(y.b-y.a)/48*unit)))/64-2
    cell.className='cell'
    cell.style.flex='0 0 '+span+'px'
    cell.style.setProperty('--cw',span+'px')
    cell.title=((y.b-y.a)/48)+'小節 ／ 第'+(1+Math.floor(y.a/48))+'小節 ／ '+y.key+' 調 ／ '+y.name
    const name=y.name+(j&&local(flow[j-1].a)!==local(y.a)?' · '+y.key+'調':'')
    const strong=mk('strong','',y.degree),small=mk('small','',name)
    strong.style.fontSize='min(clamp(16px,2.35vh,21px),'+span/Math.max(3.2,y.degree.length*.62+.5)+'px)'
    small.style.fontSize='min(11px,'+span/Math.max(4,name.length*.61+.65)+'px)'
    cell.append(strong,small);cluster.append(cell)
    cells.push({cell,cluster,left:x,right:x+span})
    x+=span+2
   }while(g&&i<flow.length&&flow[i].group===g)
   blocks.push({first,end:i,left,right:x,tag,cluster})
   cluster.style.width=(x-left)+'px';track.append(cluster);x+=4
  }
  // One stationary view per phrase. Only long phrases need a second view.
  for(let k=0;k<cells.length;){
   const start=k,group=flow[k].group
   while(++k<cells.length&&flow[k].group===group&&cells[k].right-cells[start].left<=width*(group ? .67 : .32)){}
   const lo=cells[start].left-2,hi=cells[k-1].right+2
   let target=(lo+hi)/2-width*.385
   const prev=cells[start-1],next=cells[k]
   if(prev)target=Math.min(target,prev.left-2)
   if(next)target=Math.max(target,Math.min(lo-2,next.right+2-width))
   const edge=cells.find(c=>c.left<=target&&c.right>=target)
   if(edge&&Math.min(target-edge.left,edge.right-target)<width*.049)
    target=target-edge.left<edge.right-target?edge.left-2:edge.right+2
   target=Math.max(0,Math.min(x-4-width,target,lo-2))
   target=Math.max(target,hi-width,0)
   for(let j=start;j<k;j++)stops[j]=target
  }
  strip.replaceChildren(track)
  r=ribbon.layout={source:flow,width,cells,track,blocks,stops,ix:-1}
 }
 const offset=r.stops[ix],old=r.ix
 if(old!==ix){
  const smooth=old>=0&&ix===old+1&&offset>r.offset&&offset-r.offset<width*.7&&!matchMedia('(prefers-reduced-motion: reduce)').matches
  r.track.style.transition=smooth?'transform 235ms cubic-bezier(.25,.72,.35,1)':'none'
  r.track.style.transform='translateX('+(-offset)+'px)'
  for(const block of r.blocks){
   const {cluster,first,end,tag,left,right}=block
   cluster.classList.toggle('currentPhrase',ix>=first&&ix<end)
   if(tag){
    const l=Math.max(left,offset),size=Math.min(right,offset+width)-l
    const caption=(left<offset-5?'… ':'')+flow[first].group.pat+(right>offset+width+5?' …':'')+'  ↻'
    if(tag.textContent!==caption)tag.textContent=caption
    tag.tabIndex=size>=48?0:-1
    tag.style.setProperty('--tag-left',Math.max(0,l-left-1)+'px')
    tag.style.setProperty('--tag-size',Math.max(0,size-2)+'px')
   }
  }
  r.ix=ix;r.offset=offset
 }
 for(let j=0;j<r.cells.length;j++){
  const {cell,left,right}=r.cells[j],y=flow[j]
  const cls='cell'+(j===ix?' active':j<ix?' before':j===ix+1?' upNext':'')+(anchor===j||get('loop')&&y.a<b&&y.b>a?' chosen':'')
  if(cell.className!==cls)cell.className=cls
  if(j===ix)cell.setAttribute('aria-current','step')
  else if(j===old)cell.removeAttribute('aria-current')
  const tab=left>=offset-1&&right<=offset+width+1?0:-1
  if(cell.tabIndex!==tab)cell.tabIndex=tab
 }
}
let frozen=false,trail=[],pressed=new Map(),clock=0,clockTime=performance.now()
function wipe(){pedPast=[];pedStart=null;frozen=false;trail=[];pressed.clear();clock=0;clockTime=performance.now()}
function tick(){if(frozen)return clock;
 let t=performance.now();if(!playing)clock+=(t-clockTime)*22/1000;clockTime=t
 return playing?Math.min(bounds()[1],scorePosition(scoreTime(pos)+Math.max(0,t-last-pre)*tempo/1000)):clock
}
function capture(n,on){if(frozen&&on)wipe();
 let t=tick()
 if(on){let entry={n,a:t,b:null,bad:waiting&&!targets.some(x=>matchKey(x)===matchKey(n))};trail.push(entry);pressed.set(n,entry)}
 else if(pressed.has(n)){pressed.get(n).b=t;pressed.delete(n)}
}
let signature='',visible=[],centres={},hit=[]
