  // src.js
  var { parseMidi, writeMidi } = require_midi_file();
  var mod = (x) => (x % 12 + 12) % 12;
  var clamp = (v, min, max) => Math.min(max, Math.max(min, v));
  function lastAt(list, t) {
    let i = 0, j = list.length;
    while (i + 1 < j) {
      let m = i + j >> 1;
      if (list[m].t <= t) i = m;
      else j = m;
    }
    return i;
  }
  function decodeName(s) {
    const data = Uint8Array.from(s, (c) => c.charCodeAt(0));
    try {
      return new TextDecoder("utf-8", { fatal: true }).decode(data);
    } catch {
      return new TextDecoder("shift_jis").decode(data);
    }
  }
  function parseSong(bytes, title) {
    const { header, tracks } = parseMidi(bytes), div = header.ticksPerBeat;
    if (!div || header.format > 1 || tracks.length !== header.numTracks) throw Error("SMF形式 0 / 1（PPQ）のMIDIを指定してください。");
    const notes = [], tempos = [{ t: 0, bpm: 120 }], meters = [{ t: 0, n: 4, d: 4 }], keys = [], names = [], labels = [];
    let end = 0;
    tracks.forEach((events, i) => {
      let t = 0, name = "", active = /* @__PURE__ */ new Map(), pedal = {}, held = {}, channels = /* @__PURE__ */ new Map();
      function finish(a, v) {
        if (v > a.t) {
          a.e = v;
          notes.push(a);
        }
      }
      function release(ch) {
        for (let a of held[ch] || []) finish(a, t);
        held[ch] = [];
      }
      for (const ev of events) {
        if (ev.deltaTime < 0) throw Error("不正な時刻データです。");
        t += ev.deltaTime / div;
        if (!Number.isFinite(t) || t > 1e5) throw Error("曲の長さを確認してください。");
        let ch = ev.channel, k = ch * 128 + ev.noteNumber;
        switch (ev.type) {
          case "trackName":
            name = decodeName(ev.text);
            break;
          case "marker":
            labels.push({ t, text: decodeName(ev.text) });
            break;
          case "setTempo":
            if (ev.microsecondsPerBeat) tempos.push({ t, bpm: 6e7 / ev.microsecondsPerBeat });
            break;
          case "timeSignature":
            if (ev.numerator && ev.denominator > 0 && ev.denominator <= 64) meters.push({ t, n: ev.numerator, d: ev.denominator });
            break;
          case "keySignature":
            keys.push({ t, key: mod(ev.key * 7 + (ev.scale ? 9 : 0)), minor: !!ev.scale });
            break;
          case "controller":
            if (ev.controllerType === 64) {
              pedal[ch] = ev.value >= 64;
              if (!pedal[ch]) release(ch);
            }
            break;
          case "noteOn":
            if (ch === 9) break;
            if (!channels.has(ch)) {
              channels.set(ch, names.length);
              names.push((name.trim() || "Track " + (i + 1)) + " · ch " + (ch + 1));
            }
            if (!active.has(k)) active.set(k, []);
            active.get(k).push({ t, p: ev.noteNumber, v: ev.velocity, r: channels.get(ch) });
            break;
          case "noteOff":
            {
              let a = active.get(k)?.shift();
              if (a) {
                a.off = t;
                if (pedal[ch]) (held[ch] ??= []).push(a);
                else finish(a, t);
              }
            }
            break;
        }
      }
      for (let ch in held) release(ch);
      for (let arr of active.values()) for (const a of arr) finish(a, t);
      end = Math.max(t, end);
    });
    if (!notes.length) throw Error("音程のあるノートがありません。ドラムの ch 10 は対象外です。");
    const sort = (a) => a.sort((x, y) => x.t - y.t);
    sort(notes);
    sort(tempos);
    sort(meters);
    sort(keys);
    sort(labels);
    const bars = [];
    for (let t = 0; t < end - 1e-6; ) {
      let i = lastAt(meters, t + 1e-7), { n, d } = meters[i], e = Math.min(t + 4 * n / d, meters[i + 1]?.t ?? Infinity);
      bars.push({ t, e, n, d });
      t = e;
      if (bars.length > 6e3) throw Error("6000小節以内のMIDIに分けてください。");
    }
    return { title, notes, tempos, meters, keys, names, bars, labels, end: bars.at(-1).e };
  }
