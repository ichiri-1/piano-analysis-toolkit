  function initDB() {
    function finish() {
      ready = true;
      refresh();
    }
    try {
      const req = indexedDB.open("mx61.flow.editor", 1);
      req.onupgradeneeded = () => req.result.createObjectStore("state");
      req.onerror = req.onblocked = finish;
      req.onsuccess = () => {
        db = req.result;
        const read = db.transaction("state").objectStore("state").get(nsID);
        read.onsuccess = () => {
          if (read.result) {
            library = read.result.library;
            draft = read.result.draft;
          }
          finish();
        };
        read.onerror = finish;
      };
    } catch {
      finish();
    }
  }
  initDB();
  click("Back", () => {
    importer.close();
    dlg.showModal();
  });
  importer.oncancel = (ev) => {
    ev.preventDefault();
    ui("Back").click();
  };
  click("Drop", () => ui("File").click());
  ui("Drop").ondragover = (ev) => {
    ev.preventDefault();
    ui("Drop").classList.add("hover");
  };
  ui("Drop").ondragleave = () => ui("Drop").classList.remove("hover");
  ui("Drop").ondrop = (ev) => {
    ev.preventDefault();
    ui("Drop").classList.remove("hover");
    loadFile(ev.dataTransfer.files[0]);
  };
  ui("File").onchange = (e) => {
    loadFile(e.target.files[0]);
    e.target.value = "";
  };
