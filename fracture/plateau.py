"""Standalone, force-aligned comparison of the actual plateau histories."""
import argparse
import json
from pathlib import Path

import numpy as np

from .evidence import load
from .force_ramp import RAMP,ROOT
from .reaction import read as response
from .force_levels import HOLDS
from .ramp_guide import LABEL,NAMES,STOPS,tear,split

TARGET=ROOT/'hold.html'
HERE=Path(__file__).parent


def trace(row):
    cap=row['cap_N']
    assert row['rate_N_ms']==200 and row['grid']==2 and row['offset_mm']==0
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


def page():
    data=json.dumps(build(),separators=(',',':'),allow_nan=False,ensure_ascii=False)
    assert '<' not in data
    return (HERE/'plateau.html').read_text(encoding='utf8').replace('/*DATA*/',data)


def verify():
    assert TARGET.read_text(encoding='utf8')==page()
    print('Verified all plateau plot positions and event markers')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    if args.write:TARGET.write_text(page(),encoding='utf8',newline='\n')
    verify()
