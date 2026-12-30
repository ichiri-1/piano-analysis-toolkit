from semantics import *
assert dotted(1,1)==F(3,2)
assert dotted(2,2)==F(7,2)
assert meter_pairs([('0xe082',10,20),('0xe084',10,29)])==[(10,24.5,2,4)]
assert meter_pairs([('0x34',10,20),('0x34',10,30)])==[(10,25,4,4)]
assert meter_pairs([('0x33',10,20)])==[]
assert attach_dots([(10,20),(20,20)],[(15,20)])=={0:1}
print('6 assertions passed')
