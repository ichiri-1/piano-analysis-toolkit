import unittest
from fractions import Fraction as F
from rest_dp import solve
from local_timing import recover,revalidate

def note(x,stem,side,t,d,beam=''):
    return dict(x=x,stem=stem,stem_direction=side,onset=t,corrected_duration=str(d),glyph_size=20,beams=beam,head='black')
class Tests(unittest.TestCase):
    def test_more_than_12_rests(self):
        n=note(20,1,'up','',1)
        # Thirteen marked rests, unique total duration, then a note.
        s=[(i,F(1,8),None,[]) for i in range(13)]+[(20,F(1),0,[n])]
        self.assertEqual(solve(s,F(21,8))[id(n)],{F(13,8)})
    def test_ambiguous_rest_ownership(self):
        n=note(10,1,'up','',1)
        s=[(0,F(1),None,[]),(10,F(1),0,[n]),(20,F(1),None,[])]
        self.assertEqual(solve(s,F(2))[id(n)],{F(0),F(1)})
    def test_two_voices(self):
        a=note(0,1,'up','0',2);b=note(0,2,'down','',1);c=note(20,3,'down','',1)
        s=[(0,F(2),0,[a]),(0,F(1),1,[b]),(20,F(1),1,[c])]
        self.assertEqual(solve(s,F(2),2)[id(c)],{F(1)})
    def test_beam_without_known_attack(self):
        a=note(10,1,'up','0',1);b=note(20,2,'up','',F(1,2),'1');c=note(30,3,'up','',F(1,2),'1');d=note(40,4,'up','2',2)
        anchor=note(10,5,'down','0',1);anchor2=note(40,6,'down','2',2)
        w={(1,0):([(r['x'],F(r['corrected_duration']),[r]) for r in (a,b,c,d)],F(4),0),(1,1):([(r['x'],F(r['corrected_duration']),[r]) for r in (anchor,anchor2)],F(4),1)}
        recover(w,[])
        self.assertEqual((b['onset'],c['onset']),('1','3/2'))
    def test_revalidate_duplicate_attack(self):
        a=note(0,1,'up','0',F(1,2),'1');b=note(10,2,'up','0',F(1,2),'1')
        c=note(0,3,'down','0',1)
        w={(1,0):([(r['x'],F(r['corrected_duration']),[r]) for r in (a,b)],F(4),0),(1,1):([(0,F(1),[c])],F(4),1)}
        revalidate(w,[])
        self.assertEqual(b['onset'],'1/2')
        self.assertEqual(b['previous_onset'],'0')
if __name__=='__main__':unittest.main()
