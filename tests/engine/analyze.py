from scan import scan,read_app
from solve import analyze
from collections import defaultdict,Counter
from pathlib import Path
import fitz,csv,json,sys
def curves(pdf,bars):
 pages=defaultdict(list)
 for m,ns in bars.items():
  for i,e in enumerate(ns,1):
   e['id']=f'{m}.{i}';pages[e['page']].append(e)
 out=[];ends={};starts={}
 for p in fitz.open(pdf):
  ns=pages[p.number+1]
  for d in p.get_drawings():
   if d['items'][0][0]!='c':continue
   _,a,u,v,b=d['items'][0]
   if b.x<=a.x or abs((u.x-a.x)/(b.x-a.x)-.2)>.002 or abs(a.y-b.y)>.25:continue
   sign=1 if u.y>a.y else -1
   def candidates(pt,start):
    hits=[]
    for e in ns:
     dy=(pt.y-e['y'])*sign;dx=(pt.x-e['x']-2.7)*(1 if start else -1)
     if -1<dx<11 and -3.0<dy<4.5:hits.append((abs(dx-3.35)+2*abs(dy-1.65),e))
    return hits
   ls=candidates(a,True);rs=candidates(b,False)
   pairs=[(s+t,l,r) for s,l in ls for t,r in rs if l['hand']==r['hand'] and l['pitch']==r['pitch'] and l['x']<r['x'] and r['m']-l['m'] in (0,1)]
   if pairs:
    cost,l,r=min(pairs,key=lambda z:z[0])
    ok=l['start']!=None and r['start']!=None and l['start']+l['dur']==r['start']+l['span']*(r['m']-l['m'])
    out.append([p.number+1,round(a.x,2),round(b.x,2),l['id'],r['id'],l['pitch'],'連続' if ok else '要確認'])
   else:
    row=[p.number+1,round(a.x,2),round(b.x,2),'','','','端点未対応']
    out.append(row)
    if ls and b.x>550:
     e=min(ls,key=lambda z:z[0])[1];ends[e['m'],e['hand'],e['pitch']]=(row,e)
    if rs and a.x<107:
     e=min(rs,key=lambda z:z[0])[1];starts[e['m']-1,e['hand'],e['pitch']]=(row,e)
 for key in ends.keys()&starts.keys():
  row,e=ends[key];other,f=starts[key]
  if f['start']==0 and e['start']!=None and e['start']+e['dur']==e['span']:
   row[3:]=[e['id'],f['id'],e['pitch'],'段越し']
   other[3:]=row[3:-1]+['段越し後半']
 return out

def compare(edge,lookup,notes):
 if edge[-1] not in ['連続','段越し']:return '対象外'
 a,b=map(lookup.get,edge[3:5])
 at=lambda e:(e['m']-1)*48+e['start']
 x,y=at(a),at(b)
 matched=[(t,l)for t,l,n,h,*_ in notes if n==a['pitch']and h==a['hand']]
 if any(t==y for t,l in matched):return '再打鍵あり'
 if any(t<=x and t+l>=y+b['dur']for t,l in matched):return '保持一致'
 return '保持要確認'

def run(pdf,app,out):
 b,meta=scan(pdf)
 for m,ns in b.items():
  analyze(ns,meta[m])
  for e in ns:e['span']=meta[m]['span']
 links=curves(pdf,b)
 lookup={e['id']:e for ns in b.values()for e in ns}
 notes=read_app(app)['notes'] if app else None
 def write(name,header,data):
  with (out/name).open('w',encoding='utf-8-sig',newline='')as f:
   w=csv.writer(f);w.writerow(header.split());w.writerows(data)
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 write('bars.csv','小節 拍子 長さ 連符 右手全体 左手全体 未定',[[m,'/'.join(map(str,z['meter'])),z['span'],str(z['tuplets']),*z['states'],sum(e['start']==None for e in b[m])]for m,z in meta.items()])
 checked=[r[:3]+['N'+z.replace('.','-') if z else '' for z in r[3:5]]+r[5:]+[compare(r,lookup,notes) if notes else '比較なし']for r in links]
 write('ties.csv','頁 左X 右X 始点ID 終点ID MIDI 曲線判定 アプリ',checked)
 data=[]
 for e in lookup.values():
  t=e['start'];m=e['m']
  test='比較なし'
  if t==None:test='装飾音・時刻保留' if e['small']else '未定'
  elif notes:
   x=(m-1)*48+t
   row=[(a,l)for a,l,n,h,*_ in notes if n==e['pitch'] and h==e['hand']and a<=x<a+l]
   test='開始と長さ一致' if (x,e['dur'])in row else '持続を含む' if any(a+l>=x+e['dur']for a,l in row)else '長さ確認' if row else '発音確認'
  data.append(['N'+e['id'].replace('.','-'),m,e['page'],e['x'],e['y'],'左'if e['hand']else '右',e['pitch'],e['voice'],e['dur'],e['ratio'],t,e['source'],test])
 write('notes.csv','ID 小節 頁 X Y 手 MIDI 声部候補 音価 連符比 今回開始 根拠 比較',data)
 write('review.csv','ID 小節 頁 X Y 手 MIDI 声部候補 音価 連符比 今回開始 根拠 比較',[r for r in data if '確認'in r[-1]or '推定'in r[-2]or '候補'in r[-2] or '逆算'in r[-2] or r[10]==None])
 write('differences.csv','ID 小節 頁 X Y 手 MIDI 声部候補 音価 連符比 今回開始 根拠 比較',sorted([r for r in data if '確認'in r[-1]],key=lambda r:r[-1]!='発音確認'))
 summary={'符頭数':len(data),'今回未定':sum(r[10]==None for r in data),'根拠':Counter(r[-2]for r in data),'比較':Counter(r[-1]for r in data),'曲線':Counter(r[-2]for r in checked),'タイ比較':Counter(r[-1]for r in checked)}
 (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
 print(summary);return summary
if __name__=='__main__':
 if len(sys.argv)>1:run(sys.argv[1],sys.argv[3]if len(sys.argv)>3 else None,sys.argv[2])
 else:
  from tkinter import Tk,filedialog as fd,messagebox as mb
  import datetime
  root=Tk();root.withdraw()
  pdf=fd.askopenfilename(title='藍二乗の原譜PDFを選択',filetypes=[('PDF','*.pdf')])
  if not pdf:sys.exit()
  app=fd.askopenfilename(title='比較するMX61 StudioのHTML（省略はキャンセル）',filetypes=[('HTML','*.html')])
  folder=fd.askdirectory(title='結果の保存先')
  if not folder:sys.exit()
  dest=Path(folder)/datetime.datetime.now().strftime('AiNijo_%Y%m%d_%H%M%S')
  try:run(pdf,app,dest);mb.showinfo('解析終了',str(dest))
  except Exception as err:mb.showerror('処理失敗',str(err))
