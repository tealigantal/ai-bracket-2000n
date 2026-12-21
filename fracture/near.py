"""Compare a prior G2 force split with the same two plateaus on finer meshes."""
import argparse
import csv
import io

import numpy as np

from . import near_driver as driver
from . import reach
from . import ramp_evidence as evidence
from .evidence import load,dump
from .ramp_guide import LABEL,NAMES,PARTS,STOPS,tear

ROOT=reach.ROOT/'levels'
CASES=ROOT/'cases'
AT=16.


def alignment(d,rows,p,u):
    """Match the common loading history through the last complete batch before the hold."""
    source=evidence.FOLDER/(d['name']+'-'+p.reference+'.json')
    earlier=load(source)
    assert earlier['dt_ms']==d['dt_ms'] and earlier['name']==d['name']
    ref=driver.fourth.PROFILES[p.reference]
    assert p.config(d['name'])==ref.config(d['name']) and p.rate==ref.rate
    assert earlier['inputs']==driver.rig.signature(ref,d['name']) and earlier['profile']==p.reference
    full=np.loadtxt(source.with_suffix('.csv'),delimiter=',',skiprows=1)
    start=p.end()-p.hold
    assert start==p.cap/p.rate+driver.rig.RAMP/2 and p.hold==60
    length=int(np.searchsorted(full[:,25],start,'right'))
    assert 0<length<len(full)
    n=min(length,len(rows))
    assert n>0 and (n==length or d['status'] in evidence.NUMERIC)
    idx=np.r_[0:21,23:26]
    np.testing.assert_array_equal(rows[:n,idx],full[:n,idx])
    diff=np.abs(rows[:n,21:23]-full[:n,21:23]).max(0)
    step=int(full[n-1,0])
    for field,k in [('onset',1),('losses',1),('changes',0)]:
        def cut(doc):return [e for e in doc[field] if e[k]<=step]
        assert cut(earlier)==cut(d)
    lookup=dict(zip(d['snapshot_steps'],u,strict=True))
    count=0
    for t,v in zip(earlier['snapshot_steps'],reach.coordinates(earlier),strict=True):
        if t>step:continue
        np.testing.assert_array_equal(lookup[t],v)
        count+=1
    return dict(reference=source.stem,matched_to_last_batch=n==length,plateau_ms=start,
                batches=n,step=step,through_ms=float(full[n-1,25]),columns=len(idx),
                identical_snapshots=count,max_body_difference_N=round(float(diff[0]),8),
                max_fork_difference_N=round(float(diff[1]),8))


def study(path):
    item=reach.assess_with(path,driver.LAWS,alignment)
    ev=item['events']
    name=ev['name']
    key=driver.label(ev['grid'],ev['cap_N'])
    assert path.stem==name+'-'+key
    return dict(name=name,law=key,mode='extended',**item)


def existing(cap,grid,name,folder):
    if cap==15000:
        law={2:'beyond15',3:'waitG3',4:'waitG4'}[grid]
    else:
        assert grid==2
        law='beyond'+str(cap)
    return next(r for r in folder if r['law']==law and r['name']==name)


