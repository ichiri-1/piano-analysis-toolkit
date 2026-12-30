;(()=>{
const shelf=mk('div','songShelf');$('io').before(shelf)
const extra=JSON.parse($('scoreCollection').textContent)
for(const [n,o] of [defaultSong,...extra].entries()){
 let b=btn('piece'+n,'',()=>install(n?o:null))
 b.append(mk('b','',o.title),mk('small','',o.bars+' 小節　♩ '+o.bpm))
 b.append(mk('span','',['既存曲　／　3D','3D　／　B → F♯ → B → F♯　·　原曲100の倍取り','3D　／　D　·　弱起を含み、印刷小節番号＋1','White Notes　／　F♯　·　末尾の参考譜は除外','3D　／　F（平行短調 Dm）'][n]))
 if(o.evidence)b.querySelector("small").append("　· "+o.evidence.edition)
 shelf.append(b)
}
$('restore').hidden=true
$('songs').addEventListener('toggle',()=>{for(let el of shelf.children)el.classList.toggle('here',el.firstChild.textContent===song.title)})
})()

