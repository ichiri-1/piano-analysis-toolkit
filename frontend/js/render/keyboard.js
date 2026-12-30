// Stored song data uses 48 ticks per measure. Legacy shortBar means two beats.
function measureTicks(track,measure){
 return track.shortBar===measure ? (track.shortBarTicks??24) : 48
}
function inBarGap(track,t){
 return t%48>=measureTicks(track,1+Math.floor(t/48))
}
function realTick(t,track=song){
 const gap=track.shortBar ? 48-measureTicks(track,track.shortBar) : 0
 const cut=track.shortBar ? 48*track.shortBar-gap : Infinity
 return Math.max(0,t-(track.pickup||0)-Math.min(gap,Math.max(0,t-cut)))
}
function gridTick(t,track=song){
 const start=t+(track.pickup||0)
 const gap=track.shortBar ? 48-measureTicks(track,track.shortBar) : 0
 return start+(track.shortBar && start>=track.shortBar*48-gap ? gap : 0)
}
function fmt(t){let sec=Math.floor(scoreTime(t)*5/BPM);return Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0')}
// Playback follows Web Audio, independently of display refresh.
function pumpAudio(){
 if(!playing)return
 const now=ac.currentTime
 let elapsed=Math.max(0,now-audioTime)
 audioTime=now;last=performance.now()
 const lead=Math.min(elapsed,pre/1000)
 pre=Math.max(0,pre-lead*1000)
 const [start,end]=bounds(),span=scoreTime(end)-scoreTime(start),loop=get('loop')&&span>0
 if(span<=0){play();return}
 const timeline=scoreTime(pos)+(elapsed-lead)*tempo
 pos=scorePosition(timeline)
 if(pos>=end){
  if(!loop){pos=END;play();return}
  const wraps=Math.floor((timeline-scoreTime(start))/span)
  pos=scorePosition(timeline-wraps*span);takes?.cue();cycleOffset-=wraps*span;wipe()
  if(cycleOffset<0){cycleOffset=0;queueFrom(pos)}
 }
 const horizon=document.hidden?4:.24
 for(;;){
  const base=now+pre/1000+(cycleOffset-scoreTime(pos))/tempo
  const cut=base+scoreTime(end)/tempo
  if(held.length){
   for(const e of held)tone(e,scoreTime(e[0])/tempo,base,cut)
   held=[]
  }
  while(idx<playNotes.length){
   const e=playNotes[idx],at=base+scoreTime(e[0])/tempo
   if(e[0]>=end||at>=now+horizon)break
   idx++
   if(at>=now-.12)tone(e,scoreTime(e[0])/tempo,base,cut)
  }
  if(!loop||cut>=now+horizon)break
  cycleOffset+=span;queueFrom(start)
 }
}
setInterval(pumpAudio,50)
document.addEventListener('visibilitychange',()=>{
 frameAnchor=null
 if(playing&&!document.hidden&&ac.state!=='running')ac.resume()
 pumpAudio()
})
for(const id of ['expr','pedal'])$(id).addEventListener('change',()=>{reset()})
function draw(t){
pumpAudio()
if(song.scoreExpression?.length)setText("rate",$("speed").value+"% · "+Math.round(tempo*5*(activeClock?.factor(pos)??1))+" BPM")
syncScore();showHarmony();let w=c.clientWidth,h=c.clientHeight,d=devicePixelRatio;if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}ctx.setTransform(d,0,0,d,0,0);
render(w,h,t);studio?.drawRange(w,h);
$('seek').value=pos;setText('barCount','/ '+BARS+' 小節');setText('time',fmt(pos)+' / '+fmt(END));requestAnimationFrame(draw)}
requestAnimationFrame(draw)
