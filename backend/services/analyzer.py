"""One invocation per PDF isolates the legacy timeline module's run state."""
import sys
import traceback
from pathlib import Path
import fitz

from .storage import ROOT, DATA, TEMP, load, save, table, read_table
from .converter import convert, write_conversion

# v110 uses bare sibling imports. Keep those local to the worker process.
sys.path.insert(0, str(ROOT / "backend/engine/timeline"))
import timeline
from backend.engine import pitch, octave, duplicates, metric, voices, curves, polyphony


def analyze(pdf, out, name):
    with fitz.open(pdf) as doc:
        if not doc.is_pdf or doc.needs_pass or not doc.page_count:
            raise ValueError("暗号化・破損・空のPDFは解析できません。")
        if not any(page.get_texttrace() for page in doc):
            raise ValueError("楽譜の文字情報がありません。画像PDFはAudiverisでMXLに変換してください。")
    rows, bars = timeline.run(str(pdf))
    if not rows or not bars:
        raise ValueError("対応する五線・音符を検出できません。MXLでの取り込みをお試しください。")
    table(out / "rests.csv", timeline.run.rests, ["measure","staff","x","length"])
    from .interpretation import tempos
    save(out / "tempo.json", tempos(pdf))
    table(out / "notes.csv", rows)
    table(out / "bars.csv", bars)
    dots = timeline.run.dot_audit
    table(out / "dots.csv", dots, ["page"])
    nav = timeline.run.navigation
    save(out / "navigation.json", nav)
    save(out / "timeline_audit.json", {"short":timeline.run.short_audit,
         "stem_changes":timeline.run.stem_changes,"stem_unresolved":timeline.run.stem_unresolved})
    # Preserve the CSV representation of fractions and blank fields used by v112.
    enriched = read_table(out / "notes.csv")
    info, keys, marks = pitch.run(str(pdf), enriched, read_table(out / "bars.csv"))
    table(out / "pitch.csv", enriched)
    table(out / "keys.csv", keys, ["page", "staff", "key", "status"])
    table(out / "accidentals.csv", marks, ["page", "staff", "x", "y", "status"])
    try:
        sounding, spans, changes = octave.run(str(pdf), enriched)
    except ValueError as exc:
        return dict(heads=len(rows), measures=len(bars)//2, blocked=f"オクターブ記号の範囲が不明です。{exc}。")
    table(out / "octaves.csv", spans, ["page", "staff", "start", "end"])
    table(out / "octave_changes.csv", changes, ["page", "staff", "before", "after"])
    table(out / "sounding.csv", sounding)
    # Preserve the three legacy tables for direct v110/v112/v102 comparisons.
    spacing, paths = curves.read_geometry(pdf)
    timing = metric.recover(sounding, bars, spacing, metric.evidence(pdf))
    timing.extend(polyphony.recover(sounding,bars,timeline.run.rests,spacing))
    timing.extend(voices.inspect(sounding, bars, dots, spacing))
    timing.sort(key=lambda r: (r["measure"], r["hand"]))
    table(out / "dots.csv", dots, ["page"])
    table(out / "performance.csv", sounding)
    table(out / "timing.csv", timing, ["page", "measure", "kind", "rows"])
    dup, counts = duplicates.audit(sounding, name)
    duplicates.refine(sounding,dup)
    table(out / "duplicates.csv", dup, ["measure", "onset", "pitch", "rows"])
    edges = curves.audit(sounding, bars, spacing, paths, dup)
    table(out / "curves.csv", edges, ["page", "kind", "source", "target", "flags", "decision"])
    flagged = [edge for edge in edges if edge["decision"]=="review"]
    courtesy = [mark for mark in marks if mark["status"]=="courtesy_key"]
    shared = sum(d["classification"]=="shared_head" for d in dup)
    converted = convert(sounding, bars, nav, dup)
    if not converted[3]:
        from backend.engine.expression import extract
        marks_out = extract(pdf, sounding, bars, edges, *converted[:2], timeline.run.rests, nav["playback_order"])
        save(out/"expression.json", marks_out)
    conversion = write_conversion(out, converted, dup,
                                  timing=timing, curves=flagged, octaves=spans, courtesy=courtesy)
    return dict(heads=len(rows), measures=len({b["measure"] for b in bars}),
                assigned=info["assigned"], unmatched=info["unmatched"], courtesy_marks=len(courtesy),
                onsets=sum(r["onset"] != "" for r in sounding), shifted=len(changes),
                duplicates=len(dup)-shared, shared_heads=shared,
                corrections=sum("after" in r for r in timing),
                timing_review=sum("after" not in r for r in timing),
                ties=sum(e["kind"]=="tie" for e in edges), slurs=sum(e["kind"]=="slur" for e in edges),
                curve_review=len(flagged), extra_attacks=counts["extra_attacks"]-shared, **conversion)


def worker(job):
    pdf, out = TEMP / (job + ".pdf"), DATA / job
    meta = load(out / "metadata.json")
    try:
        summary = analyze(pdf, out, Path(meta["name"]).stem)
        save(out / "summary.json", summary)
    except Exception as exc:
        traceback.print_exc()
        message = str(exc) if isinstance(exc, ValueError) else "PDFを解析できませんでした。原譜の形式を確認してください。"
        save(out / "error.json", {"message": message})
        return 1
    finally:
        if not meta.get("audiveris"):
            pdf.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(worker(sys.argv[1]))
