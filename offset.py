"""Exploratory right-offset overload, deliberately excluded from the frozen ranking.

Run the exact same force history as the central overload, at y=+35 mm, for
each locked geometry. Files live outside the main series. Never call an API.
"""
from dataclasses import replace
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from bench import ROOT, OFFICIAL, Assembly, entry, staircase, deck, read, write, summarize
from geometry import boundary
from solver import run
from submissions import verify_protocol
from scoring import check_job


def series():
    return [replace(s,offset=35) for s in staircase()]


def evaluate(root,name,level):
    start = time.monotonic()
    m = Assembly(entry(name),level)
    steps = series()
    folder = root/'supplement'/name
    file = folder/f'offset-{level}.json'
    fields = folder/'offset-fields.json'
    expected = hashlib.sha256(deck(m,steps,True)).hexdigest()
    if file.exists():
        old = read(file)
        if old['input_sha256']!=expected or old['summary']!=summarize(old):
            raise ValueError('stale offset input')
        if level!=2 or (fields.exists() and read(fields)['input_sha256']==expected):
            return old
    phases = {}
    if level==2:
        _,face_owner = boundary(m)
        ids = np.unique(face_owner)
    def save(step,model,stress,peeq):
        if step.phase.startswith('peak'):
            phases[step.phase] = dict(
                mises_x10=np.rint(stress[ids].max(axis=1)*10).astype(int).tolist(),
                peeq_x1e6=np.rint(peeq[ids].max(axis=1)*1.e6).astype(int).tolist())
    z = run(m,steps,save=save if level==2 else None)
    z['summary'] = summarize(z)
    z['review'] = check_job(z)
    if z['input_sha256']!=expected:
        raise ValueError('input mismatch')
    if level==2:
        folder.mkdir(parents=True,exist_ok=True)
        record = dict(input_sha256=expected,elements=(ids+1).tolist(),states=phases)
        tmp = fields.with_suffix('.tmp')
        tmp.write_text(json.dumps(record,separators=(',',':'),allow_nan=False)+'\n',
                       encoding='utf8',newline='\n')
        tmp.replace(fields)
    write(file,z)
    print('offset',name,level,round(time.monotonic()-start,1),
          z['review'],z['summary'],flush=True)
    return z


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('names',nargs='+',choices=OFFICIAL)
    p.add_argument('--levels',type=int,nargs='+',choices=[1,2,3],default=[1,2,3])
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    a = p.parse_args()
    verify_protocol()
    for g in a.levels:
        for n in a.names:
            evaluate(a.root,n,g)
