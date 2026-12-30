import unittest
from fractions import Fraction as F
from voice_relaxed import solve_relaxed
class Test(unittest.TestCase):
 def test_short_voice(self):self.assertEqual(solve_relaxed([(0,F(4),[]),(0,F(1),[]),(10,F(1),[])],F(4)),(F(0),F(0),F(1)))
 def test_overflow(self):self.assertIsNone(solve_relaxed([(0,F(5),[]),(0,F(4),[])],F(4)))
 def test_no_polyphony(self):self.assertIsNone(solve_relaxed([(0,F(4),[])],F(4)))
