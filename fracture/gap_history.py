"""Check the complete output pin against all surviving pedal material above 160 mm."""
import argparse
import csv
import io
from dataclasses import replace

import numpy as np

from .cinema import array
from .clearance import plane,bounds,history
from .evidence import load,dump,experiment_hash
from .hull import WORK,RELEASE
from .payload import pack
from .series import Config,travel,cases
from .terminal import CENSORED
from .topology import geometry
from .tracking import NAMES

PROFILES=('coarse','main','fine','half_speed')
LABEL=['豆包','Qwen','DeepSeek','Kimi']
SOURCE=WORK/'extended'
PUBLIC=RELEASE/'extended'
SUBJECT='pin-travel'
UNITS=.01


def group():
    return {name:replace(cfg,sliding=6) for name,cfg in cases(PROFILES,[0],NAMES)}


def final_run(entries):
    # An isolated separating snapshot is insufficient. A gap in the evidence
    # resets the count. This rule is also used in the force-controlled extension.
    j=len(entries)
    while j>0 and entries[j-1] is not None:j-=1
    return j if len(entries)-j>=2 else None


def nodes(m,part):
    # Same sorted labels at every saved frame. Include all original material
    # in the arm, pad and output pin, even if it is later removed.
    keep=(part<=1)|(part==5)
    return np.unique(m.cells[keep])


def packet(key,d,src=SOURCE):
    cfg=group()[key]
    assert Config(**d['config'])==cfg and d['inputs']==experiment_hash(cfg,300)
    m,part,_=geometry(cfg.name,cfg.grid)
    ids=nodes(m,part)
    with np.load(src/(key+'-frames.npz'),allow_pickle=False) as ar:
        assert ar['digest'].item()==d['inputs']
        samples=ar['steps'].astype('i8')
        u=ar['u'][:,ids][:,:,[0,2]].astype(float)
    x=np.rint(u/UNITS).astype('i4')
    assert np.max(abs(x*UNITS-u))<.0050001
    increments=np.diff(x,axis=0,prepend=np.zeros_like(x[:1]))
    typ='<i2' if abs(increments).max()<32767 else '<i4'
    return dict(case=key,inputs=d['inputs'],unit_mm=UNITS,steps=samples.tolist(),
                order='axis x,z / extension snapshot / ascending original node of parts 0,1,5',
                nodes=len(ids),dtype=typ,delta=pack(increments.transpose(2,0,1).astype(typ)))


def frame_numbers(doc):
    # Reproduce the extension logger. Heights are the actual accepted batch
    # endpoints. Include extra snapshots immediately after element losses.
    cfg=Config(**doc['config'])
    t=doc['dt_ms']
    saved=[]
    high=-5.
    removed=0
    for r in doc['diagnostics']:
        step=int(r[0])
        h=float(travel(step*t,cfg))
        if h>=160 and (h-high>=4 or r[7]!=removed):
            saved.append(step)
            high=h
        removed=int(r[7])
    if doc['status'] not in CENSORED and saved[-1]!=step:saved.append(step)
    return saved


def measure(m,part,x,live):
    armids=np.unique(m.cells[live&(part<=1)])
    pinids=np.unique(m.cells[live&(part==5)])
    if min(len(armids),len(pinids))<3:return None
    arm=x[armids]
    pin=x[pinids]
    witness=plane(arm,pin)
    if witness:
        lo,hi=bounds(arm,pin,witness['unit_xz'])
        assert lo+.0071<witness['plane_mm']<hi-.0071
        assert 0<witness['lower_mm']<=hi-lo-.0142
    return witness


