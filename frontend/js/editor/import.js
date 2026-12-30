  var { zipSync, unzipSync, strFromU8 } = require_browser();
  var pc = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"];
  var natural = [0, 2, 4, 5, 7, 9, 11];
  var error = (m) => {
    throw new Error(m);
  };
  var check = (ok, m) => ok || error(m);
  var pitchOf = (s) => mod(rootOf(norm(s)));
  var bar = (t) => 1 + Math.floor(t / 48);
  var endAt = (o2, i) => o2.chords[i + 1]?.[0] ?? o2.bars * 48;
  var keyAt = (o2, t) => o2.keys.findLast((a) => a[0] <= bar(t))[1];
  var pitchName = (p) => pc[mod(p)] + (Math.floor(p / 12) - 1);
  var tag = (el, q, f = "") => el.querySelector(q)?.textContent.trim() || f;
  var asc = (a, b) => a[0] - b[0];
  var byNote = (a, b) => asc(a, b) || a[3] - b[3] || b[2] - a[2];
  var warn = (o2, t, m) => {
    t = clamp(t, 0, o2.bars * 48 - 1);
    let arr = o2.review.flags[t] ??= [];
    if (!arr.includes(m)) arr.push(m);
  };
  var emptySong = (title, bars, bpm) => ({ version: 2, title: title.slice(0, 80), bars, bpm, keys: [], sections: [[1, "冒頭"]], notes: [], chords: [], pedal: [], meter: [4, 4], review: { flags: {}, done: {}, info: [] }, help: "取り込み譜。コード・主旋律・左右の手は推定を含みます。度数は長調基準です。" });
  function addKey(o2, m, key) {
    if (o2.keys.at(-1)?.[0] === m) o2.keys.pop();
    if (o2.keys.at(-1)?.[1] !== key) {
      o2.keys.push([m, key]);
      if (m > 1) warn(o2, (m - 1) * 48, "転調位置を確認");
    }
  }
  function meter(o2, m, n, d) {
    if (n === 4 && d === 4) return;
    if ((n === 2 || n === 3) && d === 4 && (!o2.shortBar || (o2.shortBar === m && measureTicks(o2,m) === n*12))) {
      if (n === 3) o2.shortBarTicks = 36;
      o2.shortBar = m;
      return;
    }
    error("第" + m + "小節は " + n + "/" + d + " 拍子です。Flow は 4/4 と途中の 2/4 または 3/4（1小節）に対応します。");
  }
  function unpack(bytes) {
    const xml = (s) => {
      let doc = new DOMParser().parseFromString(s, "application/xml");
      check(!doc.querySelector("parsererror"), "XML を読み取れません。エクスポートし直してください。");
      return doc;
    };
    if (bytes[0] !== 80 || bytes[1] !== 75) return xml(strFromU8(bytes));
    let size = 0;
    const files = unzipSync(bytes, { filter(f) {
      if (!/\.(musicxml|xml)$/i.test(f.name)) return false;
      size += f.originalSize;
      check(size < 6e7, "解凍サイズが大きすぎます。");
      return true;
    } });
    let root = files["META-INF/container.xml"], path = root && xml(strFromU8(root)).querySelector("rootfile")?.getAttribute("full-path");
    const entry = files[path] || files[Object.keys(files).find((k) => !k.startsWith("META-INF/"))];
    check(entry, "MXL 内に MusicXML がありません。");
    return xml(strFromU8(entry));
  }
  var kinds = { major: "", minor: "m", dominant: "7", "major-seventh": "maj7", "minor-seventh": "m7", diminished: "dim", augmented: "aug", "half-diminished": "m7b5", "diminished-seventh": "dim7", "suspended-fourth": "sus4", "suspended-second": "sus2", "major-sixth": "6", "minor-sixth": "m6", "dominant-ninth": "9", "major-ninth": "maj9", "minor-ninth": "m9", power: "5" };
  function readXML(bytes, title) {
    const doc = unpack(bytes), parts = Array.from(doc.querySelectorAll("score-partwise > part"));
    check(parts.length, "score-partwise の MusicXML を選択してください。");
    const count = Math.max(...parts.map((p) => p.querySelectorAll("measure").length));
    check(count > 0 && count <= 2e3, "1〜2000小節の譜面を選択してください。");
    const o2 = emptySong(title, count, 120), marked = /* @__PURE__ */ new Map(), bpms = /* @__PURE__ */ new Set();
    let tied = 0, grace = 0, overflow = 0;
    const singleStaff = parts.length === 1 && !doc.querySelector("staff:nth-child(n)") && +tag(doc, "staves", "1") === 1;
    for (const [pi, part] of parts.entries()) {
      let div = 1, n = 4, d = 4, transpose = 0;
      const ties = /* @__PURE__ */ new Map();
      for (const [i, measure] of Array.from(part.querySelectorAll("measure")).entries()) {
        const a = i * 48, begin = o2.notes.length, deltaDiv = +tag(measure, "attributes > divisions", div);
        check(deltaDiv > 0, "音価の基準が不正です。");
        div = deltaDiv;
        n = +tag(measure, "time > beats", n);
        d = +tag(measure, "time > beat-type", d);
        meter(o2, i + 1, n, d);
        transpose = +tag(measure, "transpose > chromatic", transpose);
        const lim = n * 48 / d, step = (x) => 12 * Number(x) / div;
        let cur = 0, last = 0, extent = 0, implicit = i === 0 && (measure.getAttribute("implicit") === "yes" || measure.getAttribute("number") === "0");
        const keyList = Array.from(measure.querySelectorAll("attributes > key > fifths")).map((k) => Number(k.textContent));
        if (!pi && keyList.length) addKey(o2, i + 1, pc[mod(keyList[0] * 7 + transpose)]);
        if (new Set(keyList).size > 1) warn(o2, a, "上下段で調号が異なります");
        if (measure.querySelector("repeat, ending, sound[dal-segno], sound[dc], sound[dacapo], sound[dalsegno]")) warn(o2, a, "反復記号を展開せず譜面順で演奏");
        if (measure.querySelector("octave-shift")) warn(o2, a, "オクターブ記号の実音を確認");
        for (const x of measure.children) {
          const dur = step(tag(x, "duration", 0)), t = a + clamp(Math.round(cur), 0, lim - 1);
          switch (x.localName) {
            case "direction":
            case "sound":
              {
                const speed = +(x.getAttribute("tempo") || x.querySelector("sound[tempo]")?.getAttribute("tempo") || tag(x, "per-minute"));
                if (speed > 0) bpms.add(Math.round(speed));
                let r = tag(x, "rehearsal");
                if (!pi && r) {
                  if (o2.sections.at(-1)[0] === i + 1) o2.sections.pop();
                  o2.sections.push([i + 1, r.slice(0, 80)]);
                }
                if (!pi) for (let p of x.querySelectorAll("pedal")) {
                  const kind = p.getAttribute("type");
                  if (["stop", "change", "discontinue"].includes(kind)) o2.pedal.push([t, 0]);
                  if (["start", "change", "resume"].includes(kind)) o2.pedal.push([t, 1]);
                }
              }
              break;
            case "backup":
              cur -= dur;
              if (cur < -0.01) warn(o2, a, "声部の開始位置が小節外");
              cur = Math.max(0, cur);
              break;
            case "forward":
              cur += dur;
              break;
            case "harmony":
              {
                let k = tag(x, "kind"), s = tag(x, "root-step"), bass = tag(x, "bass-step"), at = a + clamp(Math.round(cur + step(tag(x, "offset", 0))), 0, lim - 1);
                if (!Object.hasOwn(kinds, k) || !s) {
                  warn(o2, at, "コード記号を確認");
                  break;
                }
                let note = (z, alt) => pc[mod(pitchOf(z) + Number(alt) + transpose)];
                marked.set(at, note(s, tag(x, "root-alter", 0)) + kinds[k] + (bass ? "/" + note(bass, tag(x, "bass-alter", 0)) : ""));
                if (x.querySelector("degree")) warn(o2, at, "付加音を確認");
              }
              break;
            case "note":
              {
                if (x.querySelector("grace")) {
                  grace++;
                  break;
                }
                if (!x.querySelector("chord")) {
                  last = cur;
                  cur += dur;
                }
                extent = Math.max(extent, cur);
                if (!x.querySelector("pitch")) break;
                const start = Math.round(last), stop = Math.round(last + dur), at = a + start;
                if (stop > lim || cur > lim + 0.05) warn(o2, a, "音価が小節を超過");
                const p = 12 * (1 + Number(tag(x, "octave"))) + rootOf(tag(x, "step")) + Number(tag(x, "alter", 0)) + transpose;
                const staff = +tag(x, "staff", 1), h = singleStaff ? +(p < 60) : +(staff > 1 || pi > 0 && !x.querySelector("staff")), voice = tag(x, "voice", "1");
                if (start < 0 || start >= lim || dur <= 0 || !Number.isInteger(p) || p < 21 || p > 108) {
                  overflow++;
                  warn(o2, a, "小節・音域外の未配置音");
                  (o2.review.unplaced ??= []).push([i + 1, start, Math.round(dur), p, h]);
                  break;
                }
                const id = staff + "/" + voice + "/" + p, prev = ties.get(id), len = Math.max(1, Math.min(stop, lim) - start);
                let row = [at, len, p, h, h ? 66 : 78, false, { voice: pi + ":" + staff + ":" + voice }];
                if (x.querySelector('tie[type="stop"],tied[type="stop"]')) {
                  if (prev && (prev[0] + prev[1] === at || o2.shortBar === i && prev[0] + prev[1] === at - (48 - measureTicks(o2, i)) && at === a)) {
                    prev[1] = at + len - prev[0];
                    row = prev;
                    tied++;
                  } else warn(o2, at, "タイの終点が孤立");
                  ties.delete(id);
                }
                if (row[0] === at) o2.notes.push(row);
                if (x.querySelector('tie[type="start"],tied[type="start"]')) ties.set(id, row);
              }
              break;
          }
        }
        if (i === 0 && extent > 0 && extent < lim - 0.1 && (implicit || extent <= 36)) {
          const pickup = lim - Math.round(extent);
          if (!pi) {
            o2.pickup = pickup;
            warn(o2, 0, "弱起の長さを確認");
          }
          for (let j = begin; j < o2.notes.length; j++) o2.notes[j][0] += pickup;
        } else if (extent > 0 && extent < lim - 0.1) warn(o2, a, "小節の長さが不足");
      }
      for (const row of ties.values()) warn(o2, row[0], "タイの始点が孤立");
    }
    if (bpms.size) o2.bpm = clamp([...bpms][0], 20, 400);
    if (!bpms.size) {
      o2.review.info.push("テンポ記号なし。BPM を入力してください。");
      o2.review.needsBpm = true;
    }
    if (bpms.size > 1) o2.review.info.push("テンポ変化は先頭の値に統一。");
    o2.review.info.push("タイ " + tied + " 件を連結。" + (grace ? " 装飾音 " + grace + " 件を省略。" : "") + (overflow ? " 取込時の未配置 " + overflow + " 音。" : ""));
    return analyzeSong(o2, marked);
  }
  function readMID(bytes, title) {
    const v = parseSong(bytes, title), o2 = emptySong(title, v.bars.length, clamp(Math.round(v.tempos.at(lastAt(v.tempos, 0)).bpm), 20, 400));
    if (v.tempos.some((x) => x.t > 0)) o2.review.info.push("テンポ変化は先頭の値に統一。");
    v.bars.forEach(({ n, d }, i) => meter(o2, i + 1, n, d));
    const tick = (t) => {
      let i = lastAt(v.bars, t + 1e-6);
      return i * 48 + Math.round((t - v.bars[i].t) * 12);
    };
    for (const k of v.keys) addKey(o2, bar(tick(k.t)), pc[mod(k.key + (k.minor ? 3 : 0))]);
    for (const x of v.notes) {
      let a = tick(x.t), b = Math.min(o2.bars * 48, Math.max(a + 1, tick(x.e)));
      if (x.p < 21 || x.p > 108 || a >= b) {
        warn(o2, a, "音域・範囲外の音を除外");
        continue;
      }
      o2.notes.push([a, b - a, x.p, +(x.p < 60), clamp(x.v, 1, 127), false, { voice: "track" + x.r }]);
    }
    o2.review.info.push("C4 未満を左手とし、ペダルを音価に反映。");
    return analyzeSong(o2, /* @__PURE__ */ new Map());
  }
  var qualities = { "": [0, 4, 7], m: [0, 3, 7], 7: [0, 4, 7, 10], maj7: [0, 4, 7, 11], m7: [0, 3, 7, 10], m7b5: [0, 3, 6, 10], dim: [0, 3, 6], aug: [0, 4, 8], sus4: [0, 5, 7], sus2: [0, 2, 7], add9: [0, 4, 7, 2], madd9: [0, 3, 7, 2], 6: [0, 4, 7, 9], m6: [0, 3, 7, 9] };
  var templates = pc.flatMap((name, r) => Object.entries(qualities).map(([q, z]) => ({ r, ch: name + q, tones: z.map((k) => mod(k + r)) })));
