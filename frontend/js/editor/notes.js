  function drawNotes(t, end) {
    const ns = o.notes.map((r, i) => [r, i]).filter(([[a, d]]) => a < end && a + d > t);
    const pitches = ns.map((x2) => x2[0][2]), lo = Math.min(...pitches, 54) - 1, hi = Math.max(...pitches, 67) + 1;
    const x = (a) => 46 + 590 * (a - t) / (end - t), y = (p) => 9 + 129 * (hi - p) / (hi - lo), height = clamp(118 / (hi - lo), 3, 12);
    let svg = ui("Roll");
    svg.replaceChildren();
    function shape(tag2, attrs, txt) {
      const el = document.createElementNS("http://www.w3.org/2000/svg", tag2);
      for (let k in attrs) el.setAttribute(k, attrs[k]);
      if (txt) el.textContent = txt;
      svg.append(el);
      return el;
    }
    for (let p = lo; p <= hi; p++) if (p % 12 === 0) {
      shape("line", { x1: 40, x2: 640, y1: y(p), y2: y(p), stroke: "#283b54" });
      shape("text", { x: 9, y: y(p) + 4, fill: "#8ea9bf", "font-size": 11 }, pitchName(p));
    }
    for (let a = t; a < end; a++) if (a % 12 === 0) shape("line", { x1: x(a), x2: x(a), y1: 0, y2: 148, stroke: a % 48 ? "#20314a" : "#46617d" });
    const table = mk("table", ""), header = table.insertRow();
    for (let z of ["開始", "位置", "長さ", "MIDI", "手", "主旋律", "タイ・打鍵", ""]) header.append(mk("th", "", z));
    for (let [r, i] of ns) {
      let edit2 = function(field, value) {
        change(() => {
          r[field] = value;
          check(Number.isInteger(r[0]) && r[0] >= 0, "位置を確認してください。");
          if (field === 2 && r[6]) delete r[6].spelling;
          if (field === 5) {
            if (value) {
              for (const row of o.notes) if (row !== r && row[0] === a) {
                row[5] = false;
                if (row[6]?.role === "lead") delete row[6].role;
              }
            }
            if (r[6]) delete r[6].role;
          }
          if (field === 3 && r[6]?.role !== "lead" && r[6]) delete r[6].role;
          o.notes.sort(byNote);
          invalidate();
        });
      };
      var edit = edit2;
      const [a, d, p, h, v, lead] = r, tr = table.insertRow();
      const rect = shape("rect", { x: x(Math.max(t, a)), y: y(p) - height / 2, width: Math.max(2, x(Math.min(end, a + d)) - x(Math.max(t, a)) - 1.5), height, rx: 2, fill: lead ? "#f3cb68" : h ? "#78aff4" : "#b39aed", "data-idx": i });
      rect.onclick = () => {
        ui("Notes").open = true;
        for (let z of table.rows) z.classList.toggle("active", z === tr);
        tr.scrollIntoView({ block: "nearest" });
      };
      tr.insertCell().textContent = where(a) + " " + pitchName(p);
      for (const [field, value] of [[0, a % 48], [1, d], [2, p]]) {
        let z = mk("input", "");
        z.type = "number";
        z.value = value;
        z.min = field === 0 ? 0 : field === 2 ? 21 : 1;
        z.max = field === 0 ? measureTicks(o, bar(a)) - 1 : field === 2 ? 108 : o.bars * 48 - a;
        z.onchange = () => {
          if (!z.value || !z.checkValidity()) {
            z.value = value;
            ui("Error").textContent = "音符の入力範囲を確認してください。";
            return;
          }
          edit2(field, Number(z.value) + (field === 0 ? a - a % 48 : 0));
        };
        tr.insertCell().append(z);
      }
      const hand = mk("select", "");
      hand.append(new Option("右", "0"), new Option("左", "1"));
      hand.value = h;
      hand.onchange = () => edit2(3, +hand.value);
      tr.insertCell().append(hand);
      const checkLead = mk("input", "");
      checkLead.type = "checkbox";
      checkLead.checked = !!lead;
      checkLead.onchange = () => edit2(5, checkLead.checked);
      tr.insertCell().append(checkLead);
      let prev = o.notes.find((z) => z[0] + z[1] === a && z[2] === p && z[3] === h);
      const cell = tr.insertCell();
      if (prev) cell.append(btn("", "タイ", () => change(() => {
        prev[1] += d;
        o.notes.splice(i, 1);
        invalidate();
      })));
      if (d > 1) cell.append(btn("", "再打鍵", () => change(() => {
        const at = a < t ? t : a + Math.floor(d / 2), val = prompt("開始から何枠後に再打鍵しますか？（四分音符 = 12）", String(at - a));
        if (val === null) return;
        const len = +val;
        check(Number.isInteger(len) && len > 0 && len < d, "音の途中を指定してください。");
        const newRow = structuredClone(r);
        newRow[0] += len;
        newRow[1] -= len;
        newRow[6] = { ...r[6], attack: "hit" };
        r[1] = len;
        o.notes.push(newRow);
        o.notes.sort(byNote);
        invalidate();
      })));
      tr.insertCell().append(btn("", "削除", () => change(() => {
        o.notes.splice(i, 1);
        invalidate();
      })));
    }
    ui("Table").replaceChildren(mk("small", "", "位置は小節内の 0〜47、長さは四分音符 = 12。音高は C4 = 60。タイは直前の同じ手・同音と連結。"), table, btn("", "＋ 音符", () => change(() => {
      o.notes.push([t, Math.min(end - t, 12), 60, 0, 76, false]);
      o.notes.sort(byNote);
      invalidate();
    })));
  }
