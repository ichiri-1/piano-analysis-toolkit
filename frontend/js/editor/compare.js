  function matched(o2) {
    const title = o2.review?.reference;
    if (!title) return null;
    return versionData.find((item) => item.song.title === title)?.song || baseList.find((d) => d.title === title) || (title === defaultSong.title ? defaultSong : null);
  }
  var takeBar = (d, a) => d.notes.filter((n) => n[0] >= a && n[0] < a + 48);
  function referenceBar() {
    const ref = matched(o), t = currentTick(), m = bar(t), a = (m - 1) * 48;
    const box = ui("Compare"), items = o.review.unplaced?.filter((z) => z[0] === m) || [];
    box.replaceChildren();
    box.hidden = !ref && !items.length;
    if (box.hidden) return;
    if (items.length) {
      const missing = mk("details", ""), summary2 = mk("summary", "", "小節外などの未配置音 " + items.length + " 件");
      missing.append(summary2, mk("small", "", "原データの位置・長さは四分音符 = 12 枠。自動再生から除外しています。"));
      for (const [num, start, len, p, h] of items) {
        let row = mk("div", "", (h ? "左 " : "右 ") + pitchName(p) + "　位置 " + start + "　長さ " + len + "　");
        const add = btn("", "位置を指定して追加", () => {
          const s = prompt("小節内の開始位置を入力（1拍目 = 0、2拍目 = 12）", "0");
          if (s === null) return;
          change(() => {
            const k = +s, limit = measureTicks(o, m);
            check(Number.isInteger(k) && k >= 0 && k < limit, "小節内の位置を指定してください。");
            o.notes.push([a + k, Math.max(1, Math.min(len, limit - k)), p, h, 72, false]);
            o.notes.sort(byNote);
            const i = o.review.unplaced.findIndex((z) => z[0] === num && z[1] === start && z[2] === len && z[3] === p && z[4] === h);
            if (i >= 0) o.review.unplaced.splice(i, 1);
            invalidate();
          });
        });
        if (p >= 21 && p <= 108) row.append(add);
        missing.append(row);
      }
      box.append(missing);
    }
    if (!ref || m > ref.bars) return;
    const c = ref.chords.findLast((x) => x[0] <= t)[1], refRows = takeBar(ref, a), nowRows = takeBar(o, a);
    const refLabel = versionData.find((item) => item.song === ref)?.label || ref.title;
    const byPitch = (r) => r.slice(0, 4).join(":");
    let hashes = new Set(refRows.map(byPitch)), current = new Set(nowRows.map(byPitch));
    const unique = nowRows.filter((x) => !hashes.has(byPitch(x))), other = refRows.filter((x) => !current.has(byPitch(x)));
    const line = mk("div", "");
    line.className = "mxLine";
    line.append(mk("small", "", "参照　" + refLabel + "　·　第 " + m + " 小節　" + keyAt(ref, t) + " 調"), btn("", "コード " + c + " を採用", () => editChord(c)));
    const diff = mk("details", "");
    const desc = (rows) => rows.map(([start, len, p, h]) => (h ? "左" : "右") + pitchName(p) + "@" + start % 48 + "+" + len).join("　") || "なし";
    diff.append(mk("summary", "", "小節の音符を比較　取込のみ " + unique.length + " ／ 参照のみ " + other.length), mk("small", "", "音高・開始位置・長さ・左右で比較。音名 @ 位置 + 長さ（四分音符 = 12 枠）"), mk("p", "", "取込　" + desc(unique)), mk("p", "", "参照　" + desc(other)));
    const take = btn("", "この小節の打鍵を参照版に置換", () => change(() => {
      check(!o.white, "白鍵版を含む曲は一括置換できません。");
      check(measureTicks(o, m) === measureTicks(ref, m) && (m > 1 || (o.pickup || 0) === (ref.pickup || 0)), "小節の長さが異なるため一括置換できません。");
      const copy = structuredClone(refRows);
      check(copy.every((x) => x[0] + x[1] <= o.bars * 48), "曲末を越える音があります。");
      o.notes = o.notes.filter((x) => x[0] < a || x[0] >= a + 48).concat(copy).sort(byNote);
      for (let [s] of o.chords) if (s >= a && s < a + 48) invalidate(s);
      warn(o, a, "参照版の打鍵に置換。前後の保持音を確認");
    }));
    diff.append(take);
    box.append(line, diff);
  }
  var ui = (id) => document.getElementById("mx" + id);
  var click = (id, fn) => {
    ui(id).onclick = () => safe(fn);
  };
  var safe = (fn) => {
    try {
      return fn();
    } catch (e) {
      ui("Error").textContent = e.message || String(e);
    }
  };
