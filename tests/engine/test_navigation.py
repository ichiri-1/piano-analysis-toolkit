"""Original vector PDF fixtures with explicit, independent expected order."""
from pathlib import Path
import tempfile
import os
import fitz
from navigation import expand,scan,measure_layout
from timeline import symbols

def fixture(path, variant='ending', note_font=None):
    doc=fitz.open();p=doc.new_page(width=400,height=230)
    for y in (70,125):
        sh=p.new_shape()
        for i in range(5):sh.draw_line((30,y+5*i),(350,y+5*i))
        sh.finish(width=.25,color=(0,0,0),closePath=False);sh.commit()
    def bar(x,w=.45):p.draw_line((x,70),(x,145),width=w)
    def pair(x,kind,one=False):
        if kind=='start':bar(x-3,2);bar(x,.45);dot=x+5
        else:bar(x-3,.45);bar(x,2);dot=x-8
        for y in ((70,) if one else (70,125)):
            for k in (1.5,2.5):p.draw_circle((dot,y+5*k),.8,color=None,fill=(0,0,0))
    for x in (110,190,270,350):
        if x==270 and variant=='glyph_repeat':continue
        if x==270 and variant in ('ending','one_staff','implicit'):pair(x,'end',variant=='one_staff')
        elif x==190 and variant=='double_repeat':
            # Shared thick stroke, thin stroke on both sides, dots on both sides.
            bar(x-3);bar(x,2);bar(x+3)
            for y in (70,125):
                for k in (1.5,2.5):
                    for xx in (x-8,x+8):p.draw_circle((xx,y+5*k),.8,color=None,fill=(0,0,0))
        elif x==350 and variant=='double_repeat':pair(x,'end')
        elif x==110 and variant=='nested':pair(x,'start')
        elif x==190 and variant=='nested':pair(x,'end')
        elif x==270 and variant=='nested':pair(x,'end')
        else:bar(x)
    if variant in ('ending','one_staff','nested','double_repeat'):pair(34,'start')
    if variant=='ending':
        for x1,x2,label in [(190,270,'1.'),(270,350,'2.')]:
            p.draw_line((x1,48),(x2,48),width=.4)
            p.draw_line((x1,48),(x1,55),width=.4)
            p.draw_line((x2,48),(x2,55),width=.4)
            p.insert_text((x1+4,55),label,fontsize=6)
    if variant=='ordinary_dots':
        for y in (70,125):
            for k in (1.5,2.5):p.draw_circle((265,y+5*k),.8,color=None,fill=(0,0,0))
    if variant=='ordinary_double':
        bar(266,2)
    if variant=='unclosed':pair(34,'start')
    if note_font:
        p.insert_font(fontname="MusicFixture",fontfile=note_font)
        for y,clef in [(80,0xe050),(135,0xe062)]:
            p.insert_text((45,y),chr(clef),fontname="MusicFixture",fontsize=18)
            if variant=='glyph_repeat':
                p.insert_text((34,y),chr(0xe040),fontname="MusicFixture",fontsize=18)
                p.insert_text((270,y),chr(0xe041),fontname="MusicFixture",fontsize=18)
            for x in (82,150,230,315):
                p.insert_text((x,y),chr(0xe0a2),fontname="MusicFixture",fontsize=18)
    doc.save(path);doc.close()

def cross_system_fixture(path,missing=False):
    doc=fitz.open()
    for pg in range(2):
        p=doc.new_page(width=400,height=230)
        for y in (70,125):
            sh=p.new_shape()
            for i in range(5):sh.draw_line((30,y+5*i),(350,y+5*i))
            sh.finish(width=.25,color=(0,0,0),closePath=False);sh.commit()
        def bar(x,w=.45):p.draw_line((x,70),(x,145),width=w)
        def dots(x):
            for y in (70,125):
                for k in (1.5,2.5):p.draw_circle((x,y+5*k),.8,color=None,fill=(0,0,0))
        bar(350)
        if pg==0:
            bar(31,2);bar(34);dots(39);bar(190)
            p.draw_line((190,48),(350,48),width=.4)
            p.draw_line((190,48),(190,55),width=.4)
            p.insert_text((194,55),'1.',fontsize=6)
        else:
            bar(187);bar(190,2);dots(182)
            if not missing:
                p.draw_line((30,48),(190,48),width=.4)
                p.draw_line((190,48),(190,54),width=.4)
            p.draw_line((190,39),(350,39),width=.4)
            p.draw_line((190,39),(190,46),width=.4)
            p.draw_line((350,39),(350,46),width=.4)
            p.insert_text((194,46),'2.',fontsize=6)
    doc.save(path);doc.close()

