  var panel = mk("dialog", "mxPanel");
  var importer = mk("dialog", "mxImport");
  var actions = mk("div", "mxActions");
  var extras = mk("div", "mxExtras");
  document.body.append(panel, importer);
  panel.innerHTML = '<div class="mxHead"><div><b>楽曲エディター</b><small id="mxState"></small></div><div><button id="mxFinalCheck" hidden>最終検証</button><button id="mxUndo">↶ 元に戻す</button><button id="mxClose">閉じる</button></div></div>\n<div class="mxMeta"><label>曲名<input id="mxTitle" maxlength="80"></label><label>BPM<input id="mxBPM" type="number" min="20" max="400"></label><label>主旋律の一括指定<select id="mxVoices"></select></label><button id="mxVoiceGo">再判定</button></div>\n<div id="mxInfo"></div>\n<div class="mxBody">\n<aside><div class="mxFilters"><button id="mxAll"></button><button id="mxUrgent" title="音価・調号・タイなどを先に確認"></button><button id="mxFlag"></button></div>\n<div class="mxJump"><label>小節へ <input id="mxBar" type="number" min="1"></label><button id="mxGo">移動</button></div>\n<div id="mxList"></div></aside>\n<div id="mxDetail">\n<div class="mxLine"><div><strong id="mxPosition"></strong> <span id="mxCount"></span></div><div><button id="mxPrev">‹ 前</button> <button id="mxNext">次 ›</button></div></div>\n<div class="mxLine" id="mxStatus"></div>\n<div class="mxLine mxForm"><label>コード（実音）<input id="mxChord" maxlength="32" spellcheck="false"></label><label>この小節からの調<select id="mxKey"></select></label><label>分割位置<select id="mxBeat"></select></label><button id="mxSplit">分割</button><button id="mxJoin">前と結合</button></div>\n<div id="mxPicks"></div><div id="mxAIResult" hidden></div>\n<div class="mxLine mxAudio"><div><button id="mxPlay">▶ 区間を試聴</button> <button id="mxLead">▶ 主旋律</button> <button id="mxListen">▶ コード</button> <button id="mxStop" title="試聴を停止">■</button></div><small>原調・速度 75%</small></div>\n<div class="mxGraph"><svg id="mxRoll" viewBox="0 0 640 148" role="img" aria-label="区間内の音符"></svg></div>\n<div class="mxLegend"><span>● 主旋律</span><span>● 右手</span><span>● 左手</span>　音符を選んで修正</div>\n<div id="mxCompare" hidden></div><details id="mxNotes"><summary>音符・タイを編集</summary><div id="mxTable"></div></details>\n<details id="mxPhrase"><summary id="mxPattern">進行のまとまり</summary>\n<div class="mxLine"><label>進行名<input id="mxGroup" placeholder="4561" maxlength="18"></label><label>選択区間から<select id="mxEnd"></select></label>\n<button id="mxMake">設定</button><button id="mxUngroup">解除</button></div><small>重なるグループを置き換えます。転調位置をまたぐ設定はできません。</small></details>\n<details id="mxAI"><summary>コード候補を外部で確認</summary>\n<small>確認待ちの区間と前後のコードを JSON で保存します。必要なときだけ、別のチャットに添付して候補の提案を依頼できます。提案の読み込み後、各区間で採用するか選べます。</small>\n<div style="margin-top:9px"><button id="mxAsk">確認用 JSON を保存</button> <button id="mxReturn">提案 JSON を読込</button><input id="mxPatch" type="file" accept=".json" hidden></div></details>\n<details id="mxSheet"><summary>元の譜面を見る</summary><img id="mxImg" alt="該当小節の原譜"></details>\n</div></div>\n<div id="mxError" role="alert"></div>\n<div class="mxFoot"><span id="mxFootnote"></span><div><button id="mxDone">確認して次へ</button><button id="mxApply" class="mxPrimary">曲に追加して練習 →</button></div></div>\n';
  importer.innerHTML = `<div class="mxHead"><b>曲を追加</b><button id="mxBack">戻る</button></div>
<button id="mxDrop">＋　楽譜ファイルを選択<br><small>または、ここに 1 曲をドロップ</small></button>
<input type="file" hidden id="mxFile" accept=".mxl,.musicxml,.xml,.mid,.midi,.json,.omr,.pdf">
<b style="font-size:14px">対応ファイル</b>
<p>MusicXML（MXL・XML）、MIDI、MX61 の楽曲 JSON。Check v2 は「下書き JSON」を使用します。</p>
<p>スキャン画像のPDF・OMR は Windows 版 Audiveris で開き、認識を確認してから MusicXML にエクスポートしてください。分冊の .mvt ファイルは別々に扱います。</p>
<small>4/4 を基本に、弱起と 2拍または3拍の短縮小節 1 回に対応。反復は譜面順、テンポは固定です。処理はこの端末内で完結します。</small><p id="mxNotice" role="status"></p>`;
  $("songShelf").before(actions, extras);
  $("songs").querySelector("header b").textContent = "楽曲ライブラリ";
  $("songs").querySelector("p").textContent = "曲を選んで練習。編集は内蔵曲を残して別版に保存します。持ち出すときは「全曲入り HTML」を保存してください。";
  var versionData = JSON.parse(ui("Versions").textContent);
  var baseList = JSON.parse($("scoreCollection").textContent);
  var seed = JSON.parse(ui("Data").textContent);
  var library = seed.songs;
  var draft = null;
  var db = null;
  var activeId = null;
  var draftId = null;
  var o = null;
  var idxEdit = 0;
  var filter = false;
  var undo = [];
  var flags = [];
  var preview = [];
  var dirty = false;
  var saving = 0;
  var ready = false;
