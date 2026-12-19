"""Frame-matched labels for the prescribed-force tour. Never drive the solver."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .evidence import load
from .force_film import TABLE,cases,check_rows,ledger
from .force_path import FPS,NAMES,TOTAL,SECONDS,PAUSE,RESUME,FOCUS
from .ramp_guide import tear,split,LABEL,fmt
from .ramp_motion import CACHE
from .titles import Titles,WHITE,SEA,GOLD,GREY,fade

STATUS={'loading':'尚未触发损伤','damage_onset':'开始软化，尚无单元退出','local_loss':'局部破坏','one_side_open':'孔边单侧撕穿',
        'arm_span':'踏板臂的材料路径中断','shoe_free':'踏面到两孔的路径中断'}


class ForceTitles(Titles):
    def __init__(self,width):
        self.w=width
        self.h=width*9//16
        self.s=width/3840
        self.data=cases()
        table=ledger()
        assert table==TABLE.read_text(encoding='utf8')
        self.rows=check_rows(table)
        self.design={}
        for key in NAMES:
            bill=load(Path('results')/key/'design.json')
            design=bill['design']
            self.design[key]=(f"吊耳 {design['cheeks'][1]} mm　·　主轴 {design['pivot'][0]} 级 {design['pivot'][1]} mm"
                              f"　·　推杆销 {design['output'][0]} 级　·　{bill['bill']['points']:.2f} 点")
        self.head='整臂路径仍在，销孔一侧已经撕穿' if all(tear(r) and not split(r) for r in self.data.values()) else (
            '四套方案都没有测到整臂断开的力' if not any(r['paths']['arm_span'] for r in self.data.values()) else
            '四套方案在规定加力下的材料破坏记录')
        self.feature=[
            (.12,3.96,'四家 AI 的刹车踏板，能踩断吗？','踏面正中施力。指针显示每套踏板承受的脚力。'),
            (4.18,7.02,'从 2 kN 继续加力','工装跟随踏面移动，每毫秒再加 200 N。'),
            (7.34,10.42,'同一套安装位，每家 100 点预算','四份独立答卷都选了 12 mm 厚的 S 级钢臂。'),
            (10.72,12.95,'看橙色推杆销的孔边','孔边撕穿一侧时，另一侧仍可能传力。')]
        # Keep the laboratory visible behind the readout.
        self.shades=[]
        u=np.linspace(0.,1.,self.h)
        for is_final in [False,True]:
            v=np.clip(1-u/.185,0,1)**1.52*.81+np.clip((u-(.42 if is_final else .625))/
                   (.47 if is_final else .375),0,1)**1.47*.947
            bg=Image.new('RGBA',(self.w,self.h),(3,12,19,0))
            bg.putalpha(Image.fromarray(np.rint(v*255).astype(np.uint8).reshape(-1,1)).resize(bg.size))
            self.shades.append(bg)

    def caption(self,a,b,title,small,t,color):
        alpha=fade(a,b,t,.21)
        if not alpha:return
        y=28*(1-alpha)
        self.bar(145,1715+y,95,8,color,alpha)
        self.text(142,1815+y,title,88,'bold',WHITE,alpha)
        self.text(146,1935+y,small,51,'body',GREY,alpha)

    def __call__(self,index):
        t=index/FPS
        row=self.rows[index]
        frozen=bool(int(row['frozen_comparison']))
        final=fade(37.48,SECONDS+.55,t,.47)
        base=self.shades[0] if not final else self.shades[1] if final==1 else Image.blend(*self.shades,final)
        ink=Image.new('RGBA',base.size,(0,0,0,0))
        self.draw=ImageDraw.Draw(ink)
        accent=GOLD if frozen else SEA
        self.bar(144,94,13,48,accent)
        self.text(192,116,'直接加力  /  正踩  ·  中网格',46,'bold')
        if frozen:
            self.bar(1457,66,925,106,(6,21,30),.84)
            self.text(1920,119,f"同力定格　·　{float(row['sim_ms']):.3f} ms",52,'bold',GOLD,1,'mm')
        elif t>31 and t<33.18:
            self.text(1920,119,'继续加力',52,'bold',SEA,fade(31.,33.18,t),'mm')
        common=len(set(row[k+'_applied_N'] for k in NAMES))==1
        target=row['focus']
        if (common or target) and not final:
            current=target or NAMES[0]
            value=float(row[current+'_applied_N'])/1000
            unit='脚力' if common else LABEL[current]+'的末态脚力' if int(row[current+'_finished']) else LABEL[current]+'的脚力'
            self.text(3295,114,unit,44,'bold',GREY,1,'rm')
            self.text(3695,116,f'{value:.2f} kN',72,'digits',WHITE,1,'rm')
            self.bar(3224,191,470,6,GREY,.44)
            self.bar(3224,189,470*value/20,10,accent)
        else:
            self.text(3694,116,'各工位保留末态',45,'bold',GREY,1,'rm')
        for cue in self.feature:self.caption(*cue,t,accent)
        for a,b,i in FOCUS:
            strength=fade(a,b,t,.21)
            if not strength:continue
            name=NAMES[i]
            status=STATUS[row[name+'_state']]
            title=f'{i+1:02}   /   {LABEL[name]}　{status}'
            self.caption(a,b,title,self.design[name],t,accent)
            z=float(row[name+'_shoe_mm'])
            self.text(3690,1762,'踏面位移',41,'body',GREY,strength,'rm')
            self.text(3690,1856,f'{z:.1f} mm',71,'digits',WHITE,strength,'rm')
            self.bar(3220,1933,470,6,GREY,.44*strength)
            self.bar(3220,1931,470*max(0.,min(1.,z/160)),10,accent,strength)
        if final:
            self.text(149,1296,self.head,87,'bold',WHITE,final)
            self.text(154,1401,'事件发生时的脚力  /  kN　·　横线表示本次没有观测到',48,'body',SEA,final)
            self.bar(155,1490,3530,3,GREY,.49*final)
            for j,k in enumerate(NAMES):
                x=953+j*718
                self.text(x,1574,LABEL[k],64,'bold',WHITE,final)
            for j,txt in enumerate(['首次局部破坏','孔边单侧撕穿','整臂中断']):
                self.text(153,1692+119*j,txt,54,'bold',GREY,final)
                for i,key in enumerate(NAMES):
                    r=self.data[key]
                    event=[r['first_loss'],tear(r),r['paths']['arm_span']][j]
                    self.text(953+i*718,1692+119*j,fmt(event),72,'digits' if event else 'bold',
                              GOLD if j==1 else WHITE,final)
        self.text(151,2054,'虚拟试验　/　材料未经实测标定，不能推断实车断裂力。',39,'body',GREY)
        self.text(3694,2054,'按积分步判定破坏　/　形变帧间插值　/　合成音效',38,'body',GREY,1,'rm')
        return Image.alpha_composite(base,ink)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--folder',default='study')
    cli.add_argument('--frames',nargs='+',type=int,required=True)
    a=cli.parse_args()
    titles=None
    for frame in a.frames:
        assert 0<=frame<TOTAL
        path=CACHE/a.folder/f'{frame:04}.png'
        with Image.open(path) as src:
            if titles is None:titles=ForceTitles(src.width)
            Image.alpha_composite(src.convert('RGBA'),titles(frame)).convert('RGB').save(
                CACHE/f'label-{frame:04}.png')
