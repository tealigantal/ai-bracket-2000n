"""Bound whole-pin separation on extended, prescribed-force histories."""
import argparse
import csv
from io import StringIO

import numpy as np

from . import ramp_evidence as evidence
from .cinema import array
from .clearance import bounds,plane
from .evidence import dump,load
from .ramp_guide import LABEL,NAMES,STOPS,tear
from .reach_driver import WORK,ROOT,PROFILES,SOURCE,selection
from .topology import geometry

FOLDER=ROOT/'cases'
TITLE={'beyondRise':'持续升力','beyond15':'15.00 kN 保持',
       'beyond14750':'14.75 kN 保持','beyond14500':'14.50 kN 保持'}


def coordinates(d):
    return array(d['delta_xyz'],d['delta_dtype']).reshape(len(d['snapshot_steps']),-1,3).cumsum(0)


def common(d,rows,p,u):
    """Match the first run's full history through its final *stored* batch."""
    path=evidence.FOLDER/(d['name']+'-'+p.reference+'.json')
    old=load(path)
    original=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1,ndmin=2)
    assert old['status']=='stroke' and old['dt_ms']==d['dt_ms']
    k=len(original)
    n=min(k,len(rows))
    assert n>0 and (n==k or d['status'] in evidence.NUMERIC)
    keep=np.r_[0:21,23:26]
    np.testing.assert_array_equal(rows[:n,keep],original[:n,keep])
    end=int(rows[n-1,0])
    for label,index in (('onset',1),('losses',1),('changes',0)):
        def through(x):return [v for v in x[label] if v[index]<=end]
        assert through(d)==through(old)
    stored=dict(zip(d['snapshot_steps'],u,strict=True))
    samples=0
    for step,xyz in zip(old['snapshot_steps'],coordinates(old),strict=True):
        if step>end:continue
        np.testing.assert_array_equal(stored[step],xyz)
        samples+=1
    delta=np.max(abs(rows[:n,21:23]-original[:n,21:23]),axis=0)
    return dict(reference=old['case'],matched_to_last_batch=n==k,batches=n,step=end,
                columns=len(keep),identical_snapshots=samples,
                max_body_difference_N=round(float(delta[0]),8),max_fork_difference_N=round(float(delta[1]),8))


def certificate(x,cells,part,live):
    """Check every surviving node of arm + pad versus every surviving node of the output pin."""
    def points(which):
        return x[np.unique(cells[live&which])][:,[0,2]]
    a=points(part<=1)
    b=points(part==5)
    if len(a)<4 or len(b)<4:return None
    answer=plane(a,b)
    if answer:
        lo,hi=bounds(a,b,answer['unit_xz'])
        assert lo+.0071<answer['plane_mm']<hi-.0071
        assert hi-lo-.0142>=answer['lower_mm']>0
    return answer


def sustained(frames):
    """Require a second, independently stored confirmation and no later reversal."""
    i=len(frames)
    while i>0 and frames[i-1]['plane']:i-=1
    return frames[i] if i+1<len(frames) else None


def assess(path):
    return assess_with(path,PROFILES,common)


