"""Standalone, force-aligned comparison of the actual plateau histories."""
import argparse
from bisect import bisect_right
import csv
import io
import json
from pathlib import Path

import numpy as np

from .evidence import load
from .force_ramp import RAMP,ROOT
from .reaction import read as response
from .force_levels import HOLDS
from .ramp_guide import LABEL,NAMES,STOPS,tear,split

TARGET=ROOT/'hold.html'
MATRIX=ROOT/'hold_windows.csv'
GRIDS=ROOT/'hold_grids.csv'
NINE=ROOT/'hold_9ms.csv'
WINDOWS=(0.,5.,7.1,10.,16.,20.,60.)
HERE=Path(__file__).parent


def trace(row,grid=2):
    cap=row['cap_N']
    assert row['rate_N_ms']==200 and row['grid']==grid and row['offset_mm']==0
    assert row['hold_ms']==60
    start=cap/row['rate_N_ms']+RAMP/2
    stop=row['accepted_until_ms']-start
    assert stop<=60+1.e-8
    info=dict(key=row['case'],status=STOPS[row['status']],cut=row['numerically_censored'],
              t0=start,stop=round(stop,8))
    if stop<0 or info['cut']:return info
    data=np.loadtxt(ROOT/'cases'/(row['case']+'.csv'),delimiter=',',skiprows=1)
    t=data[:,25]-start
    z=data[:,1]
    assert np.all(np.diff(t)>0) and t[0]<0 and stop<=t[-1]+1.e-8
    samples=[(round(float(v),8),round(float(x),6))
             for v,x in zip(t,z,strict=True) if 0<v<stop]
    first=next(v['shoe_mm'] for v in row['levels'] if v['force_N']==cap)
    assert abs(first-float(np.interp(0,t,z)))<.00001
    samples.insert(0,(0.,first))
    last=160. if row['status']=='stroke' else float(np.interp(stop,t,z))
    samples.append((round(stop,8),round(last,6)))
    # Keep displacement markers at the event's actual recorded travel. The
    # damage onset provides a time but no exact displacement in a public case.
    def event(x):
        if not x:return None
        when=round(x['time_ms']-start,6)
        assert when<=stop+1.e-6
        if when>=0:
            assert abs(x['force_N']-cap)<.001
            if 'shoe_mm' in x and when<stop:samples.append((when,x['shoe_mm']))
        return when
    info.update(damage=event(row['first_damage']),loss=event(row['first_loss']),
                tear=event(tear(row)),split=event(split(row)))
    s=sorted(dict(samples).items())
    assert s[0][0]==0 and s[-1][0]==info['stop']
    assert all(np.isfinite(v) and x>=0 and v<=160.001 for x,v in s)
    return dict(**info,samples=s,fork=response(row,data))


def build():
    rows=[q for q in load(ROOT/'summary.json') if q['profile'] in HOLDS.values() and q['hold_ms']==60]
    groups={}
    for row in sorted(rows,key=lambda a:(a['cap_N'],NAMES.index(a['name']))):
        group=groups.setdefault(row['cap_N'],{})
        assert row['name'] not in group
        group[row['name']]=trace(row)
    assert all(list(groups[n])==list(NAMES) for n in (14000,15000))
    return dict(names=LABEL,levels=groups)


def slot(trace,t):
    """Censor incomplete intervals. A tear once observed remains in the history."""
    blank=dict(elapsed_ms='',shoe_mm='',reaction_at_ms='',fork_kN='',state_at_last='',
               earlier_stop='',tear_by_time='unknown',split_by_time='unknown')
    if not trace or trace['cut'] or trace['stop']<0:return blank
    h=min(t,trace['stop'])
    X,Z=zip(*trace['samples'])
    pos=float(np.interp(h,X,Z))
    i=bisect_right(trace['fork'],[h,float('inf')])-1
    assert i>=0
    stamp,q=trace['fork'][i]
    assert stamp<=h and (i+1==len(trace['fork']) or trace['fork'][i+1][0]>h)
    def seen(k):return trace[k] is not None and trace[k]<=h
    last='no_onset'
    for event in ('damage','loss','tear','split'):
        if seen(event):last=event
    def obs(k):
        return 'yes' if seen(k) else ('unknown' if h<t else 'no')
    return dict(elapsed_ms=h,shoe_mm=round(pos,6),reaction_at_ms=stamp,fork_kN=q,
                state_at_last=last,earlier_stop=int(h<t),tear_by_time=obs('tear'),split_by_time=obs('split'))


