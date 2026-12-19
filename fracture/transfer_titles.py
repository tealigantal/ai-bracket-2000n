"""Cues for the two-gauge shot. All numeric displays use the published timeline."""
from .transfer import COUNT,FPS,KEY,EXTRA,load,rows


def captions(records):
    ref=next(r for r in load(EXTRA/'summary.json') if r['case']==KEY)
    proof=next(r for r in load(EXTRA/'separation.json') if r['case']==KEY)
    peak=ref['peak']['foot_N']/1000
    gap=proof['certificates'][0]['head_mm']
    assert proof['certified_to_end'] and proof['arm_span'] is None
    assert len(records)==COUNT
    index={}
    for i,r in enumerate(records):
        assert int(r['frame_zero_based'])==i
        index.setdefault(r['state'],i/FPS)
        if r['state']=='separation_certified':
            assert r['certificate_step'] and float(r['gap_lower_mm_at_certificate'])>0
            assert abs(float(r['fork_N']))<1.
    assert list(index.values())==[0,10.,12.75,15.25,20.625]
    assert float(records[18*FPS]['head_mm'])==160.
    assert float(records[-1]['head_mm'])==300.
    cues=[
        (.05,3.38,'踏板还连着，力能传过去吗？','左表看脚下的阻力，右表看推杆承受的力。'),
        (3.54,6.64,'从踏面中央往下压','压头按设定行程推进，两块表的读数来自同一次计算。'),
        (6.78,9.85,'顺着踏板臂看橙色销轴','这里把力传给推杆。镜头前侧的夹具已隐藏。'),
        (index['peak_reached'],12.60,f'脚下阻力达到 {peak:.2f} kN','这是首次局部破坏前的峰值。'),
        (index['local_loss'],15.12,'孔边开始局部破坏','第一批金属单元退出承载，销孔仍有两侧相连。'),
        (index['one_side_open'],17.88,'销孔一侧撕穿','另一侧仍连着，推杆反力还没有消失。'),
        (18.,20.47,'越过 160 mm，继续压','模型没有车辆止挡。延长行程只为观察销轴能否脱开。'),
        (index['separation_certified'],23.71,'推杆销已经脱开',f'压到约 {gap:.1f} mm 时，首次在快照中确认销与臂分开。'),
        (23.87,28.3,'踏板臂仍连着，推杆几乎不再受力',
         f"最后 10 mm 内，推杆反力的绝对值平均只有 {proof['final_10mm_abs_fork_N']:.1f} N。")]
    assert all(a[1]<b[0] for a,b in zip(cues,cues[1:]))
    return cues


def value(n):
    # Never hide an actual sign reversal or draw a negative rounded zero.
    text=f'{float(n)/1000:.2f}'
    return ('0.00' if text=='-0.00' else text)+' kN'


def verify():
    d=rows()
    captions(d)
    assert value(-.1)=='0.00 kN' and value(-1000)=='-1.00 kN'
    assert 0<max(float(r['foot_N']) for r in d)<20000
    assert -10000<min(float(r['fork_N']) for r in d)<0<max(float(r['fork_N']) for r in d)<70000


def overlays():
    """Keep the offline release audit independent of Pillow and local fonts."""
    import numpy as np
    from PIL import Image,ImageDraw
    from .titles import Titles,GOLD,SEA,GREY,WHITE,fade

    class TransferTitles(Titles):
        def __init__(self,width):
            self.w=width
            self.h=width*9//16
            self.s=width/3840
            self.rows=rows()
            self.cues=captions(self.rows)
            y=np.linspace(0.,1.,self.h)
            alpha=np.clip(1-y/.175,0,1)**1.34*.84+np.clip((y-.619)/.355,0,1)**1.33*.963
            self.base=Image.new('RGBA',(width,self.h),(3,12,19,0))
            self.base.putalpha(Image.fromarray(np.rint(alpha*255).astype('uint8')[:,None]).resize(self.base.size))

        def dial(self,x,name,raw,lo,hi,color):
            w=553
            self.text(x,1744,name,46,'bold',color)
            self.text(x-4,1862,value(raw),88,'digits',WHITE)
            zero=x-w*lo/(hi-lo)
            end=zero+w*float(raw)/(hi-lo)
            self.bar(x,1952,w,4,GREY,.43)
            if end!=zero:self.bar(min(zero,end),1949,abs(end-zero),10,color)
            for v in range(lo,hi+1,5000):
                xpos=zero+w*v/(hi-lo)
                if v:self.bar(xpos,1942,3,9,GREY,.68)
                else:self.bar(xpos,1936,4,31,GREY,.92)
            self.bar(end-3,1938,6,30,color)

        def __call__(self,index):
            t=index/FPS
            row=self.rows[index]
            u=float(row['head_mm'])
            accent=GOLD if u>160 else SEA
            ink=Image.new('RGBA',self.base.size,(0,0,0,0))
            self.draw=ImageDraw.Draw(ink)
            self.bar(145,98,12,47,accent)
            self.text(190,121,'DeepSeek   /   03',51,'bold')
            self.text(710,121,'中网格正踩    ·    '+('延长行程' if u>160 else '行程控制'),43,'body',GREY)
            self.text(3110,124,'压头行程',40,'bold',GREY)
            self.text(3690,125,f'{u:.1f} mm',67,'digits',WHITE,1,'rm')
            self.bar(3110,191,580,4,GREY,.43)
            if u:self.bar(3110,189,580*u/300,8,accent)
            self.bar(3110+580*160/300,181,3,23,WHITE)
            for a,b,title,detail in self.cues:
                v=fade(a,b,t,.215)
                if not v:continue
                shift=23*(1-v)
                self.bar(147,1720+shift,92,8,accent,v)
                self.text(140,1819+shift,title,89,'bold',WHITE,v)
                self.text(147,1935+shift,detail,50,'body',GREY,v)
            self.dial(2395,'脚下阻力',row['foot_N'],0,20000,GOLD)
            self.dial(3137,'推杆反力',row['fork_N'],-10000,70000,SEA)
            self.text(148,2061,'虚拟试验    /    断裂参数未经实测标定，不能推断实车断裂力。',40,'body',GREY)
            self.text(3690,2061,'变速回放    /    位移插值    /    合成音效',38,'body',GREY,1,'rm')
            return Image.alpha_composite(self.base,ink)

    return TransferTitles
