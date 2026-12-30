import unittest
from fractions import Fraction as F
from voice_consensus import solve_consensus
class Test(unittest.TestCase):
 def test_offset_simultaneous(self):
  e=[(0,F(4),[]),(3,F(2),[]),(8,F(2),[])]
  self.assertEqual(solve_consensus(e,F(4)),(F(0),F(0),F(2)))
 def test_early_voice_end(self):
  e=[(i,F(1),[]) for i in range(5)]
  t=solve_consensus(e,F(4));self.assertEqual(t[0],0);self.assertEqual(t,(F(0),F(0),F(1),F(2),F(3)))
 def test_conflict(self):
  e=[(0,F(4),[{'onset':'1'}]),(3,F(2),[]),(8,F(2),[])]
  self.assertIsNone(solve_consensus(e,F(4)))
if __name__=='__main__':unittest.main()
