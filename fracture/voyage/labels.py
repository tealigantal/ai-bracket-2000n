"""A lightweight overlay. All moving readings come from passage.csv."""
from PIL import Image,ImageDraw
import numpy as np

from fracture.titles import Titles,WHITE,SEA,GREY,GOLD,fade
if __package__:
    from .notes import NICK,FOCUS,CUES,bay,check_cues
    from .readings import FPS,COUNT,TABLE,NAMES,read
else:
    from notes import NICK,FOCUS,CUES,bay,check_cues
    from readings import FPS,COUNT,TABLE,NAMES,read

STATE={'loading':'压头推进','peak_reached':'失效前峰值已到','local_loss':'局部破坏',
       'one_side_open':'孔边单侧撕穿','separation_certified':'推杆销已脱开'}


class Labels(Titles):
    def __init__(self,width,path=TABLE):
        self.w=width
        self.h=width*9//16
        self.s=width/3840
        self.rows=read(path)
        check_cues(self.rows)
        yy=np.linspace(0,1,self.h)
        tone=.85*np.maximum((.166-yy)/.166,0)**.87+.93*np.maximum((yy-.625)/.375,0)**.86
        self.back=Image.new('RGBA',(self.w,self.h),(3,12,20,0))
        self.back.putalpha(Image.fromarray(np.rint(tone*255).astype('u1').reshape(-1,1)).resize(self.back.size))

    def pair(self,x,y,label,n,col,q):
        self.text(x,y,label,46,'bold',GREY,q)
        self.bar(x,y+57,474,5,GREY,.3*q)
        self.bar(x,y+57,474*min(1.,abs(n)/(18000 if col==GOLD else 66000)),5,col,q)
        value=n/1000. if abs(n)>=5 else 0.
        self.text(x,y+134,f'{value:.2f}',82,'digits',WHITE,q)
        self.text(x+309,y+140,'kN',51,'digits',col,q)

    def __call__(self,frame):
        sec=frame/FPS
        row=self.rows[frame]
        who=bay(sec)
        layer=Image.new('RGBA',self.back.size)
        self.draw=ImageDraw.Draw(layer)
        left=158
        self.bar(left,106,9,56,SEA,.98)
        txt='四套总成' if who is None else f'0{who+1}    /    {NICK[who]}'
        self.text(left+43,132,txt,55,'bold',WHITE)
        state='同步行程' if who is None else STATE[row[NAMES[who]+'_state']]
        self.text(left+652,132,state,46,'bold',GREY)
        self.text(2840,132,'压头行程',48,'bold',GREY)
        self.text(3672,132,f"{float(row['head_mm']):.2f} mm",65,'digits',WHITE,anchor='rm')
        self.bar(2840,209,829,4,GREY,.4)
        self.bar(2840,208,829*float(row['head_mm'])/300,6,SEA,.98)
        for a,b,head,line in CUES:
            if a<=sec<=b:
                f=fade(a,b,sec,.24)
                self.text(left,1756+15*(1-f),head,88,'bold',WHITE,f)
                self.text(left,1902+15*(1-f),line,57,'body',GREY,f)
        if who is not None:
            k=NAMES[who]
            edge=min(abs(sec-t) for t,_ in FOCUS[1:])
            alpha=min(1.,edge/.32)
            if sec<=4:alpha*=min(1.,max(0.,(sec-3.1)*1.3))
            if sec<102.1:
                self.pair(2560,1756,'脚下阻力',float(row[k+'_foot_N']),GOLD,alpha)
                self.pair(3174,1756,'推杆反力',float(row[k+'_fork_N']),SEA,alpha)
            else:
                self.text(3668,1760,'退出承载的实体单元',46,'bold',GREY,alpha,anchor='rm')
                self.text(3674,1886,row[k+'_removed']+'  /  8424',76,'digits',GOLD,alpha,anchor='rm')
        self.text(left,2044,'正踩    /    中网格    /    虚拟动态过载',39,'body',GREY,.96)
        self.text(3672,2044,'几何插值    /    合成音效    /    不代表实车断裂力',39,'body',GREY,.96,anchor='rm')
        return Image.alpha_composite(self.back,layer)