def windows(records):
    rows=[]
    for t in WINDOWS:
        for n,group in records['levels'].items():
            for k in NAMES:
                trace=group.get(k)
                rows.append(dict(window_ms=t,cap_N=n,name=k,case=trace['key'] if trace else '',
                                 **slot(trace,t)))
    return rows


def matrix(records):
    rows=windows(records)
    out=io.StringIO()
    f=csv.DictWriter(out,fieldnames=rows[0].keys(),lineterminator='\n')
    f.writeheader()
    f.writerows(rows)
    return out.getvalue()


def grid_matrix(times=WINDOWS):
    """Preserve the published observation times, including runs that stopped early."""
    from .fourth import PROFILES
    from .reaction import COUNT
    cases=load(ROOT/'summary.json')
    rows=[]
    for profile in ('hold15G1','hold15','hold15G3','hold15G4','pauseG1'):
        group=[r for r in cases if r['profile']==profile]
        if len(group)!=len(NAMES):continue
        assert {r['name'] for r in group}==set(NAMES)
        law=PROFILES[profile]
        for row in sorted(group,key=lambda r:NAMES.index(r['name'])):
            assert row['cap_N']==law.cap==15000 and row['grid']==law.grid
            info=trace(row,law.grid)
            refused=info['cut'] or info['stop']<0
            width=''
            batches=(1,2,4,8)
            assert COUNT==4
            if not refused:
                raw=np.loadtxt(ROOT/'cases'/(row['case']+'.csv'),delimiter=',',skiprows=1)
                assert np.all(np.diff(raw[:,0],prepend=0)==raw[0,0])
                end_times=np.round(raw[:,25]-info['t0'],8)
                diff=np.diff([a[0] for a in info['fork']])
                assert len(diff)>0 and np.allclose(diff,diff[0],rtol=0.,atol=2.e-8)
                width=round(COUNT*float(np.mean(diff)),7)
            for t in times:
                sample=slot(info,t)
                readings={f'fork_{count}_batches_kN':'' for count in batches}
                if refused:
                    assert sample['fork_kN']==sample['shoe_mm']==sample['elapsed_ms']==''
                    assert sample['tear_by_time']==sample['split_by_time']=='unknown'
                else:
                    assert sample['reaction_at_ms']<=sample['elapsed_ms']<=t
                    assert bool(sample['earlier_stop'])==(t>info['stop'])
                    end=int(np.searchsorted(end_times,sample['reaction_at_ms'],side='right'))
                    assert end>=max(batches) and end_times[end-1]==sample['reaction_at_ms']
                    for count,key in zip(batches,readings,strict=True):
                        readings[key]=round(float(-raw[end-count:end,22].mean()/1000),7)
                    assert abs(readings['fork_4_batches_kN']-sample['fork_kN'])<1.1e-7
                rows.append(dict(case=row['case'],name=row['name'],grid=row['grid'],
                    cap_N=law.cap,candidate_steps=getattr(law,'candidate_steps',64),
                    status=row['status'],withheld=int(refused),
                    stop_ms='' if refused else info['stop'],
                    at_2000_mm='' if refused else row['at_2000_mm'],
                    window_ms=t,reaction_window_ms=width,**sample,**readings))
    assert any(r['grid']==2 for r in rows)
    data=io.StringIO()
    writer=csv.DictWriter(data,fieldnames=rows[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return data.getvalue()


def page(records=None):
    data=json.dumps(records or build(),separators=(',',':'),allow_nan=False,ensure_ascii=False)
    assert '<' not in data
    return (HERE/'plateau.html').read_text(encoding='utf8').replace('/*DATA*/',data)


def save():
    records=build()
    TARGET.write_text(page(records),encoding='utf8',newline='\n')
    MATRIX.write_text(matrix(records),encoding='ascii',newline='\n')
    GRIDS.write_text(grid_matrix(),encoding='ascii',newline='\n')
    NINE.write_text(grid_matrix((9.,)),encoding='ascii',newline='\n')


def verify():
    records=build()
    assert TARGET.read_text(encoding='utf8')==page(records)
    assert MATRIX.read_text(encoding='ascii')==matrix(records)
    assert GRIDS.read_text(encoding='ascii')==grid_matrix()
    assert NINE.read_text(encoding='ascii')==grid_matrix((9.,))
    print('Verified all plateau plot positions and event markers')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    if args.write:save()
    verify()
