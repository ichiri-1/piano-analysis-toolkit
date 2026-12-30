;(()=>{
 const d=document.createElement('div');d.id='direct'
 const z=$('zoom').closest('label')
 z.firstChild.textContent='縦ズーム '
 $('threeBars').textContent='↺ 3小節';$('threeBars').title='縦ズームを3小節に戻す'
 $('spanMenu').title='横ズーム（鍵盤の表示範囲）'
 $('spanMenu').setAttribute('aria-label','横ズーム')
 d.append($('key').closest('label'),$('spanMenu'),z,$('threeBars'))
 function place(){
 if(innerWidth>=1480&&!$('studyBar').closest('header').hidden)$('studyBar').before(d);else $('pedals').before(d)
 }
 place();window.addEventListener('resize',place);$('foldTop').addEventListener('click',place)
 $('quick').querySelector('header b').textContent='度数表示・音域・移調の目安'
 $('keyboardInfo').title='移調の目安を見る'
 $('toggleZoom').textContent='度数・詳細'
 $('spanMenu').addEventListener('change',()=>{if($('spanMenu').selectedIndex===3)$('quick').showModal()})
 $('section').title='セクションの開始小節・冒頭のコード'
 $('key').setAttribute('aria-label','MX61本体の移調値と現在の区間の運指キー')
 const c=$('cv');$('rangeOpen').title=c.title;c.setAttribute('aria-description',c.title);c.removeAttribute('title')
 for(const ids of [['hands','tempoBar'],['loopTools','volumeBar']]){
 const box=document.createElement('div');box.className='wing';box.append(...ids.map(id=>$(id)))
 if(ids[0]==='hands')$('player').before(box);else $('player').after(box)
 }
 showHarmony()
})()

