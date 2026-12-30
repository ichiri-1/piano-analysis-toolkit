from sync import anchored
from fractions import Fraction as F
import unittest
class Test(unittest.TestCase):
 def test_partial(self):self.assertEqual(anchored([(20,F(2),[])],[(20,F(1))],F(4),.8),[F(1)])
 def test_ambiguous(self):self.assertIsNone(anchored([(20,F(1),[])],[(20,F(1)),(20.1,F(2))],F(4),.8))
 def test_overflow(self):self.assertIsNone(anchored([(20,F(2),[])],[(20,F(3))],F(4),.8))
 def test_missing(self):self.assertIsNone(anchored([(20,F(1),[])],[(22,F(1))],F(4),.8))
if __name__=='__main__':unittest.main()
