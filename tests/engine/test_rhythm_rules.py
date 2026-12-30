from rhythm_rules import event_dots
from fractions import Fraction as F
n=lambda x,y:dict(x=x,y=y)
assert event_dots([(10,F(1),[n(10,10),n(10,15)])],{},[(15,10),(15,15)])[0][1]==F(3,2)
assert event_dots([(10,F(1),[])],{10:10},[(15,10),(18,10)])[0][1]==F(7,4)
assert event_dots([(10,F(1),[n(10,10)])],{},[])[0][1]==1
print('3 tests passed')
