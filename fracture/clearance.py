"""Output-pin separation certificate and data for the auxiliary travel replay."""
import base64
import gzip
import json
import math
from pathlib import Path
import re

import numpy as np
from scipy.spatial import ConvexHull

from bench import OFFICIAL
from geometry import FACES
from .evidence import RESULT, dump, load, rolling
from .series import Config, source_digest, travel
from .overtravel import extended_digest
from .payload import pack
from .topology import geometry

TARGET=RESULT/'extended'
HERE=Path(__file__).parent


def bounds(a,b,n):
    n=np.asarray(n,float)
    n=n/np.linalg.norm(n)
    return float((a@n).max()),float((b@n).min())


def plane(a,b):
    """Return a positive lower bound or no certificate. Use all surviving nodes."""
    aa,bb=ConvexHull(a),ConvexHull(b)
    n=np.vstack([aa.equations[:,:2],-bb.equations[:,:2]])
    d=(b[bb.vertices]@n.T).min(axis=0)-(a[aa.vertices]@n.T).max(axis=0)
    if d.max()<=.02:return None
    direction=n[np.argmax(d)].round(8).tolist()
    left,right=bounds(a,b,direction)
    # Quantising each endpoint changes a projection by <= sqrt(2)*0.005 mm.
    lower=math.floor((right-left-.015)*100)/100
    if lower<=0:return None
    return dict(unit_xz=direction,plane_mm=round((left+right)/2,5),lower_mm=lower)


def panels(m,parts):
    # Actual positive-y material faces at y=0. Geometry is shown in x,z.
    take=np.flatnonzero((m.centres[:,1]>0)&np.isin(parts,[0,1,4,5]))
    x=m.xyz[:,1]
    out=[]
    for face in FACES:
        ids=m.cells[take][:,face]
        keep=(x[ids]==0).all(axis=1)
        out.extend([list(map(int,[owner,parts[owner],*nodes]))
                    for owner,nodes in zip(take[keep],ids[keep],strict=True)])
    return np.array(sorted(out),dtype='<u2')


def read_file(name):
    key=name+'-centre-main'
    path=TARGET/'cases'/key
    d=load(path.with_suffix('.json'))
    cfg=Config(**d['config'])
    assert cfg.grid==2 and cfg.sliding==2 and cfg.offset==0
    with np.load(Path('work/ring')/(key+'-frames.npz')) as base, \
         np.load(Path('work/extended')/(key+'-frames.npz')) as ext:
        assert source_digest(cfg)==base['digest'].item()
        assert extended_digest(cfg)==ext['digest'].item()==d['inputs']
        assert base['steps'][-1]==ext['steps'][0]
        np.testing.assert_allclose(base['u'][-1],ext['u'][0],atol=1e-5)
        it=np.r_[0,base['steps'],ext['steps'][1:]].astype(int)
        # All nodes are retained, including both outer surfaces and the pin ends.
        all_u=np.concatenate([base['u'],ext['u'][1:]]).astype(float)
        y=np.rint(all_u[:,:,1]*100).astype(np.int64)
        dy=np.diff(y,axis=0,prepend=np.zeros_like(y[:1]))
        assert np.max(abs(dy))<32767
        u=all_u[:,:,[0,2]]
        u=np.rint(u*100).astype(np.int64)
        dp=np.diff(u,axis=0,prepend=np.zeros_like(u[:1]))
        if np.max(np.abs(dp))>=32767:raise ValueError('Displacement delta overflow')
    return it,np.concatenate([np.zeros_like(u[:1]),u]),dp.astype('<i2'),dy.astype('<i2')


def history(curve):
    foot=rolling(curve[:,2],10)
    fork=rolling(-curve[:,4],10)
    foot[:9]=np.cumsum(curve[:9,2])/np.arange(1,10)
    fork[:9]=np.cumsum(-curve[:9,4])/np.arange(1,10)
    return foot,fork


