"""Build the portable snapshot payload. Mesh vertices are measured solver positions."""
import base64
import gzip
import json
from pathlib import Path

import numpy as np

from geometry import FACES
from .evidence import load, RESULT, rolling
from .topology import geometry
from .series import FOLDER, cases, source_digest, travel


def pack(a):
    data=gzip.compress(np.ascontiguousarray(a).tobytes(),compresslevel=6,mtime=0)
    return base64.b64encode(data).decode('ascii')


def skin(m,part,eroded,*,wide=False):
    # The exposed surface plus both potential new sides on deleted faces.
    # A face is shown iff the owner is live and its optional neighbour has gone.
    pending={}
    faces=[]
    for i,cell in enumerate(m.cells):
        for local in FACES:
            a,b,c,d=cell[list(local)]
            k=(part[i],*sorted((a,b,c,d)))
            old=pending.pop(k,None)
            if old is None:
                pending[k]=(a,b,c,d,i)
            elif i in eroded or old[4] in eroded:
                faces.extend([(*old,i),(a,b,c,d,i,old[4])])
            # Extra views expose true faces of the mid-plane, not silhouettes.
            if part[i]==0 and m.centres[i,1]>0 and np.all(m.xyz[[a,b,c,d],1]==0):
                faces.append((a,b,c,d,i,-2))
            if part[i]==5 and m.centres[i,2]<0 and np.all(m.xyz[[a,b,c,d],2]==0):
                faces.append((a,b,c,d,i,-3))
    faces.extend([(*face,-1) for face in pending.values()])
    faces=np.array(faces,np.int32)
    nodes,inverse=np.unique(faces[:,:4],return_inverse=True)
    faces[:,:4]=inverse.reshape(-1,4)
    # A fourth-grid owner label can exceed signed 16-bit capacity even if
    # the surface is small. Only the extended multi-grid viewer opts in.
    if wide:return nodes,faces.astype('<i4')
    assert len(nodes)<32767 and len(m.cells)<32767
    return nodes,faces.astype('<i2')


def bundle(name,src=FOLDER,public=RESULT):
    runs=list(cases(['main'],[0,35],[name]))
    m,part,_=geometry(name,2)
    data={row['case']:row for row in load(public/'summary.json')}
    erased={i-1 for key,_ in runs for i,*_ in load(public/'cases'/(key+'.json'))['deleted']}
    nodes,faces=skin(m,part,erased)
    mesh=dict(faces=pack(faces),part=pack(part.astype('u1')),n=len(nodes),ne=len(part),
              base=pack(m.xyz[nodes].astype('<f4')))
    results=[]
    for key,cfg in runs:
        row=data[key]
        meta=load(public/'cases'/(key+'.json'))
        from .series import Config
        cfg=Config(**meta['config'])
        curve=np.loadtxt(public/'cases'/(key+'.csv'),skiprows=1,delimiter=',')
        force=rolling(curve[:,2],10)
        force[:9]=np.cumsum(curve[:9,2])/np.arange(1,10)
        counts=np.array([x[1] for x in meta['deleted']])
        steps=np.array([s[0] for s in meta['diagnostics']])
        dt=meta['dt_ms']
        with np.load(src/(key+'-frames.npz')) as z:
            assert z['digest'].item()==source_digest(cfg)
            it=z['steps']
            assert np.all(np.isin(it,steps))
            # Quantisation to 0.01 mm, differences compressed between adjacent frames.
            u=z['u'][:,nodes]
            dp=np.rint(u*100).astype(np.int32)
            assert abs(dp).max()<32767
            delta=np.diff(dp,axis=0,prepend=np.zeros_like(dp[:1]))
            assert abs(delta).max()<32767
            fields=z['progress']
            damage=np.rint(fields/100).astype('u1')
            dead=np.zeros(len(m.cells),np.uint16)
            for eid,step,*_ in meta['deleted']:
                ix=np.searchsorted(it,step)
                assert ix<len(it) and fields[ix,eid-1]==20000
                dead[eid-1]=ix+1
            frames=[]
            for j,t in enumerate(it):
                x=float(travel(t*dt,cfg))
                d=meta['diagnostics'][np.searchsorted(steps,t)]
                f=float(np.interp(x,curve[:,0],force))
                assert int(d[7])==np.count_nonzero(counts<=t)
                frames.append([int(t),round(x,3),round(d[1],3),round(f,2),int(d[6]),int(d[7])])
            results.append(dict(frames=frames,disp=pack(delta.astype('<i2')),field=pack(damage),
                                dead=pack(dead.astype('<u2')),report=row,
                                curve=np.rint(force).astype(int).tolist()))
    return dict(mesh=mesh,run=results)