def assess_with(path,programs,prefix_check):
    """The sustained separation rule is independent of which earlier run supplies the prefix."""
    d=load(path)
    p=programs[d['profile']]
    r=evidence.review(path,programs)
    rows=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1,ndmin=2)
    u=coordinates(d)
    matched=prefix_check(d,rows,p,u)
    m,part,_=geometry(d['name'],p.grid)
    dead=np.zeros(len(m.cells),int)
    for cell,k,*_ in d['losses']:dead[cell-1]=k
    samples=np.flatnonzero(rows[:,1]>=p.sample_from_mm)
    # Validate density even if some end points are later excluded.
    if len(samples):
        assert set(rows[samples[0]:,0])<=set(d['snapshot_steps'])
    by_step=dict(zip(d['snapshot_steps'],u,strict=True))
    end=r['last_complete']['step']
    if r['status'] in ('face_turned','crossed_fork','patch_lost'):
        end=min(end,int(rows[-1,0]-rows[0,0]))
    frames=[]
    if len(samples):
        for j in range(int(samples[0]),len(rows)):
            step=int(rows[j,0])
            if step>end:break
            live=(dead==0)|(dead>step)
            xyz=m.xyz+.01*by_step[step]
            pin_lost=int(((~live)&(part==5)).sum())
            frame=dict(step=step,time_ms=round(float(rows[j,25]),6),
                       force_N=round(float(rows[j,19]),4),shoe_mm=round(float(rows[j,1]),5),
                       fork_four_batches_N=round(float(-np.mean(rows[j-3:j+1,22])),4),
                       face_cos=round(float(rows[j,15]),7),lost_pin_cells=pin_lost,
                       plane=certificate(xyz,m.cells,part,live))
            assert frame['face_cos']>0 and j>=3
            frames.append(frame)
    valid=not r['numerically_censored'] and matched['matched_to_last_batch']
    first=sustained(frames) if valid else None
    if first:assert first['step']<=end
    return dict(check=matched,case=r['case'],eligible=valid,
                first_sustained=first,frames=frames,events=r)


def active(through):
    # Release only a prefix of the planned programs, with all four stations.
    keys=list(SOURCE)
    return keys[:keys.index(through)+1] if through is not None else keys


def records(keys):
    cases=[q for q in selection() if q[0] in keys]
    wanted={name+'-'+k for k,name,extend in cases if extend}
    assert wanted=={f.stem for f in FOLDER.glob('*.json')}=={f.stem for f in FOLDER.glob('*.csv')}
    extended={n+'-'+k:assess(FOLDER/(n+'-'+k+'.json')) for k,n,go in cases if go}
    old={q['case']:q for q in load(evidence.ROOT/'summary.json')}
    slots=[]
    for key in keys:
        for n in NAMES:
            prior=n+'-'+SOURCE[key]
            value=extended.get(n+'-'+key)
            if value:
                r=value['events']
                if value['eligible']:
                    assert r['first_loss']==old[prior]['first_loss'] and tear(r)==tear(old[prior])
                slots.append(dict(name=n,law=key,mode='extended',**value))
            else:
                r=old[prior]
                assert r['status']=='time' and r['hold_ms']==60 and not r['numerically_censored']
                assert not tear(r) and not r['paths']['arm_span']
                slots.append(dict(name=n,law=key,mode='previous_full_duration',case=prior,
                                  eligible=True,first_sustained=None,frames=[],events=r))
    return slots


def plane_table(out):
    text=StringIO()
    writer=csv.writer(text,lineterminator='\n')
    keys=['step','time_ms','force_N','shoe_mm','fork_four_batches_N','face_cos','lost_pin_cells']
    writer.writerow(['case','eligible','first_sustained',*keys,'unit_x','unit_z','plane_mm','lower_mm'])
    for r in out:
        for f in r['frames']:
            p=f['plane']
            proof=[*p['unit_xz'],p['plane_mm'],p['lower_mm']] if p else ['']*4
            writer.writerow([r['case'],int(r['eligible']),int(f==r['first_sustained']),*[f[k] for k in keys],*proof])
    return text.getvalue()