def summarize(name,it,u,target=TARGET):
    key=name+'-centre-main'
    m,parts,_=geometry(name,2)
    trace=target/'cases'/key
    d=load(trace.with_suffix('.json'))
    r=next(row for row in load(target/'summary.json') if row['case']==key)
    t=d['dt_ms']
    cfg=Config(**d['config'])
    dead=np.zeros(len(m.cells),int)
    for eid,k,*_ in d['deleted']:dead[eid-1]=k
    diag={int(v[0]):v for v in d['diagnostics']}
    curve=np.loadtxt(trace.with_suffix('.csv'),delimiter=',',skiprows=1)
    foot,fork=history(curve)
    xz=m.xyz[:,[0,2]]
    assert it[0]==0 and np.all(np.diff(it)>0) and not u[0].any()
    assert it[-1]<=max(diag)
    if d['status'] not in ('numerical_limit','contact_search'):assert it[-1]==max(diag)
    assert u.shape==(len(it),len(m.xyz),2)
    data=[]
    for step,disp in zip(it,u,strict=True):
        x=xz+disp*.01
        dropped=(dead>0)&(dead<=step)
        arm=np.unique(m.cells[~dropped&(parts<=1)])
        shaft=np.unique(m.cells[~dropped&(parts==5)])
        witness=plane(x[arm],x[shaft])
        h=float(travel(step*t,cfg))
        f,o=([round(float(np.interp(h,curve[:,0],values)),1) for values in (foot,fork)]
             if step else [0.,0.])
        if step:
            assert diag[step][7]==int(dropped.sum())
            patch=np.array(list(m.weights(0)))-1
            w=np.array(list(m.weights(0).values()))
            np.testing.assert_allclose(w@(disp[patch]*.01),[diag[step][17],diag[step][1]],atol=.006)
        data.append([int(step),round(h,3),f,o,int(dropped.sum()),witness])
    first=next((i for i,s in enumerate(data) if s[5]),None)
    cert=[dict(step=s[0],head_mm=s[1],**s[5]) for s in data if s[5]]
    end=curve[-100:]
    report=dict(case=key,stop=r['status'],n_frames=len(it)-1,
                max_pre_loss_N=r['peak']['foot_N'],arm_span=r['paths']['arm_span'],
                shoe_free=r['paths']['shoe_free'],output_pin=r['paths']['output_pin'],
                first_certificate_frame=first,
                certified_to_end=bool(cert and all(s[5] for s in data[first:])),
                final_10mm_foot_N=round(float(end[:,2].mean()),1),
                final_10mm_abs_fork_N=round(float(abs(end[:,4]).mean()),1),
                final_10mm_fork_N=round(float(-end[:,4].mean()),1),
                certificates=cert)
    return report,dict(frames=data,nn=len(xz),panels=pack(panels(m,parts)),
                       original=pack(xz.astype('<f4')),dead=pack(dead.astype('<i4')),
                       foot=np.rint(foot).astype(int).tolist(),fork=np.rint(fork).astype(int).tolist(),
                       reference=r)


def build(names=OFFICIAL):
    raw={}
    proof=[]
    for name in names:
        it,u,delta,dy=read_file(name)
        row,case=summarize(name,it,u)
        case['delta']=pack(delta)
        case['deltaY']=pack(dy)
        raw[name]=case
        proof.append(row)
        cert=row['certificates']
        print(name,row['stop'],len(it)-1,'frames',
              ('positive from '+str(cert[0]['head_mm'])+' to '+str(cert[-1]['head_mm'])
               +' mm, final >= '+str(cert[-1]['lower_mm'])+' mm') if cert else 'no plane',
              'tail',row['final_10mm_abs_fork_N'],'N')
    return raw,proof


def render(raw,dest):
    template=(HERE/'extension.html').read_text(encoding='utf8')
    script=(HERE/'extension.js').read_text(encoding='utf8')
    payload=json.dumps(raw,separators=(',',':'),allow_nan=False)
    assert '<' not in payload
    html=template.replace('/*SCRIPT*/',script).replace('/*DATA*/',payload)
    dest.write_text(html,encoding='utf8',newline='\n')


def verify():
    page=(TARGET/'extension.html').read_text(encoding='utf8')
    text=re.search(r'<script id="payload" type="application/json">(.*?)</script>',page).group(1)
    cases=json.loads(text)
    assert set(cases)==set(OFFICIAL)
    summaries=[]
    count=0
    for name in OFFICIAL:
        case=cases[name]
        steps=np.array([s[0] for s in case['frames']])
        delta=gzip.decompress(base64.b64decode(case.pop('delta'),validate=True))
        u=np.frombuffer(delta,'<i2').reshape(len(steps)-1,case['nn'],2).cumsum(axis=0)
        u=np.concatenate([np.zeros_like(u[:1]),u])
        y=gzip.decompress(base64.b64decode(case.pop('deltaY'),validate=True))
        y=np.frombuffer(y,'<i2').reshape(len(steps)-1,case['nn']).cumsum(axis=0)
        m,_,_=geometry(name,2)
        diag=load(TARGET/'cases'/(name+'-centre-main.json'))['diagnostics']
        dy={int(v[0]):v[18] for v in diag}
        w=m.weights(0)
        patch=np.array(list(w))-1
        np.testing.assert_allclose(.01*y[:,patch]@np.array(list(w.values())),
                                   [dy[k] for k in steps[1:]],atol=.006)
        row,expected=summarize(name,steps,u)
        for key in ('panels','original','dead'):
            def unpack(source):
                return gzip.decompress(base64.b64decode(source.pop(key),validate=True))
            assert unpack(expected)==unpack(case)
        assert case==expected
        for frame,disp in zip(case['frames'],u,strict=True):
            cert=frame[-1]
            if not cert:continue
            # Recheck the separating inequalities, without repeating a hull search.
            m,p,_=geometry(name,2)
            path=TARGET/'cases'/(name+'-centre-main.json')
            gone={i-1 for i,s,*_ in load(path)['deleted'] if s<=frame[0]}
            ok=~np.isin(np.arange(len(p)),list(gone))
            x=m.xyz[:,[0,2]]+.01*disp
            left,right=bounds(x[m.cells[ok&(p<=1)].ravel()],x[m.cells[ok&(p==5)].ravel()],
                              cert['unit_xz'])
            assert left+.0071<cert['plane_mm']<right-.0071
            assert right-left-.0142>=cert['lower_mm']>0
        summaries.append(row)
        count+=row['n_frames']
    assert load(TARGET/'clearance.json')==summaries
    print('Verified',count,'frames and all output-pin separation certificates')


if __name__=='__main__':
    data,proof=build()
    render(data,TARGET/'extension.html')
    dump(TARGET/'clearance.json',proof)
    verify()
