  function infer(ns, a, b, key) {
    const w = Array(12).fill(0);
    let low = 999, first = Infinity;
    for (const [t, len, p, h, v, lead] of ns) {
      let l = Math.min(t + len, b) - Math.max(a, t);
      if (l <= 0) continue;
      w[p % 12] += l * (lead ? 0.56 : 1) * (h ? 1.22 : 1) * (t <= a ? 1.18 : 1);
      if (Math.max(a, t) < first) {
        first = Math.max(a, t);
        low = p;
      }
      if (Math.max(a, t) <= first + 2) low = Math.min(low, p);
    }
    const total = w.reduce((x, y) => x + y, 0) || 1, bass = low % 12;
    const rated = [];
    for (const item of templates) {
      const { r, tones } = item;
      let weight = 0, miss = 0, foreign = 0;
      for (let j = 0; j < tones.length; j++) {
        let k = tones[j];
        weight += w[k];
        if (!w[k]) miss += j === 2 ? 0.07 : 0.19;
        if (!natural.includes(mod(k - key))) foreign++;
      }
      let score = weight / total - miss - 0.083 * (tones.length - 3) + (bass === r ? 0.185 : tones.includes(bass) ? 0.02 : -0.06) - foreign * 0.05;
      rated.push({ score, item });
    }
    rated.sort((a2, b2) => b2.score - a2.score);
    const candidates = rated.slice(0, 3).map(({ item: x }) => x.ch + (low !== 999 && x.r !== bass && x.tones.includes(bass) ? "/" + pc[bass] : ""));
    return { candidates, uncertain: !natural.includes(mod(rated[0].item.r - key)) || w.filter(Boolean).length < 3 || rated[0].score - rated[1].score < 0.053 || rated[0].score < 0.83, low };
  }
  function relative(o2, t, ch) {
    return absoluteChord(norm(ch), -pitchOf(keyAt(o2, t)));
  }
  function autoGroups(o2) {
    let seq = [], groups = [], edges = new Set(o2.sections.concat(o2.keys).map(([m]) => (m - 1) * 48));
    for (const [a, ch] of o2.chords) {
      let rel = relative(o2, a, ch);
      if (seq.at(-1)?.rel === rel && !edges.has(a)) continue;
      seq.push({ a, rel, digit: natural.indexOf(mod(rootOf(rel))) + 1 });
    }
    for (let i = 0; i < seq.length; i++) for (const pattern of ["15634145", "15634125", "4736251", "4536", "4561", "4516", "1564", "6415", "4156", "5641", "6451", "1645", "1625", "6251", "4365", "4565", "251", "451", "456"]) {
      let range = seq.slice(i, i + pattern.length);
      if (range.map((x) => x.digit).join("") !== pattern || range.slice(1).some((x) => edges.has(x.a))) continue;
      if (range.some(({ rel, digit }) => {
        let q = rel.replace(/^[A-G][♭♯]?/, "").split("/")[0];
        return digit === 7 ? !/^(dim|ø|m7♭5)/.test(q) : [2, 3, 6].includes(digit) ? !/^m(?!aj)/.test(q) : /^(m(?!aj)|dim|aug)/.test(q);
      })) continue;
      groups.push([seq[i].a, seq[i + pattern.length]?.a ?? o2.bars * 48, pattern]);
      i += pattern.length - 1;
      break;
    }
    return groups;
  }
  function inferKey(notes) {
    const w = pc.map(() => 0);
    for (const [, len, p, h] of notes) w[p % 12] += len * (1 + h * 0.3);
    let scores = pc.map((_, k) => [k, w.reduce((s, x, i) => s + x * [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88][mod(i - k)], 0)]);
    return pc[scores.sort((x, y) => y[1] - x[1])[0][0]];
  }
  function melody(o2, voice) {
    let prev = -1;
    for (let j = 0; j < o2.notes.length; ) {
      let k = j;
      while (k < o2.notes.length && o2.notes[k][0] === o2.notes[j][0]) k++;
      let pick = null;
      for (const x of o2.notes.slice(j, k)) {
        x[5] = false;
        if (x[6]?.role === "lead") delete x[6].role;
        if (voice ? x[6]?.voice !== voice : x[3] === 1) continue;
        if (!pick || x[2] > pick[2]) pick = x;
      }
      if (pick && (voice || !prev || prev === -1 || prev[0] + prev[1] <= pick[0] || prev[2] <= pick[2])) {
        pick[5] = true;
        prev = pick;
        if (pick[6]?.role) pick[6].role = "lead";
      }
      j = k;
    }
  }
  function analyzeSong(o2, marked, preserveAttacks = false) {
    check(o2.notes.length, "演奏できる音符がありません。");
    o2.notes.sort(byNote);
    o2.pedal.sort(asc);
    const clean = [], last = /* @__PURE__ */ new Map();
    for (const r of o2.notes) {
      const k = r[2] + "/" + r[3], old = last.get(k);
      if (!preserveAttacks && old && old[0] + old[1] > r[0]) {
        if (old[0] === r[0]) {
          old[1] = Math.max(r[1], old[1]);
          continue;
        }
        old[1] = r[0] - old[0];
        warn(o2, r[0], "保持音と再打鍵が重複");
      }
      clean.push(r);
      last.set(k, r);
    }
    o2.notes = clean;
    if (o2.keys[0]?.[0] !== 1) {
      o2.keys.unshift([1, inferKey(clean)]);
      warn(o2, 0, "調号なし。推定の調を確認");
    }
    melody(o2);
    const symbols = Array.from(marked.keys()).sort((a, b) => a - b);
    let j = 0, ns = [];
    for (let a = 0; a < o2.bars * 48; a += 48) {
      let b = a + measureTicks(o2, bar(a)), key = pitchOf(keyAt(o2, a));
      ns = ns.filter((x) => x[0] + x[1] > a);
      while (j < clean.length && clean[j][0] < b) ns.push(clean[j++]);
      const marks = symbols.filter((x) => x >= a && x < b);
      if (marks.length) {
        if (marks[0] !== a) marks.unshift(a);
        for (const t of marks) o2.chords.push([t, marked.get(t) || o2.chords.at(-1)?.[1] || pc[key]]);
        continue;
      }
      let segs = [[a, infer(ns, a, b, key)]];
      if (b - a === 48 && ns.some((x) => x[0] >= a + 22 && x[0] <= a + 26)) {
        let left = infer(ns, a, a + 24, key), right = infer(ns, a + 24, b, key);
        if (left.candidates[0] !== right.candidates[0] && right.low < 999 && left.low < 999 && (left.low % 12 !== right.low % 12 || !left.uncertain && !right.uncertain)) segs = [[a, left], [a + 24, right]];
      }
      for (let [t, r] of segs) {
        const silent = r.low === 999, ch = silent ? o2.chords.at(-1)?.[1] || pc[key] : r.candidates[0];
        o2.chords.push([t, ch]);
        if (r.uncertain) warn(o2, t, silent ? "休符。仮コードを確認" : "コード候補を比較");
      }
    }
    o2.groups = autoGroups(o2);
    let shift2 = -pitchOf(o2.keys[0][1]);
    o2.defaultShift = shift2 < -5 ? shift2 + 12 : shift2;
    return o2;
  }