def assess(src,report,term,root=PUBLIC):
    key=src['case']
    d=load(root/'cases'/(key+'.json'))
    cfg=Config(**d['config'])
    assert group()[key]==cfg and src['inputs']==d['inputs']==experiment_hash(cfg,300)
    assert key==report['case']==term['case'] and term['status']==report['status']==d['status']
    assert d['upper_mm']==300 and src['unit_mm']==UNITS
    assert src['order']=='axis x,z / extension snapshot / ascending original node of parts 0,1,5'
    mask=d['guard']['statistics']['failure_mask']
    censored=d['status'] in CENSORED or mask!=0
    assert not mask or d['status'] in CENSORED
    m,p,_=geometry(cfg.name,cfg.grid)
    ids=nodes(m,p)
    steps=src['steps']
    assert steps==frame_numbers(d) and all(a<b for a,b in zip(steps,steps[1:]))
    assert steps[-1]==term['step']
    assert len(ids)==src['nodes'] and src['dtype'] in ('<i2','<i4')
    dx=array(src['delta'],src['dtype']).reshape(2,len(steps),len(ids))
    pos=dx.cumsum(axis=1,dtype=np.int64).transpose(1,2,0)
    last=array(term['delta_xz_centi_mm_i32le_gzip'],'<i4').reshape(-1,2)
    np.testing.assert_array_equal(last[ids],pos[-1])
    patch=m.weights(0)
    pw=np.array(list(patch.values()))
    idx=np.array(list(patch))-1
    assert np.isin(idx,ids).all()
    diag={int(x[0]):x for x in d['diagnostics']}
    deleted=np.zeros(len(m.cells),dtype=int)
    for eid,step,*_ in d['deleted']:deleted[eid-1]=step
    curve=np.loadtxt(root/'cases'/(key+'.csv'),delimiter=',',skiprows=1)
    foot,fork=history(curve)
    entries=[]
    frames=[]
    disp=np.zeros((len(m.xyz),2))
    for j,count in enumerate(steps):
        h=float(travel(count*d['dt_ms'],cfg))
        assert h>=160-1.e-6
        disp[ids]=pos[j]*UNITS
        np.testing.assert_allclose(pw@disp[idx],[diag[count][17],diag[count][1]],atol=.0051,rtol=0)
        live=(deleted==0)|(deleted>count)
        assert len(p)-live.sum()==diag[count][7]
        witness=measure(m,p,m.xyz[:,[0,2]]+disp,live)
        entries.append(witness)
        f,r=[round(float(np.interp(h,curve[:,0],x)),1) for x in (foot,fork)]
        frames.append(dict(step=count,head_mm=round(h,3),removed=int((~live).sum()),
                           foot_N=f,fork_N=r,certificate=witness))
    assert entries[-1]==term['certificate']
    start=None if censored else final_run(entries)
    result='censored' if censored else ('two_or_more' if start is not None else 'not_certified')
    ref=report['paths']
    def stamp(k):return None if censored or ref[k] is None else ref[k]['trigger_head_mm']
    return dict(case=key,grid=cfg.grid,speed_mm_ms=cfg.speed,stop=d['status'],result=result,
        opening_mm=min((v for v in (stamp('negative_z'),stamp('positive_z')) if v is not None),default=None),
        negative_mm=stamp('negative_z'),positive_mm=stamp('positive_z'),arm_mm=stamp('arm_span'),
        first_in_terminal_run=frames[start] if start is not None else None,
        previous_head_mm=frames[start-1]['head_mm'] if start else None,
        last_10mm_abs_fork_N=(round(float(np.mean(abs(curve[-100:,4]))),1)
                               if not censored and d['status']=='travel_limit' else None),
        saved=len(entries),witness_count=sum(e is not None for e in entries),frames=frames)


def table(records):
    data=io.StringIO()
    dest=csv.writer(data,lineterminator='\n')
    dest.writerow(['case','step','head_mm','removed','foot_N','fork_N','plane_lower_mm',
                   'persistent_from_this_snapshot','stop','result'])
    for doc in records:
        a=doc['first_in_terminal_run']
        for v in doc['frames']:
            witness=v['certificate']
            dest.writerow([doc['case'],v['step'],v['head_mm'],v['removed'],v['foot_N'],v['fork_N'],
                witness['lower_mm'] if witness else '',int(a is not None and v['step']>=a['step']),
                doc['stop'],doc['result']])
    return data.getvalue()


