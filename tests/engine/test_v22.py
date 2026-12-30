import unittest
from fractions import Fraction as F
from tuplets import beam_tuplets
class Rules(unittest.TestCase):
 def test_quintuplet(self):
  e=[(x,F(1,4),[{'beams':'1','y':50}]) for x in range(10,60,10)]
  a,b=beam_tuplets(e,[('0x35',30,35)])
  self.assertEqual(sum(x[1] for x in a),F(1));self.assertEqual(len(b),1)
 def test_septuplet(self):
  e=[(x,F(1,4),[{'beams':'1','y':50}]) for x in range(10,80,10)]
  a,b=beam_tuplets(e,[('0x37',40,35)])
  self.assertEqual(sum(x[1] for x in a),F(1));self.assertEqual(len(b),1)
