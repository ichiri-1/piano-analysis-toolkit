import unittest
from fractions import Fraction as F
from beam_temporal import revalidate,solve_remaining
from tuplets import beam_tuplets

def head(x,stem,staff,t,d,b=''):
    return dict(page=1,measure=1,x=x,y=50.,stem=stem,staff=staff,onset=str(t),corrected_duration=str(d),beams=b,head='black',glyph_size=20)
def bars():return [dict(page=1,measure=1,expected_quarters='4')]

class Temporal(unittest.TestCase):
    def test_mixed_units(self):
        es=[(x,d,[{'beams':'a','y':50}]) for x,d in zip((10,20,30,40),(F(1,2),F(1,2),F(1,4),F(1,4)))]
        out,e=beam_tuplets(es,[('0x33',25,35)])
        self.assertEqual([d for _,d,_ in out],[F(1,3),F(1,3),F(1,6),F(1,6)])
        self.assertEqual(sum(d for _,d,_ in out),1)
    def test_cross_staff_beam(self):
        rs=[head(10,1,1,0,F(1,2),'a'),head(24,2,2,1,F(1,2),'a'),head(38,3,1,1,F(1,2),'a')]
        revalidate(rs,bars(),{})
        self.assertEqual([F(r['onset']) for r in rs],[0,F(1,2),1])
    def test_displaced_simultaneous(self):
        rs=[head(10,1,1,0,F(1,2),'a'),head(18,2,2,0,F(3,2)),head(24,3,1,F(1,2),F(1,2),'a'),head(38,4,1,F(1,2),F(1,2),'a')]
        solve_remaining(rs,bars())
        self.assertEqual(F(rs[1]['onset']),0)
    def test_ambiguous(self):
        rs=[head(10,1,1,1,F(1,2),'a'),head(24,2,1,2,F(1,2),'a')]
        revalidate(rs,bars(),{})
        self.assertEqual([r['onset'] for r in rs],['1','2'])
