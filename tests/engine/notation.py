'''Font-aware symbol inventory; no timing guesses. Unknown glyphs retained.'''
import fitz, csv, json, sys, re
from pathlib import Path
from collections import Counter
from fractions import Fraction
from timeline import symbols
SM={0xe000:'brace',0xe050:'clef.G',0xe062:'clef.F',0xe0a2:'head.whole',0xe0a3:'head.half',0xe0a4:'head.black',0xe1e7:'dot',0xe260:'accidental.flat',0xe261:'accidental.natural',0xe262:'accidental.sharp',0xe263:'accidental.double_sharp',0xe264:'accidental.double_flat',0xe650:'pedal.down',0xe655:'pedal.up',0xe08a:'meter.common',0xe08b:'meter.cut'}
for i in range(10):SM[0xe080+i]='meter.digit.'+str(i)
for i in range(7):SM[0xe4e3+i]='rest.'+str(Fraction(4,2**i))
for i in range(12):SM[0xe240+i]='flag.'+str(i//2+1)+('.down' if i%2 else '.up')
for i in range(6):SM[0xe4a0+i]=['articulation.accent.up','articulation.accent.down','articulation.staccato.up','articulation.staccato.down','articulation.tenuto.up','articulation.tenuto.down'][i]
for i in range(10):SM[0xe520+i]='dynamic.glyph.'+str(i)
OLD={0xe12b:'head.whole',0xe12c:'head.half',0xe12d:'head.black',0xe19e:'clef.G',0xe19c:'clef.F',0xe100:'rest.4',0xe101:'rest.2',0xe107:'rest.1',0xe109:'rest.1/2',0xe10a:'rest.1/4'}
# Old fonts also use selected modern glyphs; do not assume all PUA codes agree.
OLD.update({k:v for k,v in SM.items() if 0xe4a0<=k<=0xe4a5 or 0xe520<=k<=0xe529 or k in (0xe650,0xe655)})
# Visually checked against embedded glyphs in the three legacy scores.
OLD.update({0xe10e:'accidental.sharp',0xe114:'accidental.flat',0xe113:'accidental.natural',0xe127:'dot',0xe190:'flag.1.up',0xe194:'flag.1.down',0xe191:'flag.2.up',0xe197:'flag.2.down',0xe17e:'arpeggio.segment',0xe17f:'arpeggio.segment',0xe181:'arpeggio.down_end',0xe158:'fermata.up'})
def classify(n,old=False):
 if n.startswith('0x'):
  k=int(n,16)
  if 0xe000<=k<=0xf8ff:return (OLD if old else SM).get(k,'unknown')
  if chr(k).isdigit():return 'text.digit_candidate'
  return None
 if not n:return None
 if n.startswith('rests.') and n[6:].isdigit():return 'rest.'+str(Fraction(4,2**int(n[6:])))
 if n.startswith('noteheads.'):return {'noteheads.s0':'head.whole','noteheads.s1':'head.half','noteheads.s2':'head.black'}.get(n,'unknown')
 if n.startswith('flags.') and n[-1].isdigit():return 'flag.'+str(int(n[-1])-2)+('.up' if '.u' in n else '.down')
 if n=='dots.dot':return 'dot'
 if n=='timesig.C44':return 'meter.common'
 if n.startswith(('clefs.','accidentals.','scripts.')):return n
 return 'unknown'
def run(path):
 rows=[]; curves=[]; counts=Counter()
 with fitz.open(path) as doc:
  legacy=any('Emmentaler' in f[3] for p in doc for f in p.get_fonts())
  old=any(c==0xe12d for p in doc for s in p.get_texttrace() for c,*_ in s['chars']) if not legacy else False
  for p in doc:
   for n,x,y in symbols(p,legacy):
    kind=classify(n,old)
    if kind is None:continue
    rows.append(dict(page=p.number+1,x=x,y=y,code=n,kind=kind,status='unresolved' if kind=='unknown' or kind=='text.digit_candidate' else 'dictionary_candidate'));counts[kind]+=1
   for d in p.get_drawings():
    r=d['rect']; cs=[i for i in d['items'] if i[0]=='c']
    if cs and r.width>3 and r.width>2*r.height and r.height<15:
     curves.append(dict(page=p.number+1,x0=r.x0,y0=r.y0,x1=r.x1,y1=r.y1,beziers=len(cs),status='tie_or_slur_candidate'))
 return rows,curves,dict(counts)
def write(path,rows):
 if rows:
  with path.open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':
 out=Path('notation_results');out.mkdir(exist_ok=True);summary=[]
 for path in sys.argv[1:]:
  rows,curves,c=run(path);name=Path(path).stem;write(out/(name+'_symbols.csv'),rows);write(out/(name+'_curves.csv'),curves)
  s=dict(file=name,dictionary_candidates=sum(r['status']=='dictionary_candidate' for r in rows),unknown=c.get('unknown',0),digit_candidates=c.get('text.digit_candidate',0),curve_candidates=len(curves),counts=c);summary.append(s);print(name,s['dictionary_candidates'],s['unknown'],s['digit_candidates'],len(curves))
 (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
