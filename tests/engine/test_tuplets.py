import unittest
from fractions import Fraction as F
from tuplets import beam_tuplets
class Test(unittest.TestCase):
 def test_group(self):
  e=[(x,F(1,2),[{'beams':'1','y':50}]) for x in (10,20,30)]
  a,b=beam_tuplets(e,[('0x33',20,35)]);self.assertEqual([x[1] for x in a],[F(1,3)]*3);self.assertEqual(len(b),1)
 def test_no_digit(self):
  e=[(x,F(1,2),[{'beams':'1','y':50}]) for x in (10,20,30)]
  self.assertEqual(beam_tuplets(e,[]),(e,[]))
 def test_ambiguous(self):
  e=[(x,F(1,2),[{'beams':'1','y':50}]) for x in (10,20,30)]
  self.assertEqual(beam_tuplets(e,[('0x33',20,35),('0x33',21,35)]),(e,[]))
if __name__=='__main__':unittest.main()

class PartialBeamTest(unittest.TestCase):
 def test_partial(self):
  e=[(x,F(1,4) if x<40 else F(1,2),[{'beams':'1;2' if x<40 else '1','y':50}]) for x in (10,20,30,40)]
  a,b=beam_tuplets(e,[('0x33',20,85)]);self.assertEqual([x[1] for x in a],[F(1,6)]*3+[F(1,2)])
