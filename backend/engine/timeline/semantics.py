'''Conservative geometric meter pairing and flag/dot attachment. All outputs are candidates.'''
from fractions import Fraction as F
from collections import defaultdict
import math

def meter_pairs(sy):
 digits=[]; out=[]
 for n,x,y in sy:
  if n=='timesig.C44' or n=='0xe08a':out.append((x,y,4,4))
  elif n=='0xe08b':out.append((x,y,2,2))
  elif n.startswith('0x'):
   c=int(n,16)
   if 0xe080<=c<=0xe089:digits.append((x,y,c-0xe080,True))
   elif 48<=c<=57:digits.append((x,y,c-48,False))
 for x,y,a,m in digits:
  matches=[(abs(u-x),u,v,b) for u,v,b,k in digits if k==m and abs(u-x)<1.5 and 7<v-y<12 and b in (1,2,4,8) and a>0]
  if len(matches)==1:
   _,u,v,b=matches[0];out.append(((x+u)/2,(y+v)/2,a,b))
 return out

def attach_dots(events, dots, spacing=4.5):
 # each dot belongs to one nearest compatible event, not every nearby note
 assigned=defaultdict(list)
 for x,y in dots:
  cand=[]
  for i,(xx,yy) in enumerate(events):
   dx=x-xx;dy=abs(y-yy)
   if .35*spacing<dx<2.6*spacing and dy<.7*spacing:cand.append((dx+2*dy,i))
  cand.sort()
  if cand and (len(cand)==1 or cand[1][0]-cand[0][0]>.15*spacing):assigned[cand[0][1]].append(x)
 return {i:min(2,len(set(round(x,1) for x in xs))) for i,xs in assigned.items()}

def dotted(d,n):return F(d)*sum((F(1,2**i) for i in range(n+1)),F(0))
