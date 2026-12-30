// The practice grid stays fixed. Only the listening copy and the clock change.
const scoreKinds={
  accent:"アクセント",staccato:"スタッカート",tenuto:"テヌート",slur:"スラー",
  arp:"アルペジオ",trill:"トリル",repeat:"連打",tremolo:"トレモロ",
  dynamic:"強弱",crescendo:"クレッシェンド",diminuendo:"ディミヌエンド",
  tempo:"BPM変更",rit:"rit.",accel:"accel.",reset:"a tempo",fermata:"フェルマータ",pedal:"ペダル"
}
const scoreLevels={pp:-22,p:-14,mp:-7,mf:0,f:9,ff:17,fff:24,sf:15,sfz:19,sffz:23,fp:12}
function checkExpression(track){
  const list=track.scoreExpression
  if(list==null)return
  if(!Array.isArray(list)||list.length>60000)throw Error("演奏記号の件数を確認してください。")
  for(const e of list){
    if(!e||!Object.hasOwn(scoreKinds,e.kind)||![e.tick,e.end].every(Number.isInteger)||
        e.tick<0||e.end<=e.tick||e.end>track.bars*48||inBarGap(track,e.tick)||
        (e.hand!=null&&![0,1].includes(e.hand))||
        (e.kind==="tempo"&&!(Number.isInteger(e.value)&&e.value>=20&&e.value<=400))||
        (e.kind==="dynamic"&&(typeof e.value!=="string"||!Object.hasOwn(scoreLevels,e.value)))||
        (e.kind==="trill"&&![1,2].includes(e.value))||
        (e.kind==="tremolo"&&!(Number.isInteger(e.value)&&e.value>=21&&e.value<=108))||
        (["trill","tremolo","repeat"].includes(e.kind)&&!(Number.isInteger(e.pitch)&&e.pitch>=21&&e.pitch<=108)))
      throw Error("演奏記号の位置・値を確認してください。")
  }
}
function expressionClock(track,enabled=true){
  const marks=enabled?(track.scoreExpression||[]).filter(e=>["tempo","rit","accel","reset","fermata"].includes(e.kind)):[]
  const plain=t=>realTick(t,track),grid=t=>gridTick(t,track)
  if(!marks.length)return {at:plain,grid,changes:[],factor:()=>1}
  const points=new Map(),changes=[],base=track.bpm
  for(const e of marks){
    const k=plain(e.tick)
    if(!points.has(k))points.set(k,[])
    points.get(k).push(e)
  }
  let speed=base,lastTempo=base,until=-1,ramp=null
  const units=[0],length=plain(track.bars*48)
  for(let i=0;i<length;i++){
    if(ramp)speed=ramp.from+(ramp.to-ramp.from)*Math.min(1,(i-ramp.start)/ramp.span)
    for(const e of points.get(i)||[]){
      if(e.kind==="fermata")until=Math.max(until,plain(e.end))
      else if(e.kind==="tempo"||e.kind==="reset"){
        speed=e.kind==="reset"?lastTempo:(lastTempo=e.value)
        ramp=null
      }else{
        ramp={start:i,span:Math.max(1,plain(e.end)-i),from:speed,
              to:Math.min(400,Math.max(20,speed*(e.kind==="rit"?.78:1.18)))}
      }
    }
    const bpm=Math.max(20,Math.round(speed*(i<until?.65:1)))
    if(!i||bpm!==changes.at(-1)[1])changes.push([grid(i),bpm])
    units.push(units[i]+base/bpm)
  }
  function at(t){
    const x=plain(t),i=Math.floor(x)
    return i>=length?units[length]+x-length:units[i]+(x-i)*(units[i+1]-units[i])
  }
  function inverse(v){
    if(v>=units[length])return grid(length+v-units[length])
    let a=0,b=length
    while(b-a>1){const m=(a+b)>>1;if(units[m]<=v)a=m;else b=m}
    return grid(a+(v-units[a])/(units[a+1]-units[a]))
  }
  return {at,grid:inverse,changes,factor:t=>1/(at(t+1)-at(t)||1)}
}
let activeClock=null
function scoreTime(t){return activeClock?activeClock.at(t):realTick(t)}
function scorePosition(t){return activeClock?activeClock.grid(t):gridTick(t)}
function expressNotes(source,track){
  if(!track.scoreExpression?.length)return source
  const marks=track.scoreExpression.slice().sort((a,b)=>a.tick-b.tick)
  const out=[],chords=new Map()
  for(const [t,,p,h] of source){
    const key=t+"/"+h
    if(!chords.has(key))chords.set(key,[])
    chords.get(key).push(p)
  }
  let i=0,level=0,ramp=null,active=[]
  const gain=t=>ramp?ramp.from+ramp.delta*Math.min(1,(realTick(t,track)-realTick(ramp.tick,track))/ramp.span):level
  for(const n of source){
    const [t,b,p,h,v,real=p,guide]=n
    if(guide){out.push(n);continue}
    while(i<marks.length&&marks[i].tick<=t){
      const e=marks[i++]
      if(e.kind==="dynamic"&&!e.value.startsWith("s")){
        level=e.value==="fp"?scoreLevels.p:scoreLevels[e.value]
        ramp=null
      }
      if(["crescendo","diminuendo"].includes(e.kind)){
        ramp={from:gain(e.tick),tick:e.tick,delta:e.kind==="crescendo"?14:-14,
              span:Math.max(1,realTick(e.end,track)-realTick(e.tick,track))}
      }
      if(["dynamic","slur","accent","staccato","tenuto","arp","trill","repeat","tremolo"].includes(e.kind))active.push(e)
    }
    active=active.filter(e=>e.kind==="slur"?t<e.end:t===e.tick)
    let delta=gain(t),start=t,end=b+1,ornament,short=false,legato=false
    for(const e of active){
      if(e.hand!=null&&e.hand!==h)continue
      switch(e.kind){
        case "dynamic": if(e.value==="fp")delta=12;else if(e.value.startsWith("s"))delta+=scoreLevels[e.value];break
        case "accent":delta+=10;break
        case "staccato":short=true;break
        case "slur":case "tenuto":legato=true;break
        case "arp":{
          const keys=chords.get(t+"/"+h).slice().sort((a,b)=>a-b)
          start=t+keys.indexOf(p)*Math.min(.75,(end-t)*.6/keys.length)
          break
        }
        default:if(e.pitch===real)ornament=e
      }
    }
    const vel=Math.min(118,Math.max(25,Math.round(v+delta)))
    if(short)end=start+(end-start)*.46
    else if(legato)end=Math.min(end+.45,track.bars*48)
    const add=(a,z,offset)=>out.push([a,z-1,p+offset,h,vel,real+offset,...n.slice(6)])
    if(ornament){
      const step=ornament.kind==="trill"?2:12/2**Math.min(4,Math.max(1,Number(ornament.kind==="repeat"?ornament.value:ornament.strokes)||2))
      const diff=ornament.kind==="trill"?ornament.value:ornament.kind==="repeat"?0:ornament.value-real
      const stop=Math.min(end,ornament.end)
      for(let j=0;start+j*step<stop;j++){
        const a=start+j*step
        add(a,Math.min(stop,a+step),j%2&&p+diff>=12&&p+diff<=108?diff:0)
      }
      if(stop<end)add(stop,end,0)
    }else add(start,end,0)
  }
  return out.sort((a,b)=>a[0]-b[0])
}
