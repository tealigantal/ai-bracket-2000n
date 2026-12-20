"""Compare matched commanded forces on the way up and on the way back down."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path

import numpy as np

from .evidence import load
from .force_ramp import ROOT
from .ramp_guide import LABEL,NAMES
from .unload import KEY,LAW,REFERENCE

HERE=Path(__file__).parent
PAGE=ROOT/'rebound.html'
TABLE=ROOT/'rebound.csv'
FORCES=(0,500,1500,2000,5000,10000,14000)
FIELDS=('design','command_N','rise_ms','release_ms','rise_mm','release_mm',
        'difference_mm','zero_at_212_ms_mm','tail_312_to_332_ms_mean_mm','tail_range_mm','source')


def pair(value):
    if not 0<=value<=LAW.cap:raise ValueError('force outside programmed range')
    if value==0:start=0.
    elif value==LAW.cap:start=LAW.turn()-LAW.hold
    elif value>=1200:start=6.+value/LAW.rate
    else:
        lo,hi=0.,12.
        for _ in range(50):
            t=.5*(lo+hi)
            if float(LAW.target(t))<value:lo=t
            else:hi=t
        start=.5*(lo+hi)
    end=LAW.zero()-start
    assert 0<=start<=76. and 136.<=end<=212.
    np.testing.assert_allclose(LAW.target([start,end]),[value,value],rtol=0,atol=1.e-8)
    return start,end


def read(r):
    assert r['profile']==KEY and r['status']=='time' and not r['numerically_censored']
    assert r['common_ramp']['reference']==r['name']+'-'+REFERENCE and r['unload']
    path=ROOT/'cases'/(r['case']+'.csv')
    x=np.loadtxt(path,delimiter=',',skiprows=1,ndmin=2)
    t=np.r_[0.,x[:,25]]
    z=np.r_[0.,x[:,1]]
    assert np.all(np.diff(t)>0) and t[-2]<LAW.end()<=t[-1]
    np.testing.assert_allclose(LAW.target(t[1:]),x[:,19],rtol=0,atol=.00001)
    assert np.max(np.diff(t))<.241
    # Integrate the last 20 ms independently on the original batch intervals.
    a=np.maximum(t[:-1],LAW.end()-20.)
    b=np.minimum(t[1:],LAW.end())
    good=b>a
    a,b=a[good],b[good]
    left,right=np.interp(a,t,z),np.interp(b,t,z)
    v=r['unload']
    np.testing.assert_allclose(
        [float(np.dot((left+right)/2,b-a)/20.),np.ptp(np.r_[left,right]),
         np.interp(212.,t,z),np.interp(136.,t,z)],
        [v['tail_mean_mm'],v['tail_range_mm'],v['at_zero_mm'],v['before_unload_mm']],
        rtol=0,atol=.00000051)
    # Keep the exact batch coordinates. Clip only the right-hand display end.
    return dict(name=r['name'],label=LABEL[r['name']],t=t.tolist(),z=z.tolist(),
                tail=v['tail_mean_mm'],span=v['tail_range_mm'],zero=v['at_zero_mm'],
                rebound=v['recovered_mm'],file=path.relative_to(ROOT).as_posix())


def make():
    rows={r['name']:r for r in load(ROOT/'summary.json') if r['profile']==KEY}
    assert set(rows)==set(NAMES)
    series=[read(rows[n]) for n in NAMES]
    return dict(series=series,forces=list(FORCES),fields=list(FIELDS))


def csv_text(data):
    out=StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow(FIELDS)
    for f in FORCES:
        a,b=pair(f)
        for s in data['series']:
            up,down=np.interp([a,b],s['t'],s['z'])
            w.writerow([s['name'],f,*[f'{q:.7f}' for q in
                         (a,b,up,down,down-up,s['zero'],s['tail'],s['span'])],s['file']])
    return out.getvalue()


def html(data):
    txt=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert '<' not in txt
    return (HERE/'rebound.html').read_text(encoding='utf8').replace('__VALUES__',txt)


def build(write=False):
    data=make()
    for path,content in ((PAGE,html(data)),(TABLE,csv_text(data))):
        if write:path.write_text(content,encoding='utf8',newline='\n')
        else:assert path.read_text(encoding='utf8')==content
    print('Verified four unloading histories and',len(FORCES)*4,'matched force pairs')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    a=cli.parse_args()
    build(a.write)
