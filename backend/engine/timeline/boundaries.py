import collections

def staff_bands(ds,legacy=False):
 raw=collections.defaultdict(list); bands=[]
 for d in ds:
  r=d['rect']; it=d['items']
  if len(it)==5 and all(i[0]=='l' and abs(i[1].y-i[2].y)<.1 for i in it) and r.width>15 and 10<r.height<30:bands.append((r.y0,r.height/4,r.x0,r.x1))
  elif r.width>20 and r.height<1 and (legacy or d['type']=='f'):raw[round(r.x0,1),round(r.x1,1)].append((r.y0+r.y1)/2)
 for (l,r),ys in raw.items():
  ys=sorted(set(round(y,3) for y in ys))
  for i in range(len(ys)-4):
   z=ys[i:i+5];s=(z[-1]-z[0])/4
   if 3<s<8 and max(abs(z[j]-z[0]-j*s) for j in range(5))<.2:bands.append((z[0],s,l,r))
 out=[]
 for y,s,l,r in sorted(bands):
  if out and abs(out[-1][0]-y)<.3:
   a,b,c,e=out[-1];out[-1]=(a,b,min(c,l),max(e,r))
  else:out.append((y,s,l,r))
 return out

def barlines(ds,upper,lower):
 y,s,l,r=upper; v,t,ll,rr=lower; groups=collections.defaultdict(list)
 for d in ds:
  q=d['rect']
  if q.width<2 and q.height>2*s and q.y0>=y-s and q.y1<=v+5*t and max(l,ll)-2<=q.x0<=min(r,rr)+2:groups[round(q.x0,1)].append((q.y0,q.y1))
 xs=[]
 for x,segments in sorted(groups.items()):
  merged=[]
  for a,b in sorted(segments):
   if merged and a<=merged[-1][1]+1:merged[-1][1]=max(b,merged[-1][1])
   else:merged.append([a,b])
  if any(a<=y+s*.35 and b>=v+3.65*t for a,b in merged):
   if xs and x-xs[-1]<=s*.85:
    xs[-1]=x
   else:xs.append(x)
 return xs
