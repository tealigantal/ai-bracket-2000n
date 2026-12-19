"""Offline reproduction runner. Preserves CCX stresses on the actual exterior elements."""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from bench import ROOT, OFFICIAL, entry, read, write, schemes, summarize
from design import quote
from mechanism import travel
from geometry import boundary, export
from mesh import Assembly
from solver import run
from submissions import verify_protocol
from scoring import verify_identity

PRIMARY = ['reference','edge','proof','centre','right','left','basic','stiffness','overload']


def keep(case,phase):
    if case in ('proof','stiffness'):
        return phase in ('hold5','release5')
    if case in ('centre','right','left'):
        return phase in ('hold1','release1')
    if case=='overload':
        return phase.startswith('peak')
    if case=='basic':
        return phase in ('front','right','twist+')
    return False


def experiment(root,name,level,case,m=None):
    """All decks are produced by the frozen generator; the hook only reads fields."""
    start = time.monotonic()
    m = m or Assembly(entry(name),level)
    folder = root/name
    file = folder/f'{case}-{level}.json'
    phases = {}
    steps,plastic = schemes()[case]
    surface = level==2 and any(keep(case,s.phase) for s in steps)
    fields = folder/'fields'/f'{case}.json'
    if file.exists():
        old = read(file)
        verify_identity(m,case,old)
        if not surface or (fields.exists() and read(fields)['input_sha256']==old['input_sha256']):
            return old
    if surface:
        _,owners = boundary(m)
        I = np.unique(owners)
    def save(step,model,stress,peeq):
        if surface and keep(case,step.phase):
            # One maximum per exterior cell. The saved indices are 1-based.
            phases[step.phase] = dict(mises_x10=np.rint(stress[I].max(axis=1)*10).astype(int).tolist(),
                                      peeq_x1e6=np.rint(peeq[I].max(axis=1)*1.e6).astype(int).tolist())
    z = run(m,steps,plastic,save=save if surface else None)
    z['summary'] = summarize(z)
    verify_identity(m,case,z)
    if surface:
        fields.parent.mkdir(exist_ok=True,parents=True)
        record = dict(input_sha256=z['input_sha256'],elements=(I+1).tolist(),states=phases)
        fields.write_text(json.dumps(record,separators=(',',':'),allow_nan=False)+'\n',
                          encoding='utf8',newline='\n')
    write(file,z)
    print(name,case,level,round(time.monotonic()-start,1),z['summary'],flush=True)
    return z


def series(root,name,levels,cases):
    verify_protocol()
    d = entry(name)
    motion = travel(d)
    if motion['interference']:
        raise ValueError('unresolved interference')
    write(root/name/'design.json',dict(design=d,bill=quote(d),fit=motion))
    for level in levels:
        m = Assembly(d,level)
        if level==2:
            export(m,root/'geometry'/(name+'.obj'))
        for case in cases:
            if level==3 and case not in ('reference','edge'):
                continue
            experiment(root,name,level,case,m)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('names',nargs='+',choices=[*OFFICIAL,'reference','weak','pliant'])
    p.add_argument('--levels',type=int,nargs='+',choices=[1,2,3],default=[2,1,3])
    p.add_argument('--cases',nargs='+',choices=PRIMARY,default=PRIMARY)
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    a = p.parse_args()
    for name in a.names:
        series(a.root,name,a.levels,a.cases)
