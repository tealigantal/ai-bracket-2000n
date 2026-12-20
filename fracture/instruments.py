"""Causal averages of axial pushrod reactions for the prescribed-force camera.

The command is instantaneous. Forces reported by the solver are signed batch
means. They have a finite window, and the last batch may end after the stop.
"""
import csv
import io

import numpy as np

from .evidence import load,RESULT
from .force_ramp import ROOT
from .reaction import mean_response,COUNT

FOLDER=RESULT/'film'
FILE=FOLDER/'pushrod.csv'
WINDOWS=(1,2,4,8)


def batches(item):
    assert item['profile']=='rise' and not item['numerically_censored']
    src=ROOT/'cases'/(item['case']+'.csv')
    a=np.loadtxt(src,delimiter=',',skiprows=1)
    a=a[a[:,25]<=item['accepted_until_ms']]
    time=a[:,25]
    # Row 0 encodes no completed observation. Even a zero reaction needs evidence.
    data=[[0.,*[None for w in WINDOWS]]]+[[float(t),*[None for w in WINDOWS]] for t in time]
    for col,w in enumerate(WINDOWS,1):
        ends,values=mean_response(a,w)
        np.testing.assert_array_equal(ends,time[w-1:])
        for j,y in enumerate(values,w):
            data[j][col]=round(float(y),8)
    assert not any(time[:-1]>=time[1:])
    return a,data


def channels(force,names):
    cases={r['name']:r for r in load(ROOT/'summary.json') if r['profile']=='rise'}
    series=[batches(cases[n]) for n in names]
    records=[v for _,v in series]
    out=io.StringIO()
    write=csv.writer(out,lineterminator='\n').writerow
    write(['frame_zero_based','name','station_ms','finished','command_N','last_batch_end_ms',
           *(f'fork_{n}_batches_kN' for n in WINDOWS)])
    indexes=[]
    for j,row in enumerate(force):
        assert int(row['frame_zero_based'])==j
        indices=[]
        for n,(a,readings) in zip(names,series,strict=True):
            t=float(row[n+'_ms'])
            assert t<=cases[n]['accepted_until_ms']+1.e-8
            k=int(np.searchsorted(a[:,25],t,side='right'))
            indices.append(k)
            end,*vals=readings[k]
            assert end<=t and (k==len(a) or a[k,25]>t)
            write([j,n,t,row[n+'_finished'],row[n+'_applied_N'],end if k else '',*vals])
        indexes.append(indices)
    assert COUNT==4 and len(indexes)==1008 and not any(indexes[0])
    for i,(a,readings) in enumerate(series):
        assert indexes[-1][i]==len(a)
        # Independent check by trapezoid-free impulse accumulation over actual
        # batch durations, including each causally confirmed index in the movie.
        for k in set(q[i] for q in indexes):
            for w,y in zip(WINDOWS,readings[k][1:],strict=True):
                if k<w:
                    assert y is None
                    continue
                t0=a[k-w-1,25] if k>w else 0.
                dt=np.diff(np.r_[t0,a[k-w:k,25]])
                expected=float((-a[k-w:k,22]@dt)/(1000*sum(dt)))
                assert abs(expected-y)<1.e-6
    losses=[cases[n]['first_loss']['force_N']/1000. for n in names]
    return dict(windows=list(WINDOWS),series=records,indices=indexes,first=losses),out.getvalue()


def ligament(basis,names):
    """Three columns by four thickness layers, one strip on the -z side.

    Locate the strip by its reference geometry, on the y <= 75 side of the
    radial line at y = 75 mm. Keep neighboring columns out of its count.
    """
    out={}
    for n in names:
        mesh=basis['mesh'][n][1]
        events=basis['runs']['stroke'][n][1]
        targets=[]
        for part,outline,column in mesh['columns']:
            axis=sorted(-z for y,z in outline if y==75. and z<0.)
            if part==0 and len(axis)==2 and all(y<=75. for y,z in outline):
                targets.append((axis,column))
        targets.sort()
        assert [edge for edge,_ in targets]==[[7.1,13.4],[13.4,19.7],[19.7,26.]]
        assert all([(low,high) for _,low,high in group]==[(-6,-3),(-3,0),(0,3),(3,6)]
                   for _,group in targets)
        sequence=[group[j][0] for j in range(4) for _,group in targets]
        assert len(set(sequence))==12
        times={i:at for i,at,*_ in events['events']}
        assert len(times)==len(events['events'])
        # Test this observation against the independent full connectivity check.
        assert max(times[e] for e in sequence)==events['cut']
        out[n]=(sequence,times)
    assert len({tuple(v[0]) for v in out.values()})==1
    return out


def section(row,station,strip):
    ids,times=strip
    head=float(row['head_mm'])
    removed=sum(t<=head for t in times.values())
    assert removed==int(row[station+'_removed'])
    mask=sum(1<<i for i,e in enumerate(ids) if times[e]<=head)
    state=row[station+'_state']
    assert (mask==4095)==(state=='one_side_open')
    return [float(row[station+'_foot_kN']),removed,state,mask]


def extract():
    from .study import NAMES
    rows=csv.DictReader((FOLDER/'prescribed.csv').read_text(encoding='utf8').splitlines())
    return channels(rows,NAMES)
