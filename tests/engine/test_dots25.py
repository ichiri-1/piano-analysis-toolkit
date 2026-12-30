from rhythm_rules import event_dots
from fractions import Fraction as F
a=[]
e=event_dots([(10,F(1),[dict(x=10,y=10),dict(x=10,y=20)])],{},[(18,10),(18,15)],audit=a)
assert e[0][1]==F(3,2)
assert all(r['owner']==0 for r in a)
print('chord displaced dot passed')
