import unittest
from fractions import Fraction as F
from tuplets import beam_tuplets
class Mixed(unittest.TestCase):
 def test_mixed(self):
  e=[(10,F(1,2),[{'beams':'1','y':50}]),(30,F(1,4),[{'beams':'1','y':50}])]
  a,b=beam_tuplets(e,[('0x33',20,35)])
  self.assertEqual([x[1] for x in a],[F(1,3),F(1,6)])
 def test_missing(self):
  e=[(10,F(1,2),[{'beams':'1','y':50}]),(30,F(1,4),[{'beams':'1','y':50}])]
  self.assertEqual(beam_tuplets(e,[]),(e,[]))
