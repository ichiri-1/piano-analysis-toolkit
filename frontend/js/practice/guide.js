function melodyGuideStage(){return stage===1||stage===6}
const sounding=[];function transpose(){
 data=completeNotes
 const white=$('key').value==='w'
 for(let i=0;i<original.length;i++){
 const n=original[i][2];sounding[i]=n;data[i][2]=white?song.white.pitches[i]:n+Number($('key').value);data[i][5]=n
 }
 chords.length=0
 for(const [a,z] of white?song.white.chords:song.chords)chords.push([a,white?norm(z):absoluteChord(norm(z),-local(a))])
 keys.length=0;for(let n=12;n<=108;n++)if(scale.includes(mod(n)))keys.push(n)
 $('path').textContent=white?'全区間 C（臨時記号を簡略化）':keyBars.map(m=>note(shift(48*m),48*m)).join(' → ')
 assignRoles();buildFlow();analyze();buildStage();reset();showHarmony()
}
$('key').onchange=transpose;
