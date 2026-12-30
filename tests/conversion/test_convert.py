import unittest
from backend.services.converter import convert


def bar(n=1, meter="4/4", beats="4"):
    return dict(measure=n,meter=meter,expected_quarters=beats)


def row(**changes):
    return dict(dict(measure="1", staff="1", onset="1/3", corrected_duration="1/2",
                     timeline_status="candidate", sounding_pitch_candidate="60"), **changes)


def run(rows, bars=None, order=(1,)):
    return convert(rows, bars or [bar()], {"playback_order":order})


class Conversion(unittest.TestCase):
    def test_unisons_are_not_removed(self):
        d, refs, issues, blocked = run([row(), row(), row(staff="4")])
        self.assertFalse(blocked or issues)
        self.assertEqual([n[:4] for n in d["notes"]], [[4,6,60,0],[4,6,60,0],[4,6,60,1]])
        self.assertEqual([n[6]["pdfRow"] for n in d["notes"]], [0,1,2])
        self.assertEqual([ref["ticks"] for ref in refs], [[4],[4],[4]])

    def test_preserve_unplaced(self):
        d, refs, issues, blocked = run([row(),row(onset=""),row(onset="1/8"),row(sounding_pitch_candidate=""),
            row(timeline_status="grace_candidate"),row(sounding_pitch_candidate="109"),row(onset="4")])
        self.assertEqual(len(d["notes"]),1)
        self.assertEqual(len(refs),7)
        self.assertEqual([x["row"] for x in issues], list(range(1,7)))
        self.assertFalse(blocked)

    def test_short_pickup_and_repeat(self):
        d, refs, issues, blocked = run([row(),row(measure="2")],[bar(beats="1"),bar(2,"2/4","2"),bar(3)],(1,2,3))
        self.assertEqual(d["pickup"],36)
        self.assertEqual(d["shortBar"],2)
        self.assertEqual([ref["ticks"] for ref in refs],[[40],[52]])
        d, refs, _, _ = run([row()],order=(1,1))
        self.assertEqual(refs[0]["ticks"],[4,52])

    def test_verified_short_measure(self):
        mid = dict(bar(2, beats="3"), status="verified_short_measure")
        rows = [row(measure="2", onset="2", corrected_duration="1"),
                row(measure="2", onset="3"), row(measure="3", onset="0")]
        draft, refs, issues, blocked = run(rows, [bar(), mid, mid, bar(3)], (1,2,3))
        self.assertFalse(blocked)
        self.assertEqual((draft["shortBar"], draft["shortBarTicks"]), (2, 36))
        self.assertEqual([r["ticks"] for r in refs], [[72], [], [96]])
        self.assertEqual([r["row"] for r in issues], [1])
        self.assertTrue(run(rows, [bar(), mid, bar(2, beats="3"), bar(3)], (1,2,3))[-1])
        self.assertTrue(run(rows, [bar(), mid, bar(3)], (1,2,2,3))[-1])

    def test_unsupported(self):
        self.assertTrue(run([row()],[bar(meter="3/4",beats="3")])[-1])
        self.assertTrue(run([row()],order=None)[-1])
        self.assertTrue(run([row(onset="")])[-1])
        self.assertTrue(run([row()],[bar(),bar(beats="2")])[-1])
