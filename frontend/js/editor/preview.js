  function stopPreview() {
    for (let src of preview) try {
      src.stop();
    } catch {
    }
    preview = [];
  }
  function listen(mode, oOverride, indexOverride) {
    const track=oOverride||o, ix=indexOverride??idxEdit;
    stopPreview();
    audio();
    const t = track.chords[ix][0], end = endAt(track, ix), s = 5 / track.bpm / 0.75, now = ac.currentTime + 0.045;
    let notes = track.notes.filter((x) => x[0] < end && x[0] + x[1] > t && (!mode || x[5]));
    if (mode === 2) {
      const ch = norm(track.chords[ix][1]), r = pitchOf(ch), bass = pitchOf(ch.split("/")[1] || ch);
      const keys = chordKeys(absoluteChord(ch, -shift(pos)), pos);
      notes = [36 + bass, ...Object.keys(keys).map((k) => 55 + mod(+k - 55))].map((p) => [t, 18, p, 0, 70]);
    }
    const clock=expressionClock(track)
    if(!mode&&track.scoreExpression?.length){
      notes=expressNotes(notes.map(([a,d,p,h,v])=>[a,a+d-1,p,h,v,p]),track).map(([a,b,p,h,v])=>{
        const pedal=track.scoreExpression.find(e=>e.kind==="pedal"&&e.tick<b+1&&e.end>b+1)
        return [a,(pedal?.end??b+1)-a,p,h,v]
      }).filter(n=>n[0]<end&&n[0]+n[1]>t)
    }
    ui("Error").textContent = notes.length ? "" : "この区間に対象の音がありません。";
    for (let [a, d, p, h, v] of notes) {
      const { b, root } = builtin(p), src = ac.createBufferSource(), g = ac.createGain();
      src.buffer = b;
      src.playbackRate.value = 2 ** ((p - root) / 12);
      const start = now + Math.max(0, clock.at(a) - clock.at(t)) * s,
        dur = Math.min(4, (clock.at(Math.min(a + d, end)) - clock.at(Math.max(a, t))) * s);
      g.gain.setValueAtTime(0.35 * v / 90, start);
      g.gain.setTargetAtTime(1e-4, start + dur, 0.045);
      src.connect(g);
      g.connect(volume);
      src.start(start);
      src.stop(start + dur + 0.22);
      preview.push(src);
    }
  }
  click("Play", () => listen(0));
  click("Lead", () => listen(1));
  click("Listen", () => listen(2));
  click("Stop", stopPreview);
