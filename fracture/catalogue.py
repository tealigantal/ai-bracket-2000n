"""Side-by-side assembly and low-force comparison with a common orthographic scale."""
import argparse
from hashlib import sha256

from PIL import Image,ImageDraw

from .catalogue_render import NAMES,OUT,SPAN,signature
from .evidence import RESULT,load,dump
from .film import stream
from .ramp_guide import LABEL
from .titles import Titles,WHITE,SEA,GREY

PNG=RESULT/'film'/'designs.png'
DETAIL=PNG.with_suffix('.json')
LEVELS=(500,1500,2000)
BG=(9,20,28)
PANEL=(17,37,49)
RULE=(52,81,97)
SOFT=(169,199,213)


def data():
    rows={r['name']:r for r in load(RESULT/'ramp'/'summary.json') if r['profile']=='rise'}
    out=[]
    for name in NAMES:
        file=RESULT.parent/name/'design.json'
        d=load(file)
        cfg=d['design']
        row=rows[name]
        b=d['bill']
        assert row['grid']==2 and row['offset_mm']==0 and row['rate_N_ms']==200
        assert cfg['arm'][:2]==['S',12] and cfg['arm'][3]==52 and cfg['output'][1]==14
        assert cfg['cheeks'][0]==cfg['pad'][0]=='S' and cfg['pad'][1]==8
        assert b['limit']==100 and 0<b['points']<=100
        readings=[r for r in row['levels'] if r['force_N'] in LEVELS]
        assert [r['force_N'] for r in readings]==list(LEVELS)
        assert all(r['stage']=='before_damage' for r in readings)
        digest=sha256(file.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        out.append(dict(name=name,entry=digest,design=cfg,grams=b['metal_g'],
                        points=b['points'],readings=readings))
    return out


class Catalogue(Titles):
    def __init__(self,source='stills'):
        self.w=3840
        self.h=2160
        self.s=1.
        self.rows=data()
        self.source=load(OUT/source/'proof.json')
        assert self.source['script']==signature() and self.source['span_mm']==SPAN
        assert self.source['projection']=='orthographic' and self.source['pose']=='initial'
        if source=='stills':
            assert self.source['pixels']==1920 and self.source['spp']==26
        base=Image.new('RGB',(self.w,self.h),BG)
        self.draw=ImageDraw.Draw(base)
        self.text(148,118,'四家原稿    /    同比例正投影',46,'bold',SEA)
        self.text(3693,118,'每套预算   100   点',49,'bold',GREY,1,'rm')
        self.text(144,250,'四家都选了 12 mm 厚的钢臂，差别在哪？',98,'bold')
        self.text(149,374,'推杆孔处的臂高都是 52 mm。看上端的吊耳、主轴和推杆销。',53,'body',GREY)
        self.text(3692,374,'灰色销轴   S 级　　　青色销轴   Q 级',49,'bold',SEA,1,'rm')
        for i,info in enumerate(self.rows):
            x=148+i*897
            self.bar(x,488,855,1418,PANEL)
            self.bar(x,488,855,6,RULE)
            self.text(x+47,589,f'{i+1:02}',55,'digits',SEA)
            self.text(x+159,586,LABEL[info['name']],75,'bold')
            self.text(x+809,594,f"{info['points']:.2f} 点",47,'bold',WHITE,1,'rm')
            self.bar(x+45,671,765,3,RULE)
            k=info['name']
            path=OUT/source/(k+'.png')
            assert stream(path)==self.source['image'][k]
            with Image.open(path) as im:
                assert im.mode=='RGBA' and im.size==(self.source['pixels'],)*2
                a,b,c,d=im.getbbox()
                assert a>0 and b>0 and c<im.width and d<im.height
                img=im.resize((830,830),Image.Resampling.LANCZOS)
                img=img.crop(img.getbbox())
                assert img.width<380 and img.height<807
                base.paste(img,(x+222-img.width//2,1081-img.height//2),img)
            design=info['design']
            for j,(label,value) in enumerate([
                ('枢轴孔处臂高',str(design['arm'][2])+' mm'),
                ('吊耳厚度',str(design['cheeks'][1])+' mm'),
                ('主轴等级与直径','%s   %d mm'%tuple(design['pivot'])),
                ('推杆销等级与直径','%s   %d mm'%tuple(design['output'])),
                ('金属质量',f"{info['grams']/1000:.3f} kg")]):
                y=753+148*j
                self.text(x+802,y,label,41,'body',SOFT,1,'rm')
                self.text(x+805,y+69,value,61,'digits',SEA if value.startswith('Q') else WHITE,1,'rm')
            self.bar(x+45,1497,765,3,RULE)
            for j,reading in enumerate(info['readings']):
                y=1580+j*123
                self.text(x+51,y,f"{reading['force_N']} N",59,'digits',GREY)
                self.text(x+802,y,f"{reading['shoe_mm']:.3f} mm",66,'digits',WHITE,1,'rm')
        self.text(148,2034,'正踩位移    /    中网格，平滑起步后每毫秒加力 200 N',48,'bold',GREY)
        self.text(3693,2034,'虚拟试验    /    计价点数与材料分级仅用于本题',43,'body',SOFT,1,'rm')
        self.base=base

    def still(self):
        return self.base.copy()


def save():
    view=Catalogue()
    view.still().save(PNG,compress_level=8)
    dump(DETAIL,dict(designs=view.rows,sources=view.source,asset=PNG.name,
                     bytes=PNG.stat().st_size,sha256=stream(PNG)))
    print(PNG,PNG.stat().st_size)


def verify():
    info=load(DETAIL)
    assert info['designs']==data()
    src=info['sources']
    assert src['script']==signature() and src['projection']=='orthographic'
    assert src['pose']=='initial' and src['pixels']==1920 and src['span_mm']==SPAN
    assert src['spp']==26 and set(src['image'])==set(NAMES)
    assert len(set(src['image'].values()))==len(NAMES)
    assert info['asset']==PNG.name and stream(PNG)==info['sha256'] and PNG.stat().st_size==info['bytes']
    with Image.open(PNG) as p:
        assert p.size==(3840,2160) and p.format=='PNG'
        p.verify()
    print('Verified design parameters and low-load readings for all four cases')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--write',action='store_true')
    g.add_argument('--trial',action='store_true')
    flags=p.parse_args()
    if flags.trial:
        Catalogue('proof').still().save(OUT/'preview.png')
    else:
        if flags.write:save()
        verify()
