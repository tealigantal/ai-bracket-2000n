"""Run the same steel coupon kernels and reference assembly, with no entrant data."""
from time import perf_counter
import json
from pathlib import Path
from hashlib import sha256
import numpy as np
import argparse


def evaluate():
    import fracture.check as check
    from fracture.model import device
    from fracture.press import Press,Config
    t=perf_counter()
    g=device()
    try:
        tests=check.checks(g)
        p=Press(g,Config(name='reference',grid=1))
        series=[]
        while not p.stop:
            if not p.advance():
                raise RuntimeError(p.stop)
            series.append([p.time_ms,p.disp,p.scalar[-1][:,2].mean(),p.cut])
            if p.time_ms>=10: break
        assert not p.stop
        return dict(reference=p.mesh.design,tests=tests,dt=p.dt,count=p.count,series=series,
                    u_sha=sha256(p.latest[0].tobytes()).hexdigest(),
                    seconds=perf_counter()-t)
    finally:
        g.close()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('out',type=Path)
    cli.add_argument('--before',type=Path)
    a=cli.parse_args()
    result=evaluate()
    print('steel reference',result['seconds'],result['count'],result['series'][-1],result['u_sha'])
    if a.before:
        old=json.loads(a.before.read_text(encoding='utf8'))
        for key in ('reference','dt','count'):
            assert result[key]==old[key],key
        x=np.array(result['series'])
        y=np.array(old['series'])
        assert x.shape==y.shape
        deviations=np.max(abs(x-y),axis=0)
        assert (deviations<[1e-8,1e-4,.05,1]).all(),deviations
        result['comparison']=dict(old_seconds=old['seconds'],old_u_sha=old['u_sha'],
            steel_paths_exact=result['tests']['path_checks'][:9]==old['tests']['path_checks'],
            u_exact=result['u_sha']==old['u_sha'],max_abs_ms_mm_N_deletions=deviations.tolist())
        print(result['comparison'])
    a.out.parent.mkdir(exist_ok=True,parents=True)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
