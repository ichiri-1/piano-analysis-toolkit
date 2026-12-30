function encodePerformance(song,data,signatures,expression,pedal){
 const END=song.bars*48,BPM=song.bpm
 const raw=s=>Array.from(s,c=>c.charCodeAt(0)),be=n=>[n>>>24,(n>>>16)&255,(n>>>8)&255,n&255],vl=n=>{let b=[n&127];while(n>>=7)b.unshift(128+(n&127));return b};
 const bytes=[...raw('MThd'),0,0,0,6,0,1,0,3,1,224];
 const units=t=>Math.round(realTick(Math.min(END,t),song)*40)
 function track(events){
   let a=[],last=0
   for(const [t,...v] of events.sort((a,b)=>a[0]-b[0]||a[1]-b[1])){
     a.push(...vl(units(t)-units(last)),...v)
     last=t
   }
   a.push(...vl(units(END)-units(last)),255,47,0)
   bytes.push(...raw('MTrk'),...be(a.length))
   for(const byte of a)bytes.push(byte)
 }
 const enabled=song.scoreExpression?.length&&expression
 const notes=enabled?expressNotes(data,song):data
 const changes=enabled?expressionClock(song).changes:[]
 const meta=[[0,255,88,4,4,2,24,8]]
 for(const [t,bpm] of changes.length?changes:[[0,BPM]])meta.push([t,255,81,3,...be(Math.round(60000000/bpm)).slice(1)])
 for(const [t,key] of signatures)meta.push([t,255,89,2,key,0])
 if(song.shortBar)meta.push([(song.shortBar-1)*48,255,88,4,measureTicks(song,song.shortBar)/12,2,24,8],[song.shortBar*48,255,88,4,4,2,24,8])
 track(meta)
 for(let h of [0,1]){
   const ev=[],prev={}
   // Keep each PDF attack, including two voices releasing the same key together.
   // Track 1/2 retains the hand. Allocate auxiliary channels only during overlap.
   const lanes=h?[1,3,5,7,11,13,15]:[0,2,4,6,8,10,12,14]
   const used=new Set([h]),until=new Map()
   for(let [a,b,n,l,v] of notes){
     if(l!==h)continue
     if(song.review?.pdfAnalysisId){
       const channel=lanes.find(ch=>(until.get(ch*128+n)??0)<=units(a))??h
       used.add(channel)
       until.set(channel*128+n,units(b+1))
       ev.push([a,144+channel,n,v],[b+1,128+channel,n,0])
       continue
     }
     if(enabled)b+=1
     if(prev[n]&&prev[n][0]>=a){
       if(prev[n][0]===b)continue
       prev[n][0]=a
     }
     prev[n]=[b,128+h,n,0]
     ev.push([a,144+h,n,v],prev[n])
   }
   if(song.scoreExpression?.length&&pedal){
     for(const ch of used)for(const [t,down] of song.pedal||[])ev.push([t,176+ch,64,down?127:0])
   }
   track(ev)
 }
 return {bytes:new Uint8Array(bytes),notes,changes}
}
function exportMidi(){
 const signatures=keyBars.map(m=>[48*m,[0,-5,2,-3,4,-1,-6,1,-4,3,-2,5][mod(shift(48*m))]&255])
 const {bytes}=encodePerformance(song,data,signatures,$('expr').checked,$('pedal').checked)
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([bytes],{type:'audio/midi'}));a.download=(song?.title||'MX61 Piano Studio')+'_'+($('key').value==='w'?'白鍵':note(shift(0),0)) +(stage===5?'':'_'+stageTitles[stage])+'.mid';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
$('export').onclick=exportMidi