def guide(out):
    lines=['# 继续加力，推杆销会脱开吗','',
           '只把踏面位移上限从 160 mm 延长到 300 mm。沿用中网格正踩、每毫秒升力 200 N 的时间程序。保持组达到目标后最多保持 60 ms。'
           '前一次已算完保持时间的工位没有后续要算，链接指向原记录。其他工位从零重新求解。','',
           '从踏面位移首次在批末达到 100 mm 起，逐批检查全部剩余踏板臂、踏面和推杆销节点。'
           '只取完整且有效的批次。若一个平面能把销和踏板整体分在两侧，扣除坐标舍入误差后仍有正间隙，就记录这一帧。'
           '表中取最后一串连续通过的首帧，要求至少两个批末都通过。观察时刻可能晚于真实的模型脱开时刻。'
           '空白不能证明仍在接触。遇到数值中止则整条轨迹不报脱开结果。','',
           '各列分别报告达到保持力后或从升力开始的时间，以及当时施加的脚力、踏面位移、分离间隙下界。'
           '只有推杆销与踏板在空间上完全分开才计入。踏板臂本体断成两段另查剩余材料路径。','',
           '[批末读数和分离平面](planes.csv) · [事件表](events.csv) · [首段核对与完整记录](summary.json) · [试验边界](../../../FRACTURE.md)','']
    for key in SOURCE:
        if not any(q['law']==key for q in out):continue
        p=PROFILES[key]
        start=0 if key=='beyondRise' else p.end()-p.hold
        origin='从起步计时' if not start else '达到保持力后计时'
        lines+=['## '+TITLE[key],'',
                '|工位|确认脱开，'+origin+'|该帧脚力|踏面位移|间隙下界|整臂断开|结束原因|',
                '|---|---:|---:|---:|---:|---|---|']
        for q in out:
            if q['law']!=key:continue
            e=q['events']
            lab=LABEL[q['name']]
            old=q['mode']=='previous_full_duration'
            link=('..'+'/ramp/' if old else '')+'cases/'+q['case']+'.csv'
            f=q['first_sustained']
            arm=e['paths']['arm_span']
            stop=STOPS[e['status']]
            if f:
                cells=[f"{f['time_ms']-start:.2f} ms",f"{f['force_N']/1000:.3f} kN",f"{f['shoe_mm']:.2f} mm",f"{f['plane']['lower_mm']:.2f} mm"]
            else:
                state=('未延长，已满时' if old else '未能确认') if q['eligible'] else '数值中止'
                cells=[state,'—','—','—']
            broken=(f"{arm['force_N']/1000:.3f} kN" if arm else '未见') if q['eligible'] else '—'
            lines.append('|'+ '|'.join([f'[{lab}]({link})',*cells,broken,stop])+'|')
        lines.append('')
    lines+=['反力列取到当前批末为止的四批平均值，约 0.96 ms，负号把约束方向转成推杆受力方向。'
            '每步继续做近距离接触保护。推杆销若有局部删除，证明只涉及仍在承载的材料，删除数见 CSV。'
            '惯性、理想跟随加载器、未标定损伤参数和极端行程都会影响结果。不能从中推算真车断裂力。','']
    return '\n'.join(lines)


def build(write=False,through=None):
    if write:
        keys=active(through)
        inputs=[WORK/(name+'-'+key+'.npz') for key,name,go in selection() if go and key in keys]
        assert all(p.is_file() for p in inputs)
        for path in inputs:evidence.write(path,FOLDER,PROFILES)
    else:
        stored=load(ROOT/'summary.json')
        keys=active(stored[-1]['law'])
        assert len(stored)==4*len(keys)
        if through:assert keys==active(through)
    out=records(keys)
    assert len(out)==4*len(keys)
    if write:dump(ROOT/'summary.json',out)
    else:assert out==load(ROOT/'summary.json')
    for path,content in [('events.csv',evidence.summary([r['events'] for r in out])),
                         ('planes.csv',plane_table(out)),('PULLOUT.md',guide(out))]:
        if write:(ROOT/path).write_text(content,encoding='utf8',newline='\n')
        else:assert content==(ROOT/path).read_text(encoding='utf8')
    print('Checked',len(out),'slots,',sum(len(x['frames']) for x in out),'separation frames,',
          sum(x['first_sustained'] is not None for x in out),'confirmed sequences')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--through',choices=list(SOURCE),help='include all complete programs through this one')
    args=cli.parse_args()
    build(args.write,args.through)
