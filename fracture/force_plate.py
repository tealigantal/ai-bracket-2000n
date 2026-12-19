"""Assemble a matched four-way 4K figure from the common time of the force tour."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw

from .evidence import dump,load
from .film import FOLDER,stream
from .force_path import law,PAUSE,FPS,PITCH
from .force_film import TABLE,exposure,cases
from .force_stills import source,view
from .ramp_guide import LABEL,tear
from .ramp_motion import CACHE,NAMES
from .titles import WHITE,GREY,SEA,GOLD,Titles

PNG=FOLDER/'same-force.png'
DETAIL=FOLDER/'same-force.json'
DARK=(9,20,27)
STATE={'loading':'尚未触发损伤','damage_onset':'已软化，未见单元失效','local_loss':'局部破坏，未撕穿',
       'one_side_open':'孔边单侧撕穿','arm_span':'整臂中断','shoe_free':'踏面脱离'}


def ledger():
    time=exposure()['common_ms']
    force=law(time)
    with TABLE.open(encoding='utf8') as f:row=list(csv.DictReader(f))[round(PAUSE*FPS)]
    assert row['frozen_comparison']=='1' and abs(float(row['sim_ms'])-time)<1.e-7
    data=cases()
    items=[]
    for j,k in enumerate(NAMES):
        d=data[k]
        assert row[k+'_finished']=='0'
        assert abs(float(row[k+'_applied_N'])-force)<.001
        assert abs(float(row[k+'_ms'])-time)<1.e-7
        expected='loading'
        for key,ev in [('damage_onset',d['first_damage']),('local_loss',d['first_loss']),
                       ('one_side_open',tear(d)),('arm_span',d['paths']['arm_span']),
                       ('shoe_free',d['paths']['shoe_free'])]:
            if ev and time>=ev['time_ms']:expected=key
        assert row[k+'_state']==expected
        pos,aim,lens,bank,fnum=view(j,PITCH)
        assert pos[0]-PITCH*j==109. and aim[0]==PITCH*j
        items.append(dict(name=k,status=expected,removed=int(row[k+'_removed']),
                          shoe_mm=float(row[k+'_shoe_mm']),camera_mm=list(pos),aim_mm=list(aim),
                          lens_mm=lens,bank_deg=bank,f_stop=fnum))
    return dict(time_ms=time,force_N=force,width=3840,height=2160,
                steady_camera=True,code=source(),cells=items)


class Labels(Titles):
    def __init__(self,width):
        self.w=width
        self.h=width*9//16
        self.s=width/3840

    def draw_labels(self,data):
        # Preserve each image at native size. Leave the bore and both
        # ligaments unobscured. Typography is independent of object geometry.
        y=np.arange(self.h)/self.s
        alpha=.98*np.maximum.reduce([np.clip(1.-np.abs(y-q)/355.,0.,1.)**1.45 for q in (0,1080,2160)])
        base=Image.new('RGBA',(self.w,self.h),(*DARK,0))
        base.putalpha(Image.fromarray(np.rint(alpha*255).astype(np.uint8).reshape(-1,1)).resize(base.size))
        ink=Image.new('RGBA',(self.w,self.h),(0,0,0,0))
        self.draw=ImageDraw.Draw(ink)
        self.bar(1916,0,8,2160,DARK)
        self.bar(0,999,3840,162,DARK)
        self.bar(0,998,3840,2,(64,87,101))
        self.bar(0,1160,3840,2,(64,87,101))
        self.text(76,1076,'同一脚力',63,'bold',WHITE)
        self.text(398,1081,f"{data['force_N']/1000:.2f} kN",94,'digits',SEA)
        self.bar(928,1049,3,63,(79,102,112))
        self.text(1000,1079,f"{data['time_ms']:.3f} ms",72,'digits',WHITE)
        self.text(1534,1078,'正踩   ·   200 N/ms   ·   中网格',53,'bold',GREY)
        self.text(3762,1078,'虚拟试验，不能据此推断实车断裂力',53,'body',GREY,1.,'rm')
        for i,r in enumerate(data['cells']):
            left=1920*(i%2)
            top=1158*(i//2)
            state=r['status']
            color=GOLD if state in ('one_side_open','arm_span','shoe_free') else SEA
            self.bar(left+65,top+64,14,69,color)
            self.text(left+112,top+94,LABEL[r['name']],81,'bold',WHITE)
            self.text(left+1855,top+97,STATE[state],65,'bold',color,1.,'rm')
            baseline=top+920
            self.text(left+68,baseline,f"失效单元   {r['removed']}",55,'body',WHITE)
            self.text(left+1460,baseline,'踏面位移',50,'body',WHITE,1.,'rm')
            self.text(left+1855,baseline,f"{r['shoe_mm']:.1f} mm",77,'digits',WHITE,1.,'rm')
        return Image.alpha_composite(base,ink)


def build(test=False):
    data=ledger()
    path=CACHE/('sheet-test' if test else 'sheet')
    proof=load(path/'fixed.json')
    assert proof['code']==data['code'] and proof['ms']==data['time_ms'] and proof['N']==data['force_N']
    assert proof['cameras']==json.loads(json.dumps([view(i,PITCH) for i in range(4)]))
    panel=704 if test else 1920
    h=panel*9//16
    scene=Image.new('RGB',(panel*2,h*2))
    files=[]
    for i in range(4):
        src=path/f'{i:04}.png'
        with Image.open(src) as frame:
            assert frame.size==(panel,h) and frame.format=='PNG'
            scene.paste(frame,(panel*(i%2),h*(i//2)))
        files.append(stream(src))
    target=CACHE/'plate-test.png' if test else PNG
    pic=Image.alpha_composite(scene.convert('RGBA'),Labels(panel*2).draw_labels(data)).convert('RGB')
    pic.save(target,compress_level=8)
    if not test:
        dump(DETAIL,dict(**data,sources=files,renderer=(path/'signature.txt').read_text().strip(),
                         asset=target.name,bytes=target.stat().st_size,sha256=stream(target)))
    print(target,target.stat().st_size)


def verify():
    saved=load(DETAIL)
    for k,v in ledger().items():assert saved[k]==v
    assert saved['asset']==PNG.name and stream(PNG)==saved['sha256'] and PNG.stat().st_size==saved['bytes']
    assert len(saved['sources'])==4 and len(set(saved['sources']))==4
    assert all(len(s)==64 for s in [saved['renderer'],*saved['sources']])
    with Image.open(PNG) as pic:
        assert pic.format=='PNG' and pic.size==(3840,2160)
        pic.verify()
    print('Verified matched cameras, four-time freeze, labels and 4K image checksum')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--preview',action='store_true')
    group.add_argument('--write',action='store_true')
    args=ap.parse_args()
    if args.preview or args.write:build(args.preview)
    if not args.preview:verify()
