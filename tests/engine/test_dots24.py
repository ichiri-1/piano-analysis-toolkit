from rhythm_rules import event_dots
from fractions import Fraction as F
n=lambda x,y:dict(x=x,y=y)
for count in range(4):
 a=[];e=event_dots([(10,F(1),[n(10,10)])],{},[(15+2*i,10) for i in range(count)],audit=a)
 assert e[0][1]==sum((F(1,2**i) for i in range(count+1)),F(0))
 assert len(a)==count
print('4 dot count tests passed')
