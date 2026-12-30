;(()=>{
 const group=(name,...nodes)=>{
  const el=mk('div',name);el.className='pack'
  el.append(...nodes.map(n=>typeof n==='string'?$(n):n));return el
 }
 const icon=(id,title,path)=>{
  const b=$(id);b.title=title;b.setAttribute('aria-label',title)
  b.innerHTML='<svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none" aria-hidden="true"><path d="'+path+'"/></svg>'
 }
 icon('home','先頭に戻る','M4 5v14M20 6l-8 6 8 6zM12 6l-8 6 8 6z')
 icon('previous','前の音','M5 5v14M18 5L7 12l11 7z')
 icon('next','次の音','M19 5v14M6 5l11 7-11 7z')
 icon('full','全画面の切り替え','M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5')
 icon('songOpen','曲を開く・保存・点検','M2 19V5h7l2 3h10v3M2 19l3-8h17l-3 8z')
 $('songOpen').append('曲')
 const wait=$('waitMode').closest('label');wait.title='MIDI接続後、指定の音を弾いて進む'
 head.append(group('libraryBtn','songOpen',topTitle),group('locationBar','section','prevBar','where',mk('span','barCount'),'nextBar'),group('studyBar','stageButton',wait,'connectMidi'),group('displayBar','preset','preferences','full'))
 $('preferences').textContent='設定'
 $('preset').title='表示プリセット'
 $('where').setAttribute('aria-label','小節に移動')
 $('info').prepend($('now'));$('members').after(mk('span','upcoming'))
 $('info').append(foldTop);foldTop.textContent='⌃';foldTop.setAttribute('aria-label',foldTop.title)
 $('stageButton').title='段階別練習を選択'
 foldTop.addEventListener('click',()=>{if(head.hidden)$('info').prepend(stageButton);else $('studyBar').prepend(stageButton)})
 const hands=group('hands',$('left').closest('label'),$('right').closest('label'))
 const timeline=group('timeline','seek','time');$('transport').before(timeline)
 $('seek').setAttribute('aria-label','再生位置')
 $('transport').append(group('player','home','previous','start','next'),hands,group('tempoBar',$('speed').closest('label'),'rate'),group('loopTools','repeat','rangeOpen','selectRange'),group('volumeBar',$('vol').closest('label'),'level'))
 $('rangeOpen').textContent='反復設定';$('selectRange').title='MIDI画面は直接ドラッグ。上部はこのボタンを押してコードを2つ選択'
 $('repeat').title='現在の小節を反復 ／ 反復解除'
 $('prevBar').title='前の小節';$('nextBar').title='次の小節'
 showHarmony()

 $('upcoming').remove()
 const settingsRow=group('settingsRow',mk('span','','表示プリセット'),'preset','legendMini')
 $('prefs').querySelector('header').after(settingsRow)
 const panel=mk('dialog','quick')
 main.append(panel)
 const header=mk('header','')
 header.append(mk('b','','移調・ズーム'),btn('closeQuick','完了',()=>panel.close()))
 $('nav').append($('threeBars'));panel.append(header,aux,$('customRange'));aux.hidden=false
 panel.addEventListener('click',e=>{if(e.target===panel){const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)panel.close()}})
 toggleZoom.onclick=()=>panel.showModal()
 toggleZoom.textContent='移調・ズーム'
 toggleZoom.removeAttribute('aria-expanded')
 const zoomHint=mk('p','zoomHint');panel.append(zoomHint)
 const keyDisplay=$('keyboardInfo')
 keyDisplay.title='クリックして移調設定を開く';keyDisplay.onclick=toggleZoom.onclick
 const light=()=>{$('connectMidi').classList.toggle('linked',!$('waitMode').disabled)}
 new MutationObserver(light).observe($('waitMode'),{attributes:true,attributeFilter:['disabled']});light()
 $('legendMini').lastChild.textContent='＊ コード外音'
 $('legendMini').querySelector('i:last-of-type').textContent='自分の入力'
 $('full').title='全画面'
 showHarmony()
})()