def point(item,file):
    r=item['events']
    assert r['hold_ms']==60 and r['offset_mm']==0 and r['rate_N_ms']==200
    ok=item['eligible']
    t0=r['cap_N']/200+driver.rig.RAMP/2
    first=r['first_loss'] if ok else None
    side=tear(r) if ok else None
    witness=item['first_sustained'] if ok else None
    def since(x):return round(float(x['time_ms']-t0),6) if x else ''
    assert not witness or witness['force_N']==r['cap_N']
    last=r['last_complete'] if ok else None
    link=file.relative_to(ROOT.parent.parent)
    result=dict(case=item['case'],name=item['name'],cap_N=r['cap_N'],grid=r['grid'],
                used=int(ok),stop=r['status'],start_ms=t0,first_loss_ms=since(first),
                first_components='+'.join(r['first_parts']) if first else '',
                tear_ms=since(side),release_ms=since(witness),
                pin_lost_at_release=witness['lost_pin_cells'] if witness else '',
                arm_break_ms=since(r['paths']['arm_span']) if ok else '',
                observed_ms=round(r['accepted_until_ms']-t0,6) if ok else '',
                last_full_ms=since(last),last_shoe_mm=last['shoe_mm'] if ok else '',
                clock_ms=AT,batch_ms='',shoe_at_clock_mm='',fork_1_N='',fork_2_N='',
                fork_4_N='',fork_8_N='',loss_count='',torn_at_clock='',certified_at_clock='',
                source=link.as_posix())
    if not ok:return result
    rows=np.loadtxt(file,delimiter=',',skiprows=1)
    assert file.stem==r['case']
    # No extrapolation past a stop. Use the earlier whole batch at the selected time.
    if r['accepted_until_ms']<t0+AT:return result
    j=int(np.searchsorted(rows[:,25],t0+AT,'right'))-1
    if j<7 or rows[j,0]>last['step']:return result
    step=int(rows[j,0])
    assert rows[j,19]==r['cap_N'] and rows[j,25]<=t0+AT
    if j+1<len(rows):assert t0+AT<rows[j+1,25]
    assert rows[j-7,25]>=t0
    result.update(batch_ms=round(float(rows[j,25]-t0),6),shoe_at_clock_mm=round(float(rows[j,1]),5),
                  loss_count=int(rows[j,7]),torn_at_clock=int(bool(side and side['step']<=step)),
                  certified_at_clock=int(bool(witness and witness['step']<=step)))
    for n in (1,2,4,8):
        result[f'fork_{n}_N']=round(float(-np.mean(rows[j-n+1:j+1,22])),4)
    return result


def groups(grids,g4_at_14500_only=False):
    """Publish whole four-design groups. Missing individual designs are never optional."""
    assert list(grids) in ([],[3],[3,4])
    if g4_at_14500_only:assert 4 in grids
    return [(g,cap) for g in grids for cap in driver.CAPS
            if not (g4_at_14500_only and (g,cap)==(4,14750))]


