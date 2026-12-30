  var nsID = "flow-" + seed.id + "-" + location.pathname.split("/").pop();
  function idNew() {
    return Date.now().toString(36) + Math.random().toString(36).slice(2);
  }
  function persist() {
    dirty = true;
    if (!db) {
      ui("State").textContent = "一時保存のみ。書き出してください";
      return;
    }
    try {
      const tx = db.transaction("state", "readwrite");
      saving++;
      ui("State").textContent = "保存中…";
      tx.objectStore("state").put({ library, draft }, nsID);
      tx.oncomplete = () => {
        if (!--saving) {
          dirty = false;
          ui("State").textContent = "このブラウザに保存済み";
        }
      };
      tx.onabort = () => {
        saving--;
        dirty = true;
        ui("State").textContent = "保存不可。書き出してください";
      };
    } catch {
      ui("State").textContent = "保存不可。書き出してください";
    }
  }
  window.addEventListener("beforeunload", (ev) => {
    if (dirty || saving) {
      ev.preventDefault();
      ev.returnValue = "";
    }
  });
  function download(name, content, type) {
    const a = mk("a", "");
    a.href = URL.createObjectURL(new Blob([content], { type }));
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 15e3);
  }
  function exportApp() {
    let tag2 = '<script type="application/json" id="mxData">', start = mxTemplate.indexOf(tag2);
    if (start < 0) {
      $("msg").textContent = "書き出せません。楽曲 JSON を保存してください。";
      return;
    }
    start += tag2.length;
    const data = JSON.stringify({ id: idNew(), songs: library }).replaceAll("<", "\\u003c");
    const html = mxTemplate.slice(0, start) + data + mxTemplate.slice(mxTemplate.indexOf("<\/script>", start));
    download("MX61_Studio_Flow_" + (/* @__PURE__ */ new Date()).toISOString().slice(0, 10) + ".html", html, "text/html;charset=utf-8");
    $("msg").textContent = "内蔵 5 曲（照合反映済み）・登録曲 " + library.length + " 件を書き出しました。" + (draft ? "未登録の下書きは含みません。" : "");
  }
