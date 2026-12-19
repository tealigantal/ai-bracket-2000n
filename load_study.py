"""Separate quasi-static experiments on locked designs. Does not change rankings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from contest import LABELS, submission, dump, load
from design import deck, mesh, properties
from solve import run, balanced

FORCES=(65,250,500,1000,1500,2000,2500,3000,3500,4000)


def study(key,dest):
    d,_=submission(key,Path('entries'))
    archive=load(Path('results')/f'{key}.json')
    if d!=archive['design']:
        raise ValueError('changed submission')
    for g in archive['grids']+[archive['plastic']]:
        raw=deck(mesh(d,g['level']),d['material'],g is archive['plastic']).encode()
        if sha256(raw).hexdigest()!=g['input_sha256']:
            raise ValueError('original deck changed')
    records=[]
    for force in (1500,2000,4000,3500,3000,500,65,250,1000,2500):
        # Each peak is a new job. Only the 1500 N series repeats in the same job.
        cycles=5 if force==1500 else 1
        loads=[0]+[1.5*force,0]*cycles
        g,_=run(d,3,plastic=True,plate_loads=loads)
        if not balanced(g):
            raise ValueError(f'force or moment balance: {key} {force}')
        for j,s in enumerate(g['states']):
            if s['plate_load_N']!=loads[j] or (loads[j] and s['uz_mm']<=0):
                raise ValueError('history')
        on,off=g['states'][-2:]
        if force==2000 and abs(on['uz_mm']-archive['tip'])>1.e-5:
            raise ValueError('2000 N regression')
        g.update(pedal_N=force,cycles=cycles,nominal_MPa=properties(d)['nominal_MPa']*force/2000)
        records.append(g)
        print(key,force,round(on['uz_mm'],7),round(on['mises_max_MPa'],3),off['uz_mm'],off['peeq_max'],flush=True)
    dump(dest/f'{key}.json',sorted(records,key=lambda g:g['pedal_N']))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=Path('work/levels'))
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(lambda k:study(k,a.out),LABELS))
