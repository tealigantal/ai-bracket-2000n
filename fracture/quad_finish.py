"""Compose four equal-travel, independently rendered cameras. Audio is omitted."""
import argparse
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from .quad import CACHE, NAME, DIRECTORY, CSV, NAMES, DURATION, FPS, TOTAL, STATES
from .quad import steps, ledger, verify, check_inputs
from .titles import Titles, WHITE, SEA, GOLD, GREY, LABELS
from .guarded import ROOT,OUTPUT
from .evidence import load
from .finish import validate

DARK=(5,17,24)
INK=(13,29,39)
STATUS=('加载中','加载中','局部破坏','单侧撕穿')


class Compare(Titles):
    def __init__(self,width):
        self.w=width
        self.h=width*9//16
        self.s=width/3840
        table=ledger()
        assert CSV.read_text(encoding='utf8')==table
        self.rows=steps(table)
        self.events={q['name']:q for q in load(ROOT/'summary.json') if q['case']==q['name']+'-centre-main'}
        assert set(self.events)==set(NAMES)
        for case in self.events.values():
            assert case['paths']['negative_z'] and not any(case['paths'][k] for k in
                       ('positive_z','arm_span','shoe_free','output_pin','pivot_pin'))
        y=np.arange(self.h)/self.s
        alpha=.93*np.clip(1-np.minimum(y,np.abs(y-1142))/246,0,1)**1.18
        alpha=np.maximum(alpha,.9*np.clip(1-np.minimum(abs(y-1016),abs(y-2160))/196,0,1)**1.35)
        self.shade=Image.new('RGBA',(self.w,self.h),(*DARK,0))
        mask=Image.fromarray(np.rint(alpha*255).astype(np.uint8).reshape(-1,1))
        self.shade.putalpha(mask.resize((self.w,self.h)))
        self.draw=ImageDraw.Draw(self.shade)
        self.bar(1917,0,6,2160,DARK)
        self.bar(0,1016,3840,128,DARK)
        self.bar(0,1015,3840,2,INK)
        self.bar(0,1143,3840,2,INK)

    def __call__(self,index):
        row=self.rows[index]
        x=float(row['head_mm'])
        pic=Image.new('RGBA',(self.w,self.h),(0,0,0,0))
        self.draw=ImageDraw.Draw(pic)
        for i,name in enumerate(NAMES):
            left=1920*(i%2)
            top=1145*(i//2)
            event=STATES.index(row[name+'_state'])
            color=GOLD if event>=2 else SEA
            self.bar(left+67,top+56,11,54,color)
            self.text(left+111,top+80,LABELS[i],68,'bold',WHITE)
            self.text(left+578,top+82,STATUS[event],51,'bold',color)
            self.text(left+1313,top+83,'脚力',45,'body',GREY)
            val=row[name+'_foot_kN']
            self.text(left+1848,top+85,val+' kN',74,'digits',WHITE,1,'rm')
            self.bar(left+1314,top+143,534,5,GREY,.45)
            self.bar(left+1314,top+142,534*float(val)/16,7,color)
            if event==3:
                record=self.events[name]
                cut=record['paths']['negative_z']
                until=cut['trigger_head_mm']
                assert x>=until-.00001
                scale=min(1.,max(0.,(x-until)/1.2))
                peak=record['peak']['foot_N']/1.e3
                before=cut['last_intact_sample']['foot_N']/1.e3
                base=top+944+12*(1-scale)
                for dx,label,numeric in [(72,'破坏前峰值',f'{peak:.2f} kN'),(742,'撕穿前',f'{before:.2f} kN'),
                                         (1352,'撕穿行程',f'{until:.1f} mm')]:
                    self.text(left+dx,base,label,44,'bold',GREY,scale)
                    self.text(left+dx+len(label)*44+34,base+2,numeric,60,'digits',WHITE,scale)
        tag='压头行程'
        accent=SEA
        self.text(72,1078,tag,53,'bold',accent)
        self.text(706,1080,f'{x:.1f} mm',72,'digits',WHITE,1,'rm')
        self.bar(772,1077,702,6,GREY,.37)
        self.bar(772,1075,702*min(1,x/160.),10,accent)
        note='正踩  /  中网格  ·  实体间距对照  /  材料未实测，不能推断实车断裂力'
        if all(row[k+'_state']==STATES[-1] for k in NAMES):
            note='中网格下，四家都单侧撕穿，踏板臂仍相连。不能推断实车断裂力'
        self.text(3765,1079,note,54,'bold',WHITE,1,'rm')
        return Image.alpha_composite(self.shade,pic)


def still(folder,frame,output):
    inputs=[folder/key/f'{frame:04}.png' for key in NAMES]
    with Image.open(inputs[0]) as img:w,h=img.size
    layout=Image.new('RGBA',(2*w,2*h))
    for i,path in enumerate(inputs):
        with Image.open(path) as img:
            assert img.size==(w,h)
            layout.paste(img,(i%2*w,i//2*h))
    Image.alpha_composite(layout,Compare(w*2)(frame)).convert('RGB').save(output)


def encode(frames,out,threads):
    check_inputs(frames)
    titles=Compare(3840)
    cmd=['ffmpeg','-hide_banner','-nostdin','-v','warning','-y','-filter_complex_threads','3']
    for key in NAMES:
        for j in range(TOTAL):
            with Image.open(frames/key/f'{j:04}.png') as pic:
                assert pic.size==(1920,1080) and pic.format=='PNG' and pic.mode=='RGB'
                pic.verify()
        cmd+=['-threads','2','-framerate',str(FPS),'-start_number','0','-i',str(frames/key/'%04d.png')]
    cmd+=['-f','rawvideo','-pixel_format','rgba','-video_size','3840x2160','-framerate',str(FPS),'-i','pipe:0']
    chain=('[0:v][1:v]hstack=inputs=2[top];[2:v][3:v]hstack=inputs=2[bottom];'
           '[top][bottom]vstack=inputs=2[grid];[grid][4:v]overlay=format=rgb:shortest=1,'
           'scale=out_color_matrix=bt709:out_range=limited,format=yuv420p[view]')
    tmp=out.with_suffix('.tmp.mp4')
    cmd+=['-filter_complex',chain,'-map','[view]','-an','-c:v','libx264','-preset','medium',
          '-crf','16','-threads',str(threads),'-r',str(FPS),'-g','48','-color_trc','bt709',
          '-colorspace','bt709','-color_primaries','bt709','-movflags','+faststart',
          '-t',str(DURATION),'-map_metadata','-1',str(tmp)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for frame in range(TOTAL):
            proc.stdin.write(titles(frame).tobytes())
            if frame%96==0:print('composite',frame,flush=True)
        proc.stdin.close()
        if proc.wait()!=0:raise RuntimeError('Four-view encode failed')
    validate(tmp,frames=TOTAL,sound=False)
    tmp.replace(out)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--study',nargs='+',type=int)
    ap.add_argument('--threads',type=int,default=5)
    options=ap.parse_args()
    if options.study:
        for j in options.study:still(OUTPUT/'study',j,OUTPUT/f'study-{j:04}.png')
    else:
        verify()
        encode(DIRECTORY,CACHE/NAME,options.threads)
