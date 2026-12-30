// 音符は譜面の小節内で扱い、練習用の配列を作るときに演奏順を展開する。
const proofNames={missing:"未配置",duplicate:"重複",review:"要確認",match:"4項目一致",edited:"修正済み",plain:"比較なし",removed:"削除済み"};
function proofBeats(t) {
  if(t==null) return "";
  for(const d of [12,6,4,3,2,1]) if(t%d===0) return d===12?String(t/12):t/d+"/"+(12/d);
}
function proofTicks(input) {
  const s=input.trim();
  if(!/^(?:\d+(?:\.\d+)?|\d+\/\d+)$/.test(s)) throw Error("拍は 0、1.5、1/3 のように入力してください。");
  const [a,b=1]=s.split("/").map(Number);
  if(!Number.isInteger(a*12/b)) throw Error("拍は1/12拍単位で指定してください。");
  return a*12/b;
}
function proofModel(job,score,base,withTies) {
  const bars=new Map(score.measures.map(m=>[m.measure,m]));
  const original=new Map(), sourceNotes=new Map(), positions=new Map();
  const xmlOnly=new Map(), comparison=job.comparison;
  score.order.forEach((m,i)=>{
    if(!positions.has(m)) positions.set(m,[]);
    positions.get(m).push(i);
  });
  for(const n of base.notes) {
    const id=n[6].pdfRow;
    if(!sourceNotes.has(id)) sourceNotes.set(id,[]);
    sourceNotes.get(id).push(n);
  }
  for(const r of score.rows) {
    const n=sourceNotes.get(r.row)?.[0];
    const a={...r,placed:!!n,voice:n?.[6].xmlVoice||"",tie:null,alerts:[]};
    if(n) Object.assign(a,{start:n[0]%48-(n[0]<48?base.pickup||0:0),length:n[1],pitch:n[2],hand:n[3]});
    original.set(r.row,a);
  }
  for(const entry of comparison?.ledger||[]) {
    if(!entry.pdf) {
      if(!xmlOnly.has(entry.measure)) xmlOnly.set(entry.measure,[]);
      xmlOnly.get(entry.measure).push(entry.xml);
      continue;
    }
    const r=original.get(entry.pdf.row);
    if(!r) continue;
    r.xml=entry.xml;
    r.match=entry.diff.length===0 && !entry.pdf.grace;
    if(entry.diff.length) r.alerts.push("照合　"+entry.diff.map(k=>compareLabels[k]).join("・"));
  }
  function alertRow(id,msg) {
    const r=original.get(id);
    if(r&&!r.alerts.includes(msg)) r.alerts.push(msg);
  }
  for(const issue of job.issues||[]) if(!sourceNotes.has(issue.row)) alertRow(issue.row,issue.reason);
  for(const r of job.timing||[]) if(!r.after) for(const i of r.rows) alertRow(i,pdfTimingLabels[r.kind]||"声部・発音順");
  for(const r of job.curves||[]) for(const i of [r.source,r.target]) alertRow(i,"タイ・スラーの接続");
  for(const r of comparison?.tieAudit||[]) if(r.reason!=="両資料のタイが一致") alertRow(r.source,r.reason);
  if(withTies) for(const [id,next] of comparison.ties) if(original.has(id)) original.get(id).tie=next;

  function build(changes) {
    const rows=new Map(), at=new Map(), notes=[], missing=[], collisions=[], errors=[];
    for(const [id,r] of original) rows.set(id,{...r});
    for(const [key,change] of Object.entries(changes)) {
      const id=Number(key);
      const old=original.get(id);
      rows.set(id,{...old,...change,row:id,alerts:old?.alerts||[],size:old?.size||16,edited:true,placed:!change.removed});
    }
    const ids=new Map(), starts=new Map();
    for(const r of rows.values()) {
      if(r.removed) continue;
      if(!r.placed) {missing.push(r);continue;}
      const bar=bars.get(r.measure);
      if(!bar || r.start==null || r.length==null || r.length<=0 || r.start<0 || r.start+r.length>bar.length || r.pitch<21 || r.pitch>108) {
        errors.push({row:r.row,message:"小節・音域・音価を確認してください。"});
        continue;
      }
      const slot=[r.measure,r.start,r.pitch].join("/");
      if(at.has(slot)) {
        const other=at.get(slot);
        other.duplicate=r.duplicate=true;
        collisions.push([other.row,r.row]);
      } else at.set(slot,r);
      const placed=[];
      for(const index of positions.get(r.measure)||[]) {
        const tick=index*48+r.start+(index===0?base.pickup||0:0);
        const old=sourceNotes.get(r.row)?.[0];
        const meta={...old?.[6],pdfRow:r.row};
        if(r.edited) {
          meta.manual=true;
          if(r.voice) meta.voice=r.voice;
          else delete meta.voice;
        }
        const note=[tick,r.length,r.pitch,r.hand,old?.[4]??(r.hand?66:78),false,meta];
        notes.push(note);
        placed.push(note);
        starts.set(note,r.row);
      }
      ids.set(r.row,placed);
    }
    // 修正により新たに重なった声部と保持中の同じ鍵をチェックする。
    const overlaps=[], byMeasure=new Map();
    for(const r of rows.values()) {
      if(!ids.has(r.row)) continue;
      const prior=byMeasure.get(r.measure)||[];
      for(const n of prior) {
        if(!r.edited && !n.edited) continue;
        if(r.start>=n.start+n.length || n.start>=r.start+r.length || r.start===n.start) continue;
        const sameKey=r.pitch===n.pitch;
        if(sameKey || (r.voice && r.voice===n.voice && r.hand===n.hand)) {
          const reason=sameKey?"保持中の同音":"同じ声部の重なり";
          if(sameKey) r.held=n.held=true;
          r.overlap=n.overlap=reason;
          overlaps.push([n.row,r.row,reason]);
        }
      }
      prior.push(r);
      byMeasure.set(r.measure,prior);
    }
    const edges=[],incoming=new Set();
    for(const r of rows.values()) {
      if(!r.placed || r.tie==null) continue;
      const targets=ids.get(r.tie), sources=ids.get(r.row);
      const target=rows.get(r.tie);
      const valid=sources?.length && targets?.length===sources.length &&
        !r.duplicate && !target.duplicate && !r.held && !target.held && !incoming.has(r.tie) &&
        sources.every((a,i)=>{
          const b=targets[i];
          return a[2]===b[2] && a[3]===b[3] && a[0]<b[0] && realTick(a[0]+a[1],base)===realTick(b[0],base);
        });
      if(!valid) {
        if(r.edited) errors.push({row:r.row,message:"タイは同じ手・音高で、直後の重複しない音に接続してください。"});
        else {r.tie=null;r.tieSkipped=true;}
        continue;
      }
      incoming.add(r.tie);
      sources.forEach((n,i)=>edges.push([n,targets[i]]));
    }
    const linked=new Set();
    for(const [first,second] of edges.sort((a,b)=>b[0][0]-a[0][0])) {
      first[1]=second[0]+second[1]-first[0];
      first[6].tieRows=[starts.get(second),...(second[6].tieRows||[])];
      linked.add(second);
    }
    for(const r of rows.values()) {
      r.problem=errors.find(e=>e.row===r.row)?.message;
      r.kind=r.removed?"removed":!r.placed?"missing":r.duplicate?"duplicate":r.problem||r.tieSkipped||r.overlap?"review":
        r.edited?"edited":r.alerts.length?"review":r.match?"match":"plain";
      r.urgent=["missing","review","duplicate"].includes(r.kind);
    }
    const ordered=[...rows.values()].sort((a,b)=>a.page-b.page||a.measure-b.measure||a.x-b.x||a.y-b.y||a.row-b.row);
    const draft={...base,notes:notes.filter(n=>!linked.has(n)).sort(byNote)};
    return {rows,ordered,draft,errors,collisions,overlaps,missing,joined:linked.size};
  }
  return {original,bars,positions,xmlOnly,build};
}
