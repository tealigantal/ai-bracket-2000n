"""Frame-accurate explanatory graphics. Generates transparent overlays only."""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .tracking import NAMES, FPS, COUNT, stroke

PROJECT=Path('results/fracture/extended')
CACHE=Path('work/cinema')
WHITE=(249,252,253)
GREY=(203,221,229)
SEA=(103,241,208)
GOLD=(255,183,82)
HERO=NAMES[0]
LABELS=['豆包','Qwen','DeepSeek','Kimi']
UNITS=1.e-3


def fade(a,b,t,d=.23):
    f=max(0.,min(1.,(t-a)/d,(b-t)/d))
    return f*f*(3-2*f)


@lru_cache(maxsize=32)
def font(kind,size):
    fonts={'body':'msyh.ttc','bold':'msyhbd.ttc','latin':'bahnschrift.ttf','digits':'consolab.ttf'}
    path=Path('C:/Windows/Fonts')/fonts[kind]
    if not path.exists():
        for choice in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                       '/System/Library/Fonts/PingFang.ttc'):
            if Path(choice).exists():path=Path(choice);break
    return ImageFont.truetype(str(path),size)


def records():
    rows=json.loads((PROJECT/'summary.json').read_text(encoding='utf8'))
    return {r['name']:r for r in rows if r['case']==r['name']+'-centre-main'}


def cues(rows):
    hero=rows[HERO]
    peak=hero['peak']['foot_N']*UNITS
    first=hero['first_loss']['last_intact_sample']['foot_N']*UNITS
    side=hero['paths']['negative_z']['last_intact_sample']['foot_N']*UNITS
    return [
        (.12,4.16,'四家 AI 设计的刹车踏板，能踩断吗？','相同的装车接口和受力位置，四份方案独立计算。'),
        (4.52,8.45,'从踏面正中加压','镜头跟随豆包方案。橙色区域宽 30 mm，高 20 mm。'),
        (8.84,12.7,'沿踏板臂，找到推杆销','橙色销轴连接输出端。靠近镜头一侧的夹具省略显示。'),
        (13.02,16.24,'销孔周围的金属逐渐变形','压头持续推进，脚下阻力接近破坏前的峰值。'),
        (16.50,18.50,f'{peak:.2f} kN　脚下阻力达到峰值','这个峰值出现在首次局部破坏之前。'),
        (18.61,20.37,'孔边出现局部破坏',f'首个单元失效前，脚下阻力约 {first:.2f} kN。'),
        (20.52,23.37,'销孔一侧撕穿',f'撕穿前约 {side:.2f} kN，另一侧仍有金属相连。'),
        (23.53,25.64,'超过原定的 160 mm 行程','继续推进只为观察模型中的分离过程。'),
        (25.79,30.41,'推杆销已脱开','推杆几乎不再受力，踏板臂仍连成一件。'),
    ]


def validate(rows):
    reference=rows[HERO]
    evidence=json.loads((PROJECT/'clearance.json').read_text(encoding='utf8'))
    hit=next(d for d in evidence if d['case']==HERO+'-centre-main')['certificates'][0]
    titles=cues(rows)
    assert stroke(titles[4][0])+1.e-6>=reference['peak']['head_mm']
    assert stroke(titles[5][0])>=reference['first_loss']['trigger_head_mm']
    assert stroke(titles[6][0])>=reference['paths']['negative_z']['trigger_head_mm']
    assert stroke(titles[7][0])>=160 and stroke(titles[8][0])>=hit['head_mm']
    assert all(r['paths']['negative_z'] and not (r['paths']['arm_span'] or r['paths']['shoe_free'])
               for r in rows.values())
    assert len(evidence)==4 and all(q['certified_to_end'] for q in evidence)
    fine=json.loads((PROJECT.parent/'ring'/'summary.json').read_text(encoding='utf8'))
    counter=next(r for r in fine if r['case']=='deepseek-centre-fine')
    assert counter['status']=='travel_limit' and counter['grid']==3
    assert not counter['first_loss'] and counter['end_head_mm']==160.
    motion=np.array([stroke(i/FPS) for i in range(COUNT)])
    assert np.min(np.diff(motion))>=-1.e-10 and motion[0]==0 and abs(motion[-1]-300.2)<.01
    assert all(a[1]<b[0] for a,b in zip(titles,titles[1:]))


