from scan import dotted
from analyze import analyze,compare,run
import sys,tempfile,csv
from pathlib import Path
def test():
 ns=[dict(track=0,beamids=[],hand=0,x=[0,12,55,65][i],y=10,small=False,rest=[],stem=i,up=True,dur=12,start=None)for i in range(4)]
 ns.append(dict(track=0,beamids=[],hand=0,x=0,y=30,small=False,rest=[],stem=-1,up=None,dur=48,start=None))
 assert dotted(12,2)==21
 analyze(ns,dict(span=48,rests=[],tremolo=[]))
 assert [e['start']for e in ns]==[0,12,24,36,0]
 r=[1,1,2,'a','b',60,'連続']
 z={'a':dict(track=0,beamids=[],hand=1,m=1,start=36,pitch=60,dur=12),'b':dict(track=0,beamids=[],hand=1,m=2,start=0,pitch=60,dur=6)}
 assert compare(r,z,[[36,18,60,1]])=='保持一致'
 assert compare(r,z,[[36,12,60,1],[48,6,60,1]])=='再打鍵あり'
 assert compare(r,z,[[36,12,60,1]])=='保持要確認'
 if len(sys.argv)>1:
  with tempfile.TemporaryDirectory() as folder:
   s=run(sys.argv[1],None,folder)
   assert s['符頭数']==4078 and s['今回未定']==5
   bars=list(csv.reader(open(Path(folder)/'bars.csv',encoding='utf-8-sig')))
   assert [r[1] for r in bars[209:212]]==['4/4','2/4','4/4']
   assert [r[0] for r in bars[1:] if r[3]!='[]']==['120','134','204']
   rows=list(csv.reader(open(Path(folder)/'ties.csv',encoding='utf-8-sig')))
   assert {r[5]for r in rows if r[3].startswith('N115-')and r[4].startswith('N116-')}=={'37','49'}
 print('OK')
test()