def report(grids,new,g4_at_14500_only=False):
    base={g:load((reach.ROOT/part)/'summary.json') for g,part in
          [(2,''),(3,'fine'),(4,'fourth')] if g==2 or g in grids}
    extra={r['case']:r for r in new}
    active=groups(grids,g4_at_14500_only)
    assert set(extra)=={name+'-'+driver.label(g,n) for g,n in active for name in NAMES}
    assert len(extra)==len(new)
    output=[]
    for cap in (*driver.CAPS,15000):
        for name in NAMES:
            for g in base:
                if g==2 or cap==15000:
                    row=existing(cap,g,name,base[g])
                    folder={2:reach.ROOT,3:reach.ROOT/'fine',4:reach.ROOT/'fourth'}[g]
                    if row.get('mode') in ('earlier_stop','previous_full_duration'):folder=evidence.ROOT
                else:
                    if (g,cap) not in active:continue
                    row=extra[name+'-'+driver.label(g,cap)]
                    folder=ROOT
                x=point(row,folder/'cases'/(row['case']+'.csv'))
                assert x['cap_N']==cap and x['grid']==g
                output.append(x)
    text=io.StringIO()
    w=csv.DictWriter(text,fieldnames=list(output[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(output)
    lines=['# 14.50、14.75 和 15.00 kN，换网格还会出现同一分组吗','',
           '各次试验都从未损伤状态开始，正踩，平滑起步 12 ms 后每毫秒加力 200 N。达到目标后开始计时，'
           '最多保持 60 ms。到行程上限或触发保护时提前停止。原稿、材料和安装方式不变。','',
           '[逐项读数和反力时间窗](comparison.csv) · [新增分离记录](planes.csv) · '
           '[相同加载段核对](summary.json) · [方法和适用范围](../../../../FRACTURE.md#加密网格复核两个保持力)','',
           '事件时间单位为毫秒。分离指首次获得持续分离证据。反力取达到目标后第 16 ms 之前的末四个完整批次平均，单位 kN。'
           '没有足够记录时留空。点击工位查看原始时间轴。','']
    if g4_at_14500_only:
        lines+=['**本轮只追加了 G4 的 14.50 kN 组。** 14.75 kN 的 G4 没有启动，表中仅列 G2、G3。'
                '15.00 kN 的 G4 来自之前已完成的独立对照。','']
    for cap in (*driver.CAPS,15000):
        lines+=[f'## {cap/1000:.2f} kN','',
                '|原稿与网格|最先失效部件|首个失效|单侧撕穿|确认销分离|16 ms 时推杆反力|整臂断开|停止原因与观察时长|',
                '|---|---|---:|---:|---:|---:|---|---|']
        for v in output:
            if v['cap_N']!=cap:continue
            title=f"[{LABEL[v['name']]} · G{v['grid']}](../../{v['source']})"
            stop=STOPS[v['stop']]
            if not v['used']:
                lines.append('|'+title+'|—|—|—|—|—|—|'+stop+'，不判读|')
                continue
            def t(field):
                x=v[field]
                if x=='':return '未确认' if field=='release_ms' else '未见'
                return f'{x:.2f}'
            part='、'.join(PARTS[k] for k in v['first_components'].split('+') if k) or '未见'
            f='—' if v['fork_4_N']=='' else f"{v['fork_4_N']/1000:.2f}"
            split='未见' if v['arm_break_ms']=='' else '断开'
            when=t('release_ms')+(' †' if v['pin_lost_at_release'] else '')
            end=f"{stop} · {v['observed_ms']:.2f}"
            lines.append('|'.join(['',title,part,t('first_loss_ms'),t('tear_ms'),when,f,split,end,'']))
        lines.append('')
    lines+=['未见与未确认只涵盖各自有效观察时间。未达到 100 mm 时没有整销分离检查。'
            '† 表示推杆销本身也有单元退出，分离只指剩余销体，见 CSV 对应列。'
            '程序到时表示已完成保持段。某档先出现失效不能当作真实车辆的极限，也不保证随力单调变化。','']
    return text.getvalue(),'\n'.join(lines)


def build(write=False,grids=None,g4_at_14500_only=False):
    driver.check()
    if grids is None:
        grids=[g for g in driver.GRIDS if any(CASES.glob('*G'+str(g)+'.json'))]
    assert list(grids) in ([3],[3,4])
    for g in grids:driver.prerequisites(g)
    if not write and 4 in grids and not any(CASES.glob('*-level14750G4.json')):
        g4_at_14500_only=True
    planned=[n+'-'+driver.label(g,cap) for g,cap in groups(grids,g4_at_14500_only) for n in NAMES]
    if write:
        inputs=[reach.WORK/(k+'.npz') for k in planned]
        assert all(p.is_file() for p in inputs)
        for p in inputs:evidence.write(p,CASES,driver.LAWS)
    assert set(planned)=={p.stem for p in CASES.glob('*.json')}=={p.stem for p in CASES.glob('*.csv')}
    items=[study(CASES/(k+'.json')) for k in planned]
    csv_text,page=report(grids,items,g4_at_14500_only)
    if write:dump(ROOT/'summary.json',items)
    assert items==load(ROOT/'summary.json')
    for p,s in [(ROOT/'LEVELS.md',page),(ROOT/'comparison.csv',csv_text),
                (ROOT/'planes.csv',reach.plane_table(items)),
                (ROOT/'events.csv',evidence.summary([r['events'] for r in items]))]:
        if write:p.write_text(s,encoding='utf8',newline='\n')
        assert p.read_text(encoding='utf8')==s
    print(len(items),'additional levels,',sum(len(x['frames']) for x in items),'full poses,',
          sum(x['check']['batches'] for x in items),'shared loading batches')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--grids',type=int,nargs='+',choices=driver.GRIDS)
    p.add_argument('--g4-at-14500-only',action='store_true')
    a=p.parse_args()
    build(a.write,a.grids,a.g4_at_14500_only)
