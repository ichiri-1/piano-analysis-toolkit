// Run with node tests/frontend/expressions.js from fix_app.
const assert=require("node:assert/strict")
const fs=require("node:fs")
const src=name=>fs.readFileSync("frontend/js/"+name+".js","utf8")
const run=src("render/keyboard").split("function fmt(")[0]+src("audio/expression")
const {clock,perform,check}=new Function(run+";return {clock:expressionClock,perform:expressNotes,check:checkExpression}")()
const song={bars:4,bpm:120,shortBar:2,shortBarTicks:36,pickup:12,scoreExpression:[
  {tick:12,end:24,kind:"tempo",value:160},{tick:24,end:48,kind:"rit"},
  {tick:48,end:60,kind:"accel"},{tick:60,end:72,kind:"reset"},
  {tick:72,end:84,kind:"fermata"},{tick:96,end:108,kind:"pedal"}
]}
check(song)
const map=clock(song)
assert.equal(map.at(24),9)
assert.equal(map.at(84),map.at(96))
assert.equal(map.changes.find(([t])=>t===60)[1],160)
assert.equal(map.changes.find(([t])=>t===96)[1],160)
for(let t=12;t<=192;t+=.25){
  if(t>=84&&t<96)continue
  assert(Math.abs(map.grid(map.at(t))-t)<1e-7)
}
assert.equal(clock(song,false).at(192),168)
const source=[[12,23,60,0,70,60],[12,23,64,0,70,64],[24,35,55,1,70,55]]
const copy=JSON.stringify(source)
function notes(...marks){
  const test={...song,scoreExpression:marks.map(m=>({tick:12,end:24,...m}))}
  check(test)
  return perform(source,test)
}
const played=notes({kind:"arp"},{kind:"accent"},{kind:"staccato"})
assert(played[1][0]>12&&played[0][4]>70&&played[0][1]<23)
assert.equal(notes({kind:"slur"})[0][1],23.45)
assert.equal(notes({kind:"tenuto"})[0][1],23.45)
assert.equal(notes({kind:"dynamic",value:"p"})[2][4],56)
assert.equal(notes({kind:"crescendo"})[2][4],84)
assert.deepEqual(notes({kind:"tremolo",pitch:60,value:67}).filter(n=>![64,55].includes(n[2])).map(n=>n[2]),[60,67,60,67])
assert.equal(notes({kind:"trill",pitch:64,value:1}).filter(n=>n[2]===65).length,3)
assert.throws(()=>notes({kind:"tempo",value:0}))
assert.equal(JSON.stringify(source),copy)
for(const dir of process.argv.slice(2)){
 const load=name=>JSON.parse(fs.readFileSync(dir+"/"+name+".json","utf8"))
 const track={...load("draft"),scoreExpression:load("expression").events,bpm:120}
 check(track)
 const events=track.notes.map(([a,d,n,h,v])=>[a,a+d-1,n,h,v,n])
 const time=clock(track)
 const output=perform(events,track)
 assert(output.every(([a,b,p,h,v],i)=>Number.isFinite(v)&&v>0&&v<=127&&p>=21&&p<=108&&time.at(b+1)>time.at(a)&&(!i||a>=output[i-1][0])))
 console.log(dir,events.length,output.length)
}
console.log("expression clock, articulation and ornaments OK")