def payload(src=FOLDER,public=RESULT):
    from bench import OFFICIAL
    return {name:bundle(name,src,public) for name in OFFICIAL}


def render(data,dest):
    root=Path(__file__).parent
    source=(root/'replay.html').read_text(encoding='utf8')
    script=(root/'replay.js').read_text(encoding='utf8')
    raw=json.dumps(data,separators=(',',':'),allow_nan=False)
    assert '<' not in raw
    page=source.replace('/*SCRIPT*/',script).replace('/*DATA*/',raw)
    dest.write_text(page,encoding='utf8',newline='\n')


if __name__=='__main__':
    d=payload()
    render(d,RESULT/'replay.html')

def verify_replay(public=RESULT):
    """Rebuild skins and cross-check every embedded snapshot against the histories."""
    import re
    from bench import OFFICIAL
    from tempfile import TemporaryDirectory
    page=(public/'replay.html').read_text(encoding='utf8')
    payload=json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>',
                                 page).group(1))
    records={x['case']:x for x in load(public/'summary.json')}
    def get(text,kind):
        return np.frombuffer(gzip.decompress(base64.b64decode(text,validate=True)),dtype=kind)
    assert list(payload)==list(OFFICIAL)
    checked=0
    for name,b in payload.items():
        specs=list(cases(['main'],[0,35],[name]))
        m,part,_=geometry(name,2)
        erased={i-1 for key,_ in specs for i,*_ in load(public/'cases'/(key+'.json'))['deleted']}
        nodes,faces=skin(m,part,erased)
        mx=b['mesh']
        assert (mx['n'],mx['ne'])==(len(nodes),len(part))
        assert np.array_equal(get(mx['faces'],'<i2'),faces.ravel())
        assert np.array_equal(get(mx['part'],'u1'),part)
        assert np.array_equal(get(mx['base'],'<f4'),m.xyz[nodes].astype('<f4').ravel())
        for run,(key,cfg) in zip(b['run'],specs,strict=True):
            assert records[key]==run['report']
            meta=load(public/'cases'/(key+'.json'))
            f=np.array(run['frames'])
            times=f[:,0]
            assert np.all(np.diff(times)>0)
            assert np.allclose(travel(times*meta['dt_ms'],cfg),f[:,1],atol=.00051)
            d=np.array(meta['diagnostics'])
            rows=d[np.searchsorted(d[:,0],times)]
            assert np.array_equal(rows[:,[0,6,7]],f[:,[0,4,5]])
            expected=np.zeros(len(part),int)
            for i,step,*_ in meta['deleted']:
                expected[i-1]=np.searchsorted(times,step)+1
            assert np.array_equal(get(run['dead'],'<u2'),expected)
            u=get(run['disp'],'<i2').reshape(len(times),len(nodes),3).cumsum(axis=0)/100
            w=np.zeros(len(m.xyz))
            for i,y in m.weights(cfg.offset).items():w[i-1]=y
            assert abs(w[nodes].sum()-1)<1.e-8
            assert abs((u[:,:,2]@w[nodes])-f[:,2]).max()<=.00551
            v=get(run['field'],'u1').reshape(len(times),len(part)).astype(int)
            assert v.max()<=200 and v.min()>=0 and np.min(np.diff(v,axis=0))>=0
            assert np.all(v[expected[expected>0]-1,np.flatnonzero(expected)]==200)
            a=np.loadtxt(public/'cases'/(key+'.csv'),skiprows=1,delimiter=',')
            force=rolling(a[:,2],10)
            force[:9]=np.cumsum(a[:9,2])/np.arange(1,10)
            assert np.array_equal(np.rint(force),run['curve'])
            assert abs(np.interp(travel(times*meta['dt_ms'],cfg),a[:,0],force)-f[:,3]).max()<.0051
            checked+=len(times)
    with TemporaryDirectory() as folder:
        file=Path(folder)/'rebuild.html'
        render(payload,file)
        assert file.read_text(encoding='utf8')==page
    print('Verified',checked,'stored solver frames, surfaces, force curves and deletion masks')
