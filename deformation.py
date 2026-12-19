"""Replay elastic 2 kN peaks in CCX and export actual surface nodal translations.

The display-only jobs use the same assembly and supports as the frozen checks.
The sole deck difference from the linear jobs is the request for U on BODY.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from bench import ROOT, OFFICIAL, entry, read, Assembly, Step, deck
from geometry import boundary
from solver import execute, blocks, resultants
from submissions import verify_protocol

OFFSETS = {'centre':0,'left':-35,'right':35}


def input_bytes(m,key):
    step = Step('linear2000',2000,OFFSETS[key])
    base = deck(m,[step],False)
    old = b'*NODE PRINT,NSET=GAUGE,'
    if base.count(old)!=1:
        raise ValueError('gauge request')
    return step,base,base.replace(old,b'*NODE PRINT,NSET=BODY,')


def peak(m,key,ids):
    step,base,inp = input_bytes(m,key)
    with tempfile.TemporaryDirectory(prefix='pedal-view-') as tmp:
        folder = Path(tmp)
        alerts = execute(folder,inp)
        (k1,t1,R),(k2,t2,U),(k3,t3,S) = list(blocks(folder/'pedal.dat'))
        if alerts or (k1,k2,k3)!=('forces','displacements','stresses') or (t1,t2,t3)!=(1.,1.,1.):
            raise ValueError('unexpected output')
        if len(S)!=len(m.hex)*8 or not np.array_equal(np.sort(U[:,0]),np.arange(1,len(m.nodes)+1)):
            raise ValueError('nodal coverage')
        reactions = resultants(m,R,step.apply(m))
        if reactions['force_error_N']>=2 or reactions['moment_error_Nmm']>=600:
            raise ValueError('reaction balance')
        u = np.empty_like(m.xyz)
        u[U[:,0].astype(int)-1] = U[:,1:]
        i = m.corners[1+step.offset//35]-1
        if not np.any(ids==i):
            raise ValueError('probe is not on skin')
        return dict(offset_mm=step.offset,N=step.normal,source_sha256=sha256(base).hexdigest(),
                    input_sha256=sha256(inp).hexdigest(),gauge_mm=u[i].tolist(),
                    max_norm_mm=float(np.linalg.norm(u,axis=1).max()),
                    force_error_N=reactions['force_error_N'],moment_error_Nmm=reactions['moment_error_Nmm'],
                    u_x1e6=np.rint(u[ids]*1.e6).astype(int).tolist())


def crosscheck(folder,m,key,ids,r,require_full=True):
    step,base,inp = input_bytes(m,key)
    values = np.asarray(r['u_x1e6'])
    if (r['source_sha256']!=sha256(base).hexdigest() or r['input_sha256']!=sha256(inp).hexdigest()
        or values.shape!=(len(ids),3) or values.dtype.kind not in 'iu'):
        raise ValueError('view field structure')
    gauge = np.where(ids==m.corners[1+step.offset//35]-1)[0]
    if not len(gauge) or np.max(np.abs(values[gauge]*1.e-6-r['gauge_mm']))>5.01e-7:
        raise ValueError('surface mapping error')
    if key!='left':
        src = read(folder/('reference-2.json' if key=='centre' else 'edge-2.json'))
        if src['input_sha256']!=r['source_sha256'] or src['states'][0]['patch_mm']!=r['gauge_mm']:
            raise ValueError('view differs from linear job')
    file = folder/(key+'-2.json')
    if file.exists() or require_full:
        state = next(s for s in read(file)['states'] if s['phase']=='hold1')
        diff = float(np.max(np.abs(np.asarray(state['patch_mm'])-r['gauge_mm'])))
        if diff>1.e-5 or any(v['peeq']>1.e-8 for v in state['fields'].values()):
            raise ValueError('elastic visualization not justified here')
        return diff


def export(root,name):
    m = Assembly(entry(name),2)
    _,_,ids = boundary(m,with_nodes=True)
    p = root/name
    output = root/'geometry'/(name+'-U.json')
    records = read(output)['records'] if output.exists() else {}
    for key in OFFSETS:
        if key not in records:
            records[key] = peak(m,key,ids)
        crosscheck(p,m,key,ids,records[key],False)
        print(name,key,records[key]['gauge_mm'],flush=True)
    output.parent.mkdir(exist_ok=True,parents=True)
    tmp = output.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(level=2,records=records),separators=(',',':'),
                              allow_nan=False)+'\n',encoding='utf8',newline='\n')
    tmp.replace(output)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('names',nargs='+',choices=[*OFFICIAL,'reference'])
    parser.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    a = parser.parse_args()
    verify_protocol()
    for n in a.names:
        export(a.root,n)
