// Verify full part note events using the MIDI parser bundled with the editor.
const fs=require("node:fs"),assert=require("node:assert/strict")
const src=name=>fs.readFileSync("frontend/js/"+name+".js","utf8")
const test=new Function([
  src("render/keyboard").split("function fmt(")[0],src("audio/expression"),
  src("midi/export").split("function exportMidi(")[0],src("vendor/midi-file"),
  "const {parseMidi}=require_midi_file()",
  src("editor/final-check").split("const finalDialog=")[0],"return finalPerformanceCheck"
].join("\n"))()
const song={bars:2,bpm:120,review:{pdfAnalysisId:"test",attackMap:[[0,1,62,0,0,[]]]},notes:[[0,1,62,0,71,false,{pdfRow:0}]]}
assert.equal(test(song).summary.midiDiff,0)
assert.equal(test(song).summary.warnings,0)
assert.equal(test({...song,notes:[]}).summary.warnings,1)
const duplicate=test({...song,notes:song.notes.concat(song.notes)})
assert(duplicate.summary.warnings>0&&duplicate.summary.on===2&&duplicate.summary.midiDiff===0)
assert(test({...song,scoreExpression:[{kind:"pedal",tick:0,end:6}],pedal:[]}).summary.midiDiff>0)
const paths=JSON.parse(fs.readFileSync("logs/stage4.json","utf8"))
const result=[]
for(const item of paths){
  const dir="data/analyses/"+item.id+"/"
  const read=f=>JSON.parse(fs.readFileSync(dir+f+".json","utf8"))
  const draft=read("draft")
  const runs=[]
  for(const enabled of [false,true]){
    const scoreExpression=enabled?read("expression").events:[]
    const pedal=scoreExpression.filter(e=>e.kind==="pedal").flatMap(e=>[[e.tick,1],[e.end,0]])
    const o={...draft,scoreExpression,pedal,bpm:120,review:{pdfAnalysisId:item.id}}
    const {summary,midi}=test(o)
    assert.equal(summary.on,summary.off)
    assert.equal(summary.attacks,draft.notes.length)
    assert.equal(summary.midiDiff,0)
    assert.equal(summary.on,summary.playback)
    runs.push({enabled,summary,midi})
    console.log(item.sha256.slice(0,6),enabled,summary.on,summary.off,summary.midiDiff)
  }
  result.push({id:item.id,runs})
}
fs.writeFileSync("logs/stage5-midi.json",JSON.stringify(result))
