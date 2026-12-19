"""Native 3840 by 2160 data panels for the technical replay."""
import argparse
import subprocess

from PIL import Image,ImageDraw
import numpy as np

from .catalogue import BG,SOFT,RULE,PNG,DETAIL,verify as check_designs
from .evidence import load
from .finish import VIDEO_FORMAT,validate
from .ramp_guide import LABEL
from .study import OUT,NAMES,FPS,SECTIONS,holds,build,force_result,smooth
from .titles import Titles,WHITE,SEA,GREY,GOLD

W=3840
H=2160
BANDS={'design':16,'hold':22,'limits':8}
INK=(14,34,45)
FADE=(122,161,178)
RUST=(255,136,95)
LINE=(41,67,81)
KEYS=[SEA,(142,200,255),GOLD,(224,185,255)]
STATE={'no_onset':'未触发损伤','damage':'已触发软化','loss':'局部破坏','tear':'单侧撕穿','split':'路径中断'}


def mix(a,b,r):
    return tuple(int(round(x+r*(y-x))) for x,y in zip(a,b))


class Panels(Titles):
    def __init__(self):
        self.w,self.h,self.s=W,H,1.
        self.table=holds()
        self.groups=build()['levels']
        self.summary=force_result()
        check_designs()
        self.products=Image.open(PNG).convert('RGB')
        self.designs=load(DETAIL)['designs']
        assert tuple(q['name'] for q in self.designs)==NAMES
        assert {k:s for k,_,s,_ in SECTIONS if k in BANDS}==BANDS
        point=self.table[17*FPS]
        x=[point[n+'_kN'] for n in NAMES]
        assert max(x)/min(x)>7. and min(x)>7 and max(x)<55
        u=self.groups[15000]
        assert all(0<u[n]['tear']<8 and u[n]['split'] is None for n in NAMES)

    def begin(self,pic=None):
        self.pic=Image.new('RGB',(W,H),BG) if pic is None else pic.copy()
        self.draw=ImageDraw.Draw(self.pic)

    def label(self,x,y,text,size=60,color=WHITE,bold=False,last=False):
        self.text(x,y,text,size,'bold' if bold else 'body',color,1.,'rm' if last else 'lm')

    def number(self,x,y,value,size=72,color=WHITE,last=True):
        self.text(x,y,value,size,'digits',color,1.,'rm' if last else 'lm')

    def design(self,i):
        self.begin(self.products)
        t=i/FPS
        # The component drawings remain fixed in the same projection. Only
        # the reader's place in the source table changes.
        cues=[(0.,3.12,'推杆孔处，四家都选了 52 mm 高、12 mm 厚的 S 级钢臂。',None),
              (3.12,6.52,'Qwen 的枢轴孔处更窄，DeepSeek 的吊耳最薄。',0),
              (6.52,9.76,'DeepSeek 两根销轴都用 Q 级。Kimi 只在推杆销上选了 Q 级。',1),
              (9.76,12.23,'看踏面位移。正踩 500 N 时，四家都不到 0.2 mm。',2),
              (12.23,13.92,'加到 1500 N，比较同一加载点的位移。',3),
              (13.92,16.,'2000 N 下四家都不到 1 mm。现在把脚力提高到 14 kN。',4)]
        a,b,words,k=next(item for item in cues if item[0]<=t<item[1])
        self.bar(110,313,2450,137,BG)
        self.label(149,373,words,51,GREY)
        strength=smooth(min((t-a+.09)/.28,(b-t+.1)/.22))
        accent=mix(RULE,SEA,strength)
        for j,d in enumerate(self.designs):
            x=148+j*897
            v=smooth((t-j*.12+.1)/.57)
            self.bar(x,488,855*v,6,SEA)
            if k is None:continue
            if k==0:
                if j not in (1,2):continue
                y=753+(j-1)*148
                self.bar(x+816,y-23,7,119,accent)
            elif k==1:
                for z,key in enumerate(('pivot','output')):
                    if d['design'][key][0]=='Q':self.bar(x+816,1030+148*z,7,119,accent)
            else:
                y=1580+123*(k-2)
                self.bar(x+17,y-35,8,70,accent)
                for m,r in enumerate(d['readings']):
                    if m==k-2:
                        cap=d['readings'][m]['shoe_mm']*1000
                        assert cap<1000
                        self.bar(x+50,y+47,754,4,RULE)
                        self.bar(x+50,y+45,cap*.754,7,accent)
        self.bar(148,2124,3545,3,LINE)
        self.bar(148,2122,3545*(i+1)/(BANDS['design']*FPS),6,SEA)
        return self.pic

    def hold(self,i):
        self.begin()
        t=i/FPS
        row=self.table[i]
        cap=row['force_N']
        first=cap==14000
        color=SEA if first else GOLD
        clock=row['hold_ms']
        self.label(145,117,'保持脚力    /    正踩　·　中网格',50,color,True)
        self.label(2890,118,'到达设定力后',46,GREY,False,True)
        self.number(3691,115,f'{clock:.2f} ms',82,WHITE)
        if first:
            msg=('保持 14 kN，踏面还在移动' if t<5.7 else '保持了 60 ms，四套均未单侧撕穿')
            line='脚力停止增加。图中每一条线都是推杆支座的反力。'
        elif t<11.1:
            msg='换一套试样，脚力保持在 15 kN'
            line='重新从零开始。脚力升到 15 kN 后开始计时，横轴放大到约 10 ms。'
        elif t<15.75:
            msg='脚力没变，推杆反力开始下降'
            line='竖线标出各自的销孔单侧撕穿时刻，越过该时刻才显示。'
        elif t<18.55:
            ratio=row['deepseek_kN']/row['qwen_kN']
            assert abs(clock-7.10)<1.e-7 and row['deepseek_state']=='loss' and row['qwen_state']=='tear'
            msg=f'DeepSeek 的推杆反力是 Qwen 的 {ratio:.2f} 倍'
            line='只看保持到 7.10 ms 的这一刻。DeepSeek 已局部破坏，孔边仍未单侧撕穿。'
        elif t<20:
            msg='四个工位先后到达行程上限'
            line='已到 160 mm 的工位保留末次读数。各条曲线只画到自己的最后完整批次。'
        else:
            msg='四套都单侧撕穿了，整条踏板臂仍连接'
            line='接下来改为控制压头行程。四套走相同的距离，脚下阻力各自变化。'
        self.label(143,263,msg,94,WHITE,True)
        self.label(148,396,line,52,GREY)
        self.bar(147,487,3544,3,RULE)
        xmax=60 if first else 10.05
        x0,x1=734,2194
        span=x1-x0
        self.number(148,588,str(cap//1000)+' kN',80,color,False)
        self.label(x0,586,'推杆反力随时间变化',49,GREY,True)
        self.label(x1,586,'0 至 65 kN',42,SOFT,False,True)
        self.label(2650,586,'反力  kN',48,GREY,True,True)
        self.label(3134,586,'位移  mm',48,GREY,True,True)
        self.label(3676,586,'材料状态',48,GREY,True,True)
        def px(v):return x0+span*v/xmax
        xticks=list(range(0,61,10)) if first else list(range(0,11,2))
        xnow=px(clock)
        for z,name in enumerate(NAMES):
            y=809+z*283
            self.bar(147,y+143,3544,2,LINE)
            c=KEYS[z]
            self.bar(149,y-51,11,102,c)
            self.label(205,y-21,LABEL[name],72,WHITE,True)
            done=row[name+'_finished']
            detail='已到行程' if not first and done else ('观察结束' if done else '保持中')
            self.label(209,y+68,detail,42,SOFT)
            r=self.groups[cap][name]
            def py(v):return y+103-v/65*209
            for v in (0,30,60):self.bar(x0,py(v),span,2,LINE)
            for a in xticks:self.bar(px(a),y-106,2,209,LINE)
            points=[(max(x0,px(u)),py(f)) for u,f in r['fork'] if u<=row[name+'_ms']+1.e-8]
            if len(points)>1:self.draw.line(points,fill=c,width=9,joint='curve')
            x,y1=points[-1]
            if not done:self.bar(xnow-2,y-106,4,209,FADE)
            if r['tear'] is not None and r['tear']<=clock:
                q=px(r['tear'])
                self.bar(q-3,y-106,6,209,RUST)
                self.draw.polygon([(q-14,y-107),(q+14,y-107),(q,y-87)],fill=RUST)
            self.draw.ellipse((x-17,y1-17,x+17,y1+17),fill=c,outline=BG,width=4)
            self.number(2650,y-9,f"{row[name+'_kN']:.2f}",92,c)
            self.number(3134,y-9,f"{row[name+'_mm']:.2f}",85,WHITE)
            state=row[name+'_state']
            self.label(3676,y-10,STATE[state],62,RUST if state in ('tear','loss') else GREY,True,True)
        for v in xticks:self.number(px(v)+23,1877,str(v),47,SOFT)
        self.label(x1+180,1876,'ms',46,SOFT,False,True)
        self.label(146,1994,'反力取最近四个完整批次的平均值，时间窗约 0.96 ms。踏面位移按记录插值。',44,GREY)
        self.label(146,2081,'虚拟试验    /    断裂参数未经实测标定，推杆反力不能直接换算成制动距离。',41,SOFT)
        self.label(3690,2079,'变速回放    /    合成音效',39,SOFT,False,True)
        return self.pic

    def limits(self,i):
        self.begin()
        t=i/FPS
        self.label(149,142,'这次试验能回答什么',57,SEA,True)
        self.label(148,354,'销孔撕穿了，整条踏板臂断了吗？',112,WHITE,True)
        self.label(152,530,'持续加力    /    正踩　·　中网格　·　每毫秒增加 200 N',53,GREY)
        self.bar(150,684,3540,3,RULE)
        for j,key in enumerate(NAMES):
            x=151+j*901
            z=smooth((t-.12*j+.04)/.56)
            self.bar(x,680,776*z,8,KEYS[j])
            self.label(x,836,LABEL[key],73,WHITE,True)
            self.label(x,998,'销孔单侧撕穿',55,GREY)
            self.number(x,1167,f'{self.summary[j]/1000:.2f} kN',117,mix(INK,GOLD,z),False)
            self.label(x,1355,'整臂断开力未测到',56,WHITE,True)
        self.bar(150,1547,3540,3,RULE)
        self.label(148,1708,'孔边还连着一侧，也可能已失去大部分传力能力。',74,WHITE,True)
        self.label(150,1867,'换网格或加力速度，结果会变。没有实物标定，无法给出实车踩断力。',56,SOFT)
        self.label(150,2034,'项目记录    /    github.com/tealigantal/ai-bracket-2000n',45,SEA)
        self.label(3688,2034,'四套虚拟总成    ·    数值试验',45,GREY,False,True)
        return self.pic


def render(key,board):
    n=BANDS[key]*FPS
    tmp=OUT/(key+'-4k.tmp.mp4')
    cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-framerate',str(FPS),
         '-video_size','3840x2160','-pix_fmt','rgb24','-i','pipe:0','-filter_threads','2',
         '-vf',VIDEO_FORMAT,'-an','-c:v','libx264','-crf','13','-g','48','-preset','medium',
         '-threads','4','-movflags','+faststart',str(tmp)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
        for i in range(n):
            if i%120==0:print(key,i,flush=True)
            p.stdin.write(getattr(board,key)(i).tobytes())
        p.stdin.close()
        if p.wait():raise RuntimeError('encode '+key)
    validate(tmp,frames=n,sound=False)
    tmp.replace(OUT/(key+'-4k.mp4'))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--preview',action='store_true')
    ap.add_argument('--sections',nargs='+',choices=tuple(BANDS),default=list(BANDS))
    a=ap.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    board=Panels()
    for key in a.sections:
        if a.preview:
            when={'design':[1,5,8,10,13,15],'hold':[0,6,9,12,14,17,19,21],'limits':[2]}
            for t in when[key]:
                pic=getattr(board,key)(t*FPS)
                pic.resize((1280,720),Image.Resampling.LANCZOS).save(OUT/(key+'-'+str(t)+'.png'))
        else:render(key,board)
