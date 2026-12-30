from notation import classify
assert classify('0xe4e7')=='rest.1/4'
assert classify('0xe10a',True)=='rest.1/4'
assert classify('rests.4')=='rest.1/4'
assert classify('0xe084')=='meter.digit.4'
assert classify('0xe084',True)=='unknown'
assert classify('timesig.C44')=='meter.common'
assert classify('0xe1e7')=='dot'
assert classify('0xe262')=='accidental.sharp'
assert classify('0xe650',True)=='pedal.down'
assert classify('0xe999')=='unknown'
assert classify('0x33')=='text.digit_candidate'
print('11 dictionary unit checks passed')
