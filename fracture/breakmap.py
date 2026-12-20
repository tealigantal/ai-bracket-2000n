"""Match three displacement-control meshes by actual head travel. No new solve."""
import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np

from . import gap_history as history
from .cinema import array
from .evidence import load,experiment_hash
from .model import PARTS
from .payload import pack,skin
from .series import Config,travel
from .topology import geometry

HERE=Path(__file__).parent
ROOT=history.PUBLIC/'comparison'
PAGE=ROOT/'inspect.html'
MEASURES=ROOT/'values.csv'
GRIDS=('coarse','main','fine')
LOW,HIGH,STILL=1640,2340,2300  # 0.1 mm ticks, for illustration only
WINDOW=10
DIV=10
UNIT=.01
MARK='<script id="trials" type="application/json">'


def poses(key,doc,m,part,cfg,saved,encoded=None):
    """Retain all 3 axes. Cross-check X/Z against the independently published pin history."""
    steps=np.array(history.frame_numbers(doc))
    dt=doc['dt_ms']
    h=travel(steps*dt,cfg)
    assert saved['case']==key and saved['steps']==steps.tolist() and saved['inputs']==doc['inputs']
    assert saved['unit_mm']==UNIT and h[0]<LOW/DIV and h[-1]>HIGH/DIV and np.all(np.diff(h)>0)
    # Never use a geometric guard's triggering batch, even as an interpolation endpoint.
    rows={int(r[0]):r for r in doc['diagnostics']}
    count=int(np.searchsorted(h,HIGH/DIV))+1
    assert steps[count-1]<max(rows) and h[count-1]>=HIGH/DIV
    if encoded is None:
        with np.load(history.SOURCE/(key+'-frames.npz'),allow_pickle=False) as ar:
            assert ar['digest'].item()==doc['inputs']
            np.testing.assert_array_equal(ar['steps'],steps)
            u=ar['u'][:count].astype(float)
        q=np.rint(u/UNIT).astype(np.int32)
        np.testing.assert_allclose(q*UNIT,u,rtol=0,atol=.0050001)
        diff=np.diff(q,axis=0,prepend=np.zeros_like(q[:1]))
        assert np.max(np.abs(diff))<32767
        encoded=pack(diff.transpose(2,0,1).astype('<i2'))
    raw=array(encoded,'<i2').reshape(3,count,len(m.xyz)).transpose(1,2,0)
    x=raw.cumsum(0,dtype=np.int32)
    assert np.abs(x).max()<50000
    ids=history.nodes(m,part)
    public=array(saved['delta'],saved['dtype']).reshape(2,len(steps),len(ids))
    px=public[:,:count].transpose(1,2,0).cumsum(0,dtype=np.int64)
    np.testing.assert_array_equal(x[:,ids][:,:,[0,2]],px)
    weights=m.weights(0)
    labels=np.array(list(weights))-1
    patch=np.array(list(weights.values()))@(x[:,labels].astype(float)*UNIT)
    np.testing.assert_allclose(patch,[[rows[s][k] for k in (17,18,1)] for s in steps[:count]],
                               rtol=0,atol=.0051)
    for loc in ('left','right'):
        assert not x[:,np.asarray(list(m.bounds[loc]))-1].any()
    assert not x[:,np.asarray(list(m.bounds['fork']))-1,2].any()
    return h[:count].tolist(),steps[:count].tolist(),encoded


def trace(doc,path,part,cfg):
    """Use means over the preceding 1 mm, never the next bin."""
    with path.open(encoding='utf8') as f:
        assert next(csv.reader(f))==['head_end_mm','shoe_mean_mm','foot_mean_N','body_mean_N','fork_mean_N']
        curve=np.loadtxt(f,delimiter=',')
    np.testing.assert_allclose(curve[:HIGH,0],np.arange(1,HIGH+1)/DIV,rtol=0,atol=1.e-7)
    times=np.zeros(len(part))
    ranks=np.zeros(len(part),dtype=int)
    for eid,step,*_ in doc['deleted']:
        assert 1<=eid<=len(part) and step>1 and not times[eid-1]
        times[eid-1]=float(travel((step-1)*doc['dt_ms'],cfg))
        # The first visible tick at or after the deletion. Do not round to nearest.
        ranks[eid-1]=int(np.ceil(times[eid-1]*DIV))
        assert (ranks[eid-1]-1)/DIV<times[eid-1]<=ranks[eid-1]/DIV
    per_part=[np.sort(times[(times>0)&(part==k)]) for k in range(len(PARTS))]
    fields=[]
    for tick in range(LOW,HIGH+1):
        samples=curve[tick-WINDOW:tick]
        assert len(samples)==WINDOW
        shoe,foot,fork=np.mean(samples[:,[1,2,4]],axis=0)
        end=tick/DIV
        lost=[int(x.searchsorted(end,'right')) for x in per_part]
        fields.append([end,round(float(shoe),5),round(float(foot),5),round(float(-fork),5),*lost])
    first=[round(float(d[0]),5) if len(d) and d[0]<=HIGH/DIV else None for d in per_part]
    return ranks,first,fields


