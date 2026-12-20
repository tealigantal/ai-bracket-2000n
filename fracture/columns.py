"""Locate erased bricks on the actual undeformed pin and lever grids.

The same x-z polygon can correspond to several bricks along y. Keep all
element numbers, depths, and deletion steps. Never infer a tear from colour.
"""
import argparse
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from .evidence import RESULT,load
from .fourth import PROFILES
from .series import Config,travel
from .topology import geometry

HERE=Path(__file__).parent
PAGE=RESULT/'hull'/'columns.html'
LABELS={'doubao':'豆包','qwen':'Qwen','deepseek':'DeepSeek','kimi':'Kimi'}
SETS={'stroke':('coarse','main','fine'),'rise':('coarse','rise','fine'),
      'keep':('hold15G1','hold15','hold15G3'),
      'rise16':('rapidG1','rise','fine'),'keep16':('pauseG1','hold15','hold15G3'),
      'rise4':('rise','fine','g4'),'keep4':('hold15','hold15G3','hold15G4')}
BOUNDS=(49,101,-26,26)


@lru_cache(maxsize=16)
def projection(name,g):
    m,p,_=geometry(name,g)
    # Keep the 52 x 52 mm square about the output hole at the same scale.
    x=m.xyz[m.cells,0]
    zone=np.isin(p,[0,5])&(x.max(axis=1)>49+1.e-7)&(x.min(axis=1)<101-1.e-7)
    box={}
    for i in np.flatnonzero(zone):
        pts=np.round(m.xyz[m.cells[i]],6)
        poly=tuple(sorted(set(zip(pts[:,0].tolist(),pts[:,2].tolist()))))
        assert len(poly)==4
        a,b=min(pts[:,1]),max(pts[:,1])
        assert set(pts[:,1])=={a,b} and b>a
        box.setdefault((int(p[i]),poly),[]).append([int(i)+1,float(a),float(b)])
    cols=[]
    for (part,poly),ids in box.items():
        q=np.array(poly)
        x,z=(q-q.mean(axis=0)).T
        order=np.argsort(np.arctan2(z,x))
        ids.sort(key=lambda v:v[1])
        assert len(ids)==(2 if part==0 else 8)*g
        assert all(a[2]==b[1] for a,b in zip(ids,ids[1:]))
        assert ids[0][1]==-ids[-1][2]==(-6 if part==0 else -15)
        cols.append([part,q[order].tolist(),ids])
    assert sum(len(v[2]) for v in cols)==int(zone.sum())
    return dict(total=len(p),columns=cols)


def record(mode,name,g,profile,r,root):
    if mode.endswith('16'):mode=mode[:-2]
    if mode.endswith('4'):mode=mode[:-1]
    key=r['case']
    assert r['grid']==g
    source=root/'cases'/(key+'.json')
    d=load(source)
    step=d['dt_ms']
    if mode=='stroke':
        config=Config(**d['config'])
        assert config.sliding==6 and config.grid==g and config.offset==0
        # A deletion is recorded on increment j, whose applied state
        # was evaluated at (j-1)*dt. Match both original evidence formats.
        def scale(j):return float(travel((j-1)*step,config))
        raw=d['deleted']
        end=r['end_head_mm']
        stopped=r['status']!='travel_limit'
        count=r['cut_count']
    else:
        law=PROFILES[profile]
        assert r['rate_N_ms']==200 and r['offset_mm']==0 and r['cap_N']==law.cap
        def scale(j):return (j-1)*step-81. if mode=='keep' else float(law.target((j-1)*step))/1000.
        raw=d['losses']
        end=r['accepted_until_ms']-81. if mode=='keep' else r['observed_N']/1000.
        stopped=bool(r['numerically_censored'])
        count=r['deleted']
    if stopped:
        # Retain the mesh for inspection. None of the interrupted trajectory
        # is admissible in the visual comparison, even before its stop.
        return dict(first=None,cut=None,span=None,pin=None,events=[],outside=[],
                    end=round(end,7),stopped=True,source=source.relative_to(RESULT).as_posix())
    def marker(e):
        if e is None:return None
        v=scale(e['step'])
        if mode=='stroke':assert abs(e['trigger_head_mm']-v)<.000051
        if mode=='rise':assert abs(e['force_N']/1000-v)<.000002
        if mode=='keep':assert abs(e['time_ms']-81-v)<.000002
        return round(v,7)
    events=sorted([int(eid),round(scale(j),7),int(j)] for eid,j,*_ in raw if scale(j)<=end+1.e-7)
    assert len(events)==len(set(e[0] for e in events))
    if not stopped and mode!='stroke':assert len(events)==count
    model=projection(name,g)
    targets={i for _,_,col in model['columns'] for i,*_ in col}
    first=min((e[1] for e in events),default=None)
    expected=marker(r['first_loss'])
    if expected is not None and expected<=end+1.e-7:assert first==expected
    def seen(*ks):
        vals=[marker(r['paths'][k]) for k in ks if r['paths'][k]]
        return min((x for x in vals if x<=end+1.e-7),default=None)
    cut=seen('negative_z','positive_z')
    span=seen('arm_span')
    if cut is not None:assert first is not None and first<=cut
    assert all(1<=e[0]<=model['total'] for e in events)
    return dict(first=first,cut=cut,span=span,pin=seen('output_pin'),events=events,
                outside=[e[0] for e in events if e[0] not in targets],end=round(end,7),
                stopped=stopped,source=source.relative_to(RESULT).as_posix())


def ready():
    path=RESULT/'hull'/'summary.json'
    if not path.is_file():return False
    ids={r['case'] for r in load(path)}
    return all(n+'-centre-'+p in ids for n in LABELS for p in SETS['stroke'])


def make(only=None):
    # The taper outside the hole differs on Qwen's upper arm.
    # Keep the coordinates and connectivity of each submission.
    meshes={n:[projection(n,g) for g in (1,2,3)] for n in LABELS}
    runs={}
    for mode,profiles in SETS.items():
        if only and mode not in only:continue
        root=RESULT/('hull' if mode=='stroke' else 'ramp')
        if not (root/'summary.json').exists():continue
        rows={row['case']:row for row in load(root/'summary.json')}
        keys={n:[n+('-centre-' if mode=='stroke' else '-')+p for p in profiles] for n in LABELS}
        if any(k not in rows for names in keys.values() for k in names):continue
        start=2 if mode.endswith('4') else 1
        if start==2:
            for n in LABELS:
                if len(meshes[n])==3:meshes[n].append(projection(n,4))
        runs[mode]={n:[record(mode,n,g,p,rows[k],root) for g,(p,k) in enumerate(zip(profiles,ks),start)]
                    for n,ks in keys.items()}
    assert 'stroke' in runs
    assert all([m['total'] for m in ms]==[1848,8424,22608,47280][:len(ms)] for ms in meshes.values())
    return dict(mesh=meshes,labels=LABELS,runs=runs,box=BOUNDS)


def page():
    data=json.dumps(make(),ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert '<' not in data
    template=(HERE/'columns.html').read_text(encoding='utf8')
    return template.replace('__DATA__',data).replace('__SCRIPT__',(HERE/'columns.js').read_text(encoding='utf8'))


def verify():
    assert PAGE.read_text(encoding='utf8')==page()
    print('Recomputed grid projection, layer ranges and eroded cell positions')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--write',action='store_true')
    a=cli.parse_args()
    if a.write:PAGE.write_text(page(),encoding='utf8',newline='\n')
    verify()
