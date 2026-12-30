import unittest
from fractions import Fraction as F

import fitz

from backend.services.analyzer import curves, duplicates, metric, octave, pitch, voices
from backend.services.converter import convert


class OctaveTest(unittest.TestCase):
    bands = [(20, 5, 0, 100), (80, 5, 0, 100)]
    line = fitz.Rect(15, 60, 90, 60)

    def test_hook_between_staves(self):
        for hook, staff, shift in [(fitz.Rect(90, 60, 90, 65), 2, 12),
                                   (fitz.Rect(90, 55, 90, 60), 1, -12)]:
            result = octave.locate((10, 60), self.bands, [self.line, hook])
            self.assertEqual(result[1:3], (staff, shift))

    def test_single_chord_octave_requires_terminal_hook(self):
        line = fitz.Rect(26, 10, 29, 10)
        hook = fitz.Rect(29, 10, 29, 15)
        args = (10, 13), self.bands
        self.assertEqual(octave.locate(*args, [line,hook])[1:3], (1,12))
        with self.assertRaises(ValueError):
            octave.locate(*args, [line])
        with self.assertRaises(ValueError):
            octave.locate(*args, [line,hook,self.line,fitz.Rect(24,10,43,10)])
        with self.assertRaises(ValueError):
            octave.locate(*args, [line,hook,fitz.Rect(29,5,29,10)])
        result = octave.locate((10,60), self.bands, [fitz.Rect(26,60,29,60),fitz.Rect(29,55,29,60)])
        self.assertEqual(result[1:3], (1,-12))

    def test_above_first_staff(self):
        result = octave.locate((10, 10), self.bands, [fitz.Rect(15, 10, 80, 10)])
        self.assertEqual(result[1:3], (1, 12))

    def test_ambiguous_or_missing(self):
        for lines in ([], [self.line], [self.line, self.line]):
            with self.assertRaises(ValueError):
                octave.locate((10, 60), self.bands, lines)


class ReviewTest(unittest.TestCase):
    def test_courtesy_requires_next_system(self):
        keys = [dict(page=1, staff=i, key="FC", sign=1, status="candidate")
                for i in range(1,7)]
        tails = {(1,i): (("FC",1), [dict(status="unmatched")]) for i in (1,2)}
        keys[2]["status"] = keys[3]["status"] = "unresolved"
        pitch.classify_courtesies(keys, tails)
        self.assertEqual(tails[1,1][1][0]["status"], "unmatched")
        keys[2]["status"] = keys[3]["status"] = "candidate"
        pitch.classify_courtesies(keys, tails)
        self.assertEqual(tails[1,2][1][0]["next_system"], 2)

    def test_dot_ownership_and_order(self):
        base = dict(staff="1", measure="1", page="1", duration_candidate="1",
                    corrected_duration="3/2", onset="0", timeline_status="base")
        rows = [dict(base, x="10", y="10", stem_direction="up", stem="1"),
                dict(base, x="10", y="25", stem_direction="down", stem="2"),
                dict(base, x="20", y="25", stem_direction="down", stem="3", corrected_duration="3")]
        self.assertIsNone(voices.voice_proposal(rows, [0,1], [(14,17)], 5, F(4)))
        self.assertIsNone(voices.voice_proposal(rows, [0,1], [(14,10)], 5, F(3)))
        bars = [dict(measure=1, staff=1, page=1, status="candidate", expected_quarters=4)]
        self.assertEqual(voices.inspect(rows,bars,[],{})[0]["kind"], "onset_order")
        dot = dict(target_kind="note", measure=1, hand=0, target_heads="10:10;10:25",
                   x=14, y=10, status="candidate")
        updates = voices.inspect(rows,bars,[dot],{(1,1):5})
        self.assertEqual([u["kind"] for u in updates], ["voice_correction"]*2)
        self.assertEqual([r["corrected_duration"] for r in rows], ["3/2","1","3"])
        self.assertEqual(rows[2]["onset"], "1")

    def test_cross_beam_requires_meter_and_consistent_anchors(self):
        rows = [dict(x=i*10, staff=str(i%2+1), beams="8", onset="", corrected_duration="1/2")
                for i in range(4)]
        self.assertEqual(metric.cross_beam(rows,range(4),5,F(2),[])[3][0], F(3,2))
        self.assertFalse(metric.cross_beam(rows,range(4),5,F(4),[]))
        rows[2]["onset"]="1/2"
        self.assertFalse(metric.cross_beam(rows,range(4),5,F(2),[]))

    def test_tie_boundaries(self):
        a = dict(natural_midi="60", octave_shift=0, sounding_pitch_candidate=60,
                 measure=1, onset="3", corrected_duration="1")
        b = dict(a, measure=2, onset="0")
        self.assertEqual(curves.endpoint_flags(a,b,{1:0,2:4}), [])
        b.update(onset="1", octave_shift=12, sounding_pitch_candidate=72)
        self.assertEqual(set(curves.endpoint_flags(a,b,{1:0,2:4})),
                         {"octave_boundary","pitch_mismatch","time_gap"})

    def test_shared_head_requires_explicit_link(self):
        base = dict(page=1, measure=1, staff="1", onset="0", x="2", y="2",
                    corrected_duration="1", timeline_status="candidate", sounding_pitch_candidate=60)
        first = dict(base, stem="1", stem_direction="up", shared_stem_split="primary")
        second = dict(base, stem="2", stem_direction="down", shared_stem_split="candidate", original_stem="1")
        bars = [dict(measure=1, meter="4/4", expected_quarters=4)]
        for change, kind in [({}, "shared_head"), ({"x":"3"}, "separate_positions"),
                             ({"corrected_duration":"2"}, "different_lengths"),
                             ({"original_stem":"3"}, "ambiguous")]:
            rows = [dict(second, **change), first]
            groups, _ = duplicates.audit(rows, "test")
            self.assertEqual(groups[0]["classification"],kind)
            draft, mapping, issues, blocked = convert(rows, bars, {"playback_order":[1]}, groups)
            self.assertFalse(issues or blocked)
            self.assertEqual(len(draft["notes"]), 2 if change else 1)
            if not change:
                self.assertEqual(mapping[0]["attackRow"],1)
                self.assertEqual(mapping[0]["ticks"],mapping[1]["ticks"])
