// PDF p.7: diagonal glissando from the low cluster into bar 123.
// Keep the performance gesture outside the score and the MIDI target list.
function aiSweep(){
 return song.title==='藍二乗'&&song.evidence?.edition==='藍二乗・122小節グリッサンド'&&[3,5,6].includes(stage)
}
function sweepPlayback(){
 const pitches=[24,26,28,29,31,33,35,36,38,40,41,43,45,47,48,50,52,53]
 return pitches.map((p,i)=>{
 const t=5844+i*12/pitches.length
 return [t,t,p,1,52+i,p,false,true]
 })
}
function prepPlayback(){
 if(aiSweep()&&$('expr').checked){
 playNotes=data.concat(sweepPlayback(),guideEnabled?guideNotes:[]).sort((x,y)=>x[0]-y[0])
 return
 }
 playNotes=data
 if(!guideNotes.length||!guideEnabled)return
 const same=new Set(guideNotes.map(e=>e[0]+'_'+e[5]))
 playNotes=data.filter(e=>!same.has(e[0]+'_'+e[5])).concat(guideNotes).sort((a,b)=>a[0]-b[0])
}
function guidePhrase(start,stop){
 if(!melodyGuideStage()||!guideEnabled||!$('sound').checked||stop<=start)return
 audio()
 reset()
 const base=ac.currentTime+.008,cut=base+(scoreTime(stop)-scoreTime(start))/tempo
 for(const e of guideNotes){
 if(e[0]>=stop)break
 if(e[0]>=start)tone(e,(scoreTime(e[0])-scoreTime(start))/tempo,base,cut)
 }
}
let audioTime=0, cycleOffset=0
const voicesPending=new Set()
let held=[]
function queueFrom(pos){held=playNotes.filter(e=>e[0]<pos-.01&&e[1]>pos).map(e=>[pos,...e.slice(1)]);idx=playNotes.findIndex(e=>e[0]>=pos-.01);if(idx<0)idx=playNotes.length}
let frameAnchor=null
var studio,geo,boxes=[],savedLoops;var takes;function reset(){
 frameAnchor=null
 for(const src of voicesPending)src.stop()
 voicesPending.clear()
 if(bus){bus.disconnect();bus=null}
 if(ac){bus=ac.createGain();bus.connect(volume);bus.connect(wet.room);audioTime=ac.currentTime}
 cycleOffset=0;prepPlayback()
 activeClock=song.scoreExpression?.length&&$('expr').checked?expressionClock(song):null
 if(activeClock)playNotes=expressNotes(playNotes,song)
 queueFrom(pos);last=performance.now();takes?.cue()
}
function setpos(p){wipe();if(get('loop')&&(p<bounds()[0]||p>=bounds()[1]))cancelLoop();if(waiting){seekGoal(Math.max(0,p));return}pos=Math.max(0,Math.min(END,p));pre=0;reset()}
function play(){if(!playing){if(!frozen)wipe();frozen=false}else{for(const r of pressed.values())r.b=pos;pressed.clear();clock=pos;clockTime=performance.now();frozen=true}if(waiting){endWait('');if(get('loop')&&exact)pos=exact[0]}audio();playing=!playing;if(playing){if(pos>=END){wipe();pos=0}pre=500}reset();if(playing)studio?.count();takes?.cue();$('start').textContent=playing?'Ⅱ 一時停止':'▶ 再生'}
let volume,limiter,wet,external=null,samples=new Map();
function audio(){
 if(!ac){
 ac=new AudioContext();volume=ac.createGain();volume.gain.value=+$('vol').value/100;
 limiter=ac.createDynamicsCompressor();for(const [key,value] of Object.entries({threshold:-10,knee:8,ratio:10,attack:.003,release:.19}))limiter[key].value=value;
 volume.connect(limiter);limiter.connect(ac.destination);
 wet=ac.createGain();wet.gain.value=.12;wet.connect(volume);
 let ir=ac.createBuffer(2,Math.floor(ac.sampleRate*1.45),ac.sampleRate);
 for(let ch=0;ch<2;ch++){const a=ir.getChannelData(ch);for(let i=0;i<a.length;i++)a[i]=(Math.random()*2-1)*Math.exp(-6*i/a.length)}
 const room=ac.createConvolver();room.buffer=ir;room.connect(wet);wet.room=room;
 }
 ac.resume()
}
$('vol').oninput=()=>{$('level').textContent=$('vol').value+'%';if(ac)volume.gain.setTargetAtTime(+$('vol').value/100,ac.currentTime,.018)}
function builtin(n){
 const root=Math.max(21,Math.min(96,21+3*Math.round((n-21)/3)))
 if(!samples.has(root)){
 const raw=atob(bank[(root-21)/3]),b=ac.createBuffer(1,160000,32000),a=b.getChannelData(0)
 for(let j=0;j<a.length;j++)a[j]=((raw.charCodeAt(j*2)|raw.charCodeAt(j*2+1)<<8)<<16>>16)/32768
 samples.set(root,{b,root})}
 return samples.get(root)
}
let pedalMarks=[],dynamics=[],ramps=[],artMarks={},rolls=[],boost=[]
function tone([a,b,n,l,v,real,guide,sweep],delay,base=ac.currentTime,cut=Infinity){n=real??n;
 let length=b-a+1,detached=false
 if($('expr').checked){
 const m=1+Math.floor(a/48),r=1+a/48,mark=artMarks[a+'/'+l]||0
 let delta=dynamics.findLast(d=>d[0]<=m)[1]
 for(const [x,y,g] of ramps)if(x<=r&&r<y)delta+=g*(r-x)/(y-x)
 delta+=boost.find(x=>x[0]===a)?.[1]??0
 v=Math.min(118,Math.max(30,v+delta+(mark&1?9:0)))
 detached=!!(mark&2)
 if(detached)length=Math.max(1,length*.46)
 const rollSpec=rolls.find(([start,end,h])=>a>=start&&a<end&&(h===2||l===h))
 if(!guide&&rollSpec){
 const roll=data.filter(e=>e[0]===a&&(rollSpec[2]===2||e[3]===l)).map(e=>e[5]).sort((x,y)=>x-y)
 let offset=Math.max(0,roll.indexOf(n))*Math.min(.026,.78/tempo)
 delay+=offset;length=Math.max(1,length-offset*tempo)
 }
 }
 if($('pedal').checked){
 const off=a+length,ix=pedalMarks.findLastIndex(e=>e[0]<=off)
 if(ix>=0&&pedalMarks[ix][1]){
 const stop=pedalMarks[ix+1]?.[0]??off
 length=Math.max(length,Math.min(stop-a,length+96))
 }
 }

 if((!guide&&!hands[l].checked)||!$('sound').checked)return
 const z=external?.(n,v)||builtin(n),t=base+Math.max(0,delay),dur=(activeClock?scoreTime(a+length)-scoreTime(a):length)/tempo; if(t>=cut)return
 const src=ac.createBufferSource(),g=ac.createGain(),pan=ac.createStereoPanner(),filter=ac.createBiquadFilter();
 src.buffer=z.b;src.playbackRate.value=2**((n-z.root)/12);
 if(z.loop){src.loop=true;src.loopStart=z.loop[0];src.loopEnd=z.loop[1]}
 pan.pan.value=Math.max(-.31,Math.min(.31,(n-60)*.009));
 filter.type='lowpass';filter.frequency.value=3600+v*65;filter.Q.value=-3;
 const amp=(guide?.46:.39)*(v/90)**1.5,release=sweep?.065:detached?.095:(n<52?.32:.23),hold=sweep?Math.min(dur,.035):Math.min(dur+.038,4);
 g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(amp,t+.003);
 g.gain.exponentialRampToValueAtTime(amp*Math.exp(-hold*(z.loop?1.65:.12)),t+hold)
 g.gain.exponentialRampToValueAtTime(.00005,t+hold+release);
 src.connect(filter);filter.connect(g);g.connect(pan);pan.connect(bus);src.start(t);src.stop(Math.min(cut,t+hold+release+.01))
 voicesPending.add(src);src.onended=()=>voicesPending.delete(src)
}
function custom(buf){
 const d=new DataView(buf),u=p=>d.getUint16(p,true),i=p=>d.getInt16(p,true),w=p=>d.getUint32(p,true),tag=p=>String.fromCharCode(...new Uint8Array(buf,p,4));
 function parts(p,end){const a=[];while(p+8<=end){let len=w(p+4),list=tag(p)==='LIST';if(p+8+len>end)throw Error();a.push({id:list?tag(p+8):tag(p),p:p+(list?12:8),end:p+8+len});p+=8+len+(len%2)}return a}
 const children=x=>parts(x.p,x.end),find=(a,id)=>a.find(q=>q.id===id),main=parts(12,buf.byteLength),zones=[];
 if(tag(0)!=='RIFF')throw Error();
 if(tag(8)==='sfbk'){
 const pd=children(find(main,'pdta')),loc=k=>find(pd,k).p,pcm=find(children(find(main,'sdta')),'smpl');
 function lists(start,end,prefix,op){
 const bag=loc(prefix+'bag'),gen=loc(prefix+'gen'),all=[];let global={}
 for(let j=start;j<end;j++){let z={...global};for(let t=u(bag+4*j);t<u(bag+4*j+4);t++){const h=gen+4*t;z[u(h)]=i(h+2)}
 if(op in z)all.push(z);else global=z}return all}
 let p=loc('phdr'),pe=find(pd,'phdr').end;for(let h=p;h+76<=pe;h+=38)if(!u(h+20)&&!u(h+22)){p=h;break}
 for(const pr of lists(u(p+24),u(p+62),'p',41)){
 const ins=loc('inst')+22*pr[41];
 for(const z of lists(u(ins+20),u(ins+42),'i',53)){
 const h=loc('shdr')+46*z[53],s=w(h+20),e=w(h+24),rate=w(h+36);
 if(e<=s||pcm.p+2*e>pcm.end||rate<8000||rate>96000)continue
 const root=(z[58]>=0?z[58]:d.getUint8(h+40))-(z[51]||0)-(pr[51]||0)-((z[52]||0)+(pr[52]||0)+d.getInt8(h+41))/100
 zones.push({lo:Math.max((pr[43]||0)&255,(z[43]||0)&255),hi:Math.min((pr[43]??32512)>>8,(z[43]??32512)>>8),vl:(z[44]||0)&255,vh:(z[44]??32512)>>8,root,rate,p:pcm.p+2*s,len:e-s,loop:z[54]&1?[(w(h+28)-s)/rate,(w(h+32)-s)/rate]:null})
 }}
 }else if(tag(8)==='DLS '){
 const pool=find(main,'wvpl'),waves=children(pool),pt=find(main,'ptbl');
 const instruments=children(find(main,'lins')),ins=instruments.find(q=>{const h=find(children(q),'insh').p;return w(h+4)===0&&w(h+8)===0})||instruments[0];
 for(const r of children(find(children(ins),'lrgn'))){
 const a=children(r),h=find(a,'rgnh').p,idx=w(find(a,'wlnk').p+8),wave=pt?waves.find(q=>q.p-12-pool.p===w(pt.p+w(pt.p)+idx*4)):waves[idx];
 if(!wave)continue;
 const ch=children(wave),fmt=find(ch,'fmt ').p,data=find(ch,'data'),ws=(find(a,'wsmp')||find(ch,'wsmp'))?.p;
 if(!ws||u(fmt)!==1||u(fmt+14)!==16)continue;
 const rate=w(fmt+4),lp=ws+w(ws),stride=u(fmt+2);
 zones.push({lo:u(h),hi:u(h+2),vl:u(h+4),vh:u(h+6),root:u(ws)-i(ws+2)/100,p:data.p,len:Math.floor((data.end-data.p)/(2*stride)),stride,rate,loop:w(ws+16)?[w(lp+8)/rate,(w(lp+8)+w(lp+12))/rate]:null})
 }
 }else throw Error();
 if(!zones.length)throw Error()
 return (n,v)=>{
 const z=zones.find(z=>z.lo<=n&&n<=z.hi&&z.vl<=v&&v<=z.vh)
 if(!z||!z.len||!Number.isFinite(z.root)||z.rate<8000||z.rate>96000)return null
 if(!z.b){const size=Math.min(z.len,z.rate*7),b=ac.createBuffer(1,size,z.rate),a=b.getChannelData(0);let peak=1;
 for(let j=0;j<size;j++){a[j]=i(z.p+2*j*(z.stride||1));peak=Math.max(peak,Math.abs(a[j]))}
 for(let j=0;j<size;j++)a[j]*=.78/peak
 z.b=b;if(z.loop&&!(z.loop[0]>=0&&z.loop[1]<=b.duration&&z.loop[0]<z.loop[1]))z.loop=null}
 return z}
}
$('load').onclick=()=>$('file').click()
$('file').onchange=async()=>{const f=$('file').files[0];if(!f)return;audio();try{
 if(f.size>536870912)throw Error();const z=custom(await f.arrayBuffer());if(!z(60,82))throw Error();
 external=z;$('status').textContent=f.name;reset()
 }catch{external=null;$('status').textContent='読み込めないため、内蔵ピアノを使用中';reset()}$('file').value=''}
$('back').onclick=()=>{external=null;$('status').textContent='内蔵グランドピアノ';reset()}