def guide(rows):
    lines=['# 网格或速度改变，推杆销还会脱开吗','',
           '四套原稿分别独立计算。标准速度为每毫秒推进 2 mm。只有下表列出的完整四工位组才计入本次比较。'
           '几何和材料沿用原稿。这里只比较相同的行程控制程序。','',
           '起点是压头走到 160 mm 后的第一张几何快照。以后约每 4 mm 或有单元退出时再保存。'
           '任意快照都要用一个平面把整根推杆销与仍承载的踏面、踏板臂分隔开，'
           '并扣除坐标量化误差，才记为有间隙。确认脱开要求直到终点连续至少两张都能分开。'
           '记录的是首次满足这条规则的快照。未找到平面不能反推仍有接触。','',
           '[逐帧记录](frames.csv) · [各帧分离平面](history.json) · [整根销末帧独立核对](../terminal.json)','']
    by={x['case']:x for x in rows}
    ends={'travel_limit':'到达行程上限','crossed_fork':'到达推杆站位','shoe_free':'踏面失去连接',
          'arm_span':'整臂失去连接','numerical_limit':'数值中止','contact_search':'数值中止'}
    def fmt(v):return '未观测' if v is None else f'{v:.2f}'
    for name,title in zip(NAMES,LABEL,strict=True):
        lines+=['## '+title,'',
                '|网格及速度|单侧撕穿 mm|确认脱开 mm|整臂断开 mm|末 10 mm 推杆反力绝对值均值 N|停止原因|',
                '|---|---:|---:|---:|---:|---|']
        for k in PROFILES:
            if name+'-centre-'+k not in by:continue
            doc=by[name+'-centre-'+k]
            a=doc['first_in_terminal_run']
            first=f"{a['head_mm']:.2f}" if a else '未确认'
            value=doc['last_10mm_abs_fork_N']
            angle='—' if value is None else f'{value:.1f}'
            fields=[fmt(doc['opening_mm']),first,fmt(doc['arm_mm']),angle]
            if doc['result']=='censored':fields=['—']*4
            lines.append('|[G%d · %g mm/ms](%s.json)|%s|%s|'%(doc['grid'],doc['speed_mm_ms'],
                          doc['case'],'|'.join(fields),ends.get(doc['stop'],doc['stop'])))
        lines+=['']
    lines+=['到达推杆站位指受力区的纵向坐标到达工装预设界限，不能延用后续读数。'
            '整臂断开看剩余承力单元间是否还存在路径。推杆反力取滚动均值用于画图，'
            '末段统计直接取 290 至 300 mm 的每个原始区间的绝对值再平均。'
            '极端偏转下实际鞋底可能早已离开踏面。没有拿这些数字预测真实车辆。']
    return '\n'.join(lines)+'\n'


def build(write=False,root=PUBLIC,folder=SOURCE,profiles=None):
    q=root/SUBJECT
    reports={r['case']:r for r in load(root/'summary.json')}
    terminal={r['case']:r for r in load(root/'terminal.json')}
    main={r['case']:r for r in load(root/'separation.json')}
    records=[]
    if write:
        q.mkdir(parents=True,exist_ok=True)
        selected=set(profiles or PROFILES)
    else:
        assert profiles is None
        selected={x['case'].split('-centre-')[1] for x in load(q/'history.json')}
    assert 'main' in selected and selected<=set(PROFILES)
    for key in group():
        if key.split('-centre-')[1] not in selected:continue
        f=q/(key+'.json')
        if write:
            src=packet(key,load(root/'cases'/(key+'.json')),folder)
            dump(f,src)
        src=load(f)
        assert src['case']==key
        doc=assess(src,reports[key],terminal[key],root)
        if key in main:
            match=main[key]
            assert match['certified_to_end']
            first=doc['first_in_terminal_run']
            assert first is not None and first['step']==match['certificates'][0]['step']
            assert first['certificate']['lower_mm']==match['certificates'][0]['lower_mm']
            assert doc['last_10mm_abs_fork_N']==match['final_10mm_abs_fork_N']
        records.append(doc)
    assert len(records)==4*len(selected) and len(main)==4
    assert {p.stem for p in q.glob('*.json') if p.stem!='history'}=={r['case'] for r in records}
    if write:dump(q/'history.json',records)
    assert load(q/'history.json')==records
    for name,data in [('frames.csv',table(records)),('PIN.md',guide(records))]:
        f=q/name
        if write:f.write_text(data,encoding='utf8',newline='\n')
        assert f.read_text(encoding='utf8')==data
    print('Verified',len(records),'guarded runs and',sum(r['saved'] for r in records),'extension frames')
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--profiles',nargs='+',choices=PROFILES,help='complete groups to publish with --write')
    args=p.parse_args()
    build(args.write,profiles=args.profiles)