def binary(a,t,original):
    data=a.astype(t)
    if original is None:return pack(data)
    np.testing.assert_array_equal(array(original,t).reshape(data.shape),data)
    return original


def trial(key,root=history.PUBLIC,existing=None,saved=None):
    cfg=history.group()[key]
    assert cfg.grid in (1,2,3) and cfg.speed==2 and cfg.offset==0 and cfg.sliding==6
    path=root/'cases'/(key+'.json')
    doc=load(path)
    assert cfg==Config(**doc['config']) and doc['case']==key
    assert doc['inputs']==experiment_hash(cfg,300) and doc['upper_mm']==300
    assert doc['status'] in ('travel_limit','crossed_fork') and not doc['guard']['statistics']['failure_mask']
    m,part,_=geometry(cfg.name,cfg.grid)
    if saved is None:saved=load(root/history.SUBJECT/(key+'.json'))
    def prior(k):
        return existing[k] if existing is not None else None
    h,steps,data=poses(key,doc,m,part,cfg,saved,prior('motion'))
    ranks,first,values=trace(doc,path.with_suffix('.csv'),part,cfg)
    # All exposed faces plus just the internal faces that can open in this window.
    removed=set(np.flatnonzero((ranks>0)&(ranks<=HIGH)).tolist())
    ids,faces=skin(m,part,removed)
    faces=faces[faces[:,5]>=-1]
    assert np.max(ids)<32767 and len(part)<32767 and len(m.xyz)<32767
    pivot=np.unique(m.cells[part==4])
    shaft=np.unique(m.cells[part==5])
    element=min((r for r in doc['deleted'] if r[0]-1 in removed),key=lambda r:(r[1],r[0]),default=None)
    focus=None
    if element:
        cell=element[0]-1
        focus=dict(eid=element[0],part=int(part[cell]),nodes=m.cells[cell].tolist())
        assert ranks[cell]==min(ranks[ranks>0])
    blob=dict(key=key,focus=focus,grid=cfg.grid,cells=len(part),n=len(m.xyz),first=first,
              inputs=doc['inputs'],times=h,steps=steps,motion=data,values=values)
    for field,a,t in [('base',m.xyz,'<f4'),('part',part,'u1'),('faces',faces,'<i2'),
                      ('ids',ids,'<i2'),('when',ranks,'<i4'),('shaft',shaft,'<i2'),
                      ('pivot',pivot,'<i2')]:
        blob[field]=binary(a,t,prior(field))
    return blob


def chart(trials):
    buf=io.StringIO()
    w=csv.writer(buf,lineterminator='\n')
    w.writerow(['case','grid','head_end_mm','shoe_mean_mm','foot_mean_N','pushrod_compression_mean_N',
                *['lost_'+p for p in PARTS]])
    for t in trials:
        for row in t['values']:w.writerow([t['key'],t['grid'],*row])
    return buf.getvalue()


def content(trials):
    view=(HERE/'breakmap.html').read_text(encoding='utf8')
    scripts='\n'.join((HERE/f).read_text(encoding='utf8') for f in ('project.js','breakmap.js'))
    data=dict(names=list(history.NAMES),labels=history.LABEL,parts=list(PARTS),
              low=LOW,high=HIGH,still=STILL,div=DIV,unit=UNIT,trials=trials)
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert '</script' not in payload and '</script' not in scripts
    assert MARK+'@@DATA@@</script>' in view
    return view.replace('@@DATA@@',payload).replace('@@SCRIPT@@',scripts)


def verify(write=False):
    if write:
        ROOT.mkdir(parents=True,exist_ok=True)
        before=[None]*12
    else:
        page=PAGE.read_text(encoding='utf8')
        doc=json.loads(page.split(MARK)[1].split('</script>',1)[0])
        before=doc['trials']
    keys=[n+'-centre-'+g for n in history.NAMES for g in GRIDS]
    runs=[trial(k,existing=t) for k,t in zip(keys,before,strict=True)]
    for target,contents in [(PAGE,content(runs)),(MEASURES,chart(runs))]:
        if write:target.write_text(contents,encoding='utf8',newline='\n')
        assert target.read_text(encoding='utf8')==contents
    print(len(runs),'matched grid traces,',sum(len(t['values']) for t in runs),'rows,',
          sum(len(t['times']) for t in runs),'bracketing poses')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    verify(cli.parse_args().write)