class Titles:
    def __init__(self,width):
        self.w=width
        self.h=width*9//16
        self.s=width/3840
        self.rows=records()
        validate(self.rows)
        self.cues=cues(self.rows)
        with np.load(CACHE/(HERO+'.npz')) as source:
            self.x=np.arange(1,len(source['foot'])+1)/10
            self.f=source['foot']*UNITS

    def px(self,n):
        return int(round(n*self.s))

    def text(self,x,y,value,size=56,kind='body',col=WHITE,alpha=1.,anchor='lm'):
        p=self.px
        opacity=round(alpha*255)
        if not opacity:return
        f=font(kind,max(7,p(size)))
        box=self.draw.textbbox((p(x),p(y)),value,font=f,anchor=anchor)
        if box[0]<0 or box[2]>self.w or box[1]<0 or box[3]>self.h:raise ValueError((value,box))
        self.draw.text((p(x),p(y)),value,font=f,anchor=anchor,fill=(*col,opacity),
                       stroke_width=max(1,p(1.5)),stroke_fill=(4,11,16,round(opacity*.34)))

    def bar(self,x,y,w,h,col,alpha=1):
        p=self.px
        self.draw.rectangle((p(x),p(y),p(x+w),p(y+h)),fill=(*col,round(alpha*255)))

    def __call__(self,index):
        t=index/FPS
        x=stroke(t)
        final=fade(30.72,36.25,t,.39)
        W,H=self.w,self.h
        base=Image.new('RGBA',(W,H),(3,12,19,0))
        bottom=max(final,max(fade(a,b,t) for a,b,_,_ in self.cues))
        y=np.linspace(0,1,H)
        shade=np.clip(1-y/.173,0,1)**1.6*.69+np.clip((y-.635)/.365,0,1)**1.55*(.54+.40*bottom)
        if final:shade=np.maximum(shade,np.clip((y-.47)/.50,0,1)**1.3*.92*final)
        mask=Image.fromarray(np.rint(shade*255).astype(np.uint8).reshape(-1,1))
        base.putalpha(mask.resize((W,H)))
        ink=Image.new('RGBA',(W,H),(0,0,0,0))
        self.draw=ImageDraw.Draw(ink)
        extra=x>160.001
        accent=GOLD if extra else SEA
        self.bar(143,102,13,42,accent)
        tag='行程控制  /  正踩  ·  中网格' if not extra else '延长行程  /  仅作模型观察'
        self.text(187,121,tag,43,'bold')
        if 4.2<t<30.72:
            strength=fade(4.2,30.72,t,.25)
            self.text(3705,122,'豆包    /    01',49,'bold',WHITE,strength,'rm')
        else:self.text(3705,122,'PEDAL   /   04',49,'latin',GREY,1.,'rm')
        if 6.7<t<30.7:
            v=fade(6.7,30.7,t,.3)
            foot=float(np.interp(x,np.r_[0.,self.x],np.r_[0.,self.f]))
            self.text(2800,119,'脚力',38,'body',GREY,v)
            self.text(3254,119,f'{foot:.2f} kN',60,'digits',WHITE,v,'rm')
            self.bar(3333,97,3,49,GREY,v*.68)
            self.text(3690,1777,'压头行程',38,'body',GREY,v,'rm')
            self.text(3690,1863,f'{x:.1f} mm',69,'digits',WHITE,v,'rm')
            self.bar(3220,1934,470,5,GREY,.44*v)
            self.bar(3220,1932,470*x/300.2,9,accent,v)
            self.bar(3220+470*160/300.2,1920,4,30,WHITE,.96*v)
        for a,b,title,subtitle in self.cues:
            f=fade(a,b,t,.19 if b-a<2.6 else .31)
            if f<=0:continue
            shift=35*(1-f)
            self.bar(152,1744+shift,98,8,accent,f)
            self.text(149,1836+shift,title,92,'bold',WHITE,f)
            self.text(153,1952+shift,subtitle,50,'body',GREY,f)
        if final:
            self.text(150,1443,'中网格下，四家都撕穿一侧，踏板臂仍然相连',81,'bold',WHITE,final)
            self.text(157,1542,'整圈分力模型  ·  正踩   /   首次局部破坏前的最大脚力',48,'body',SEA,final)
            for j,key in enumerate(NAMES):
                px=155+899*j
                f=fade(30.74+j*.12,36.35,t,.37)
                self.bar(px,1648,785,4,WHITE,.44*f)
                self.text(px,1743,LABELS[j],58,'bold',WHITE,f)
                self.text(px,1874,f"{self.rows[key]['peak']['foot_N']*UNITS:.2f} kN",102,'digits',WHITE,f)
        note='虚拟试验　/　本组接触计算存在局部穿透，不能推断实车断裂力。'
        if t>=30.77:
            note='换用细网格后，DeepSeek 到 160 mm 未见局部破坏。以上峰值均不能当作实车断裂力。'
        self.text(151,2062,note,43 if t>=30.77 else 38,'body',GREY,.98)
        self.text(3690,2062,'形变帧间插值    /    合成音效',38,'body',GREY,.94,'rm')
        return Image.alpha_composite(base,ink)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--width',type=int,default=3840)
    arg.add_argument('--frames',nargs='+',type=int)
    arg.add_argument('--folder',type=Path,default=CACHE/'captions')
    arg.add_argument('--stream',action='store_true')
    opt=arg.parse_args()
    titles=Titles(opt.width)
    if not opt.stream:opt.folder.mkdir(exist_ok=True,parents=True)
    for frame in opt.frames or range(COUNT):
        pic=titles(frame)
        if opt.stream:sys.stdout.buffer.write(pic.tobytes())
        else:pic.save(opt.folder/f'{frame:04}.png',compress_level=1)