def test():
    cases=[
        (4,{2},{3:2},{},[1,2,3,2,3,4]),
        (4,set(),{2:2},{},[1,2,1,2,3,4]),
        (5,{1},{3:2},{3:{1},4:{2}},[1,2,3,1,2,4,5]),
        (5,{1,2},{3:2,4:2},{},[1,2,3,2,3,4,1,2,3,2,3,4,5]),
        (6,{1},{4:2},{3:{1},4:{1},5:{2},6:{2}},[1,2,3,4,1,2,5,6]),
        (6,{1},{3:3},{3:{1,2},4:{3}},[1,2,3,1,2,3,1,2,4,5,6]),
        (6,{1,4},{2:2,5:2},{},[1,2,1,2,3,4,5,4,5,6]),
    ]
    for n,a,b,c,expected in cases:assert expand(n,a,b,c)==expected
    for a,b,c in [({2},{},{}),(set(),{}, {2:{1}}),({1},{3:2},{3:{3}}),({1,2},{3:2},{})]:
        try:expand(4,a,b,c)
        except ValueError:pass
        else:raise AssertionError('should reject ambiguous structure')
    with tempfile.TemporaryDirectory() as folder:
        expectations={'ending':[1,2,3,1,2,4],'implicit':[1,2,3,1,2,3,4],
                      'nested':[1,2,2,3,1,2,2,3,4],
                      'double_repeat':[1,2,1,2,3,4,3,4],'ordinary_dots':[1,2,3,4],'ordinary_double':[1,2,3,4],
                      'one_staff':None,'unclosed':None}
        for variant,expected in expectations.items():
            path=str(Path(folder)/(variant+'.pdf'));fixture(path,variant)
            bars=measure_layout(path,symbols)
            out=scan(path,bars,symbols)
            print(variant,out,flush=True)
            assert len(bars)==4,(variant,bars)
            assert out['playback_order']==expected,(variant,out)
        for missing in (False,True):
            path=str(Path(folder)/('cross_system_%s.pdf'%missing))
            cross_system_fixture(path,missing)
            bars=measure_layout(path,symbols);out=scan(path,bars,symbols)
            expected=None if missing else [1,2,3,1,4]
            assert len(bars)==4 and out['playback_order']==expected,out
            print('cross-page continuation', 'missing' if missing else 'valid',out['status'])
        # Complete timeline pipeline with actual embedded music-glyph font.
        # cmap aliasing only supplies the synthetic fixture's glyph encoding.
        from fontTools.ttLib import TTFont
        font=TTFont(os.environ.get('NOTO_MUSIC_FONT','/usr/share/fonts/truetype/noto/NotoMusic-Regular.ttf'))
        cmap=dict(font.getBestCmap())
        for t in font['cmap'].tables:
            if t.isUnicode():
                for a,b in [(0xe0a2,0x1d15d),(0xe050,0x1d11e),(0xe062,0x1d122),(0xe040,0x1d106),(0xe041,0x1d107)]:
                    t.cmap[a]=cmap[b];t.cmap.pop(b,None)
        fp=str(Path(folder)/'fixture.ttf');font.save(fp)
        path=str(Path(folder)/'full_pipeline.pdf');fixture(path,'ending',fp)
        import timeline
        notes,bars=timeline.run(path)
        assert len(notes)==8 and len(bars)==8,(len(notes),len(bars))
        assert all(n['corrected_duration']=='4' and n['onset']=='0' for n in notes),notes
        assert timeline.run.navigation['playback_order']==[1,2,3,1,2,4],timeline.run.navigation
        assert [x['start_quarters'] for x in timeline.run.navigation['playback_measure_timeline']]==['0','4','8','12','16','20']
        print('complete pipeline: 8 heads, 4 physical measures, 6 played measures')
        path=str(Path(folder)/'glyph_pipeline.pdf');fixture(path,'glyph_repeat',fp)
        notes,bars=timeline.run(path)
        assert len(notes)==8 and len(bars)==8,(len(notes),len(bars))
        assert timeline.run.navigation['playback_order']==[1,2,3,1,2,3,4],timeline.run.navigation
        assert all(m['evidence']=='SMuFL_repeat_bar_glyph' for m in timeline.run.navigation['markers'])
        print('complete pipeline: embedded repeat-bar glyphs recognized')
    print('23 checks passed (7 expansion + 4 rejection + 10 vector PDF fixtures + 2 complete pipeline)')
if __name__=='__main__':test()
