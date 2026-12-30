from directed_voice import solve_directed
from fractions import Fraction as F
import unittest
class Test(unittest.TestCase):
 def test_offset_simultaneous(self):
  es=[(0,F(4),[{'stem_direction':'down'}])]+[(x,F(1),[{'stem_direction':'up'}]) for x in (3,10,20,30)]
  self.assertEqual(solve_directed(es,F(4)),(0,0,1,2,3))
 def test_conflict(self):
  es=[(0,F(4),[{'stem_direction':'down'}]),(3,F(4),[{'stem_direction':'up','onset':'1'}])]
  self.assertIsNone(solve_directed(es,F(4)))
if __name__=='__main__':unittest.main()
