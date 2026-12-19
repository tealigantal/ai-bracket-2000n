"""Exploratory check of the 2000 N comparison with seated, unilateral pins.

Use three *local* 15 N baselines per design. Independent elastic endpoints
only. Keep clear of the frozen score, including when a stress needs review.
"""
import argparse
from pathlib import Path

import numpy as np

from bench import OFFICIAL, ROOT, Assembly, Step, entry, read, write
from elastic import assemble, Contact, forces
from sensitivity import inspect, GAPS
from submissions import verify_protocol

POINTS = {'centre':0,'left':-35,'right':35}
STEPS = [Step(key+str(n),n,y) for key,y in POINTS.items() for n in (15,2000)]
CASES = [(g,1.e5) for g in GAPS]+[(.05,k) for k in (5.e4,2.e5)]


def summarize(probes):
    values = {}
    worst_stress = 0.
    err = 0.
    for s in STEPS:
        q = probes[s.phase]
        if (q['force_N'],q['offset_mm'])!=(s.normal,s.offset):
            raise ValueError('incorrect foot load or offset')
        err = max(err,q['balance_error'],q['contact']['residual_ratio'])
        if not np.isclose(q['RF_N']['fork'][2],-4*s.normal,rtol=1.e-5):
            raise ValueError('lever equilibrium')
        worst_stress = max(worst_stress,max(v['utilization'] for v in q['fields'].values()))
    for k in POINTS:
        values[k] = probes[k+'2000']['patch_mm'][2] - probes[k+'15']['patch_mm'][2]
    if err>1.e-5 or abs(values['left']-values['right'])>1.e-5 or min(values.values())<=0:
        raise ValueError('balance, displacement or mirror check')
    return dict(delta_mm=values,worst_mm=max(values.values()),max_error=err,
                max_stress_over_yield=worst_stress,within_elastic_range=worst_stress<1.)


def verify_overlap(probes,record,gap):
    base = next(v['probes'] for v in record['cases'] if v['gap_mm']==gap and v['kn_N_mm3']==1.e5)
    pairs = [('centre15','N15'),('centre2000','N2000'),('right2000','right'),('left2000','left')]
    for key,old in pairs:
        if abs(probes[key]['patch_mm'][2]-base[old]['patch_mm'][2])>1.e-6:
            raise ValueError('independent endpoint disagrees with initial contact study')


def evaluate(root,name,level):
    m = Assembly(entry(name),level)
    K = assemble(m)
    F = forces(m,STEPS)
    previous = read(root/name/f'contact-{level}.json')
    rows = []
    for kn in (1.e5,5.e4,2.e5):
        C = Contact(m,K,kn)
        for gap,k in CASES:
            if k!=kn:
                continue
            u,details = zip(*(C.solve(f,gap) for f in F.T))
            probes = inspect(m,K,F,np.column_stack(u),STEPS,details)
            if kn==1.e5:
                verify_overlap(probes,previous,gap)
            rows.append(dict(gap_mm=gap,kn_N_mm3=k,summary=summarize(probes),probes=probes))
        del C
    write(root/'supplement'/name/f'clearance-{level}.json',dict(level=level,rows=rows))
    print(name,level,[round(v['summary']['worst_mm'],5) for v in rows],flush=True)


def comparison(root,level):
    groups = [dict(gap_mm=g,kn_N_mm3=k,entries={}) for g,k in CASES]
    for name in OFFICIAL:
        record = read(root/'supplement'/name/f'clearance-{level}.json')
        previous = read(root/name/f'contact-{level}.json')
        if record['level']!=level or len(record['rows'])!=len(groups):
            raise ValueError('missing clearance case')
        for group,row in zip(groups,record['rows']):
            if any(group[k]!=row[k] for k in ('gap_mm','kn_N_mm3')):
                raise ValueError('mismatched assembly assumption')
            probes = row['probes']
            if any(v['contact']['radial_gap_mm']!=row['gap_mm'] for v in probes.values()):
                raise ValueError('mismatched pin clearance')
            if row['kn_N_mm3']==1.e5:
                verify_overlap(probes,previous,row['gap_mm'])
            result = summarize(probes)
            if result!=row['summary']:
                raise ValueError('mismatched results')
            group['entries'][name] = result
    for group in groups:
        rows = group['entries']
        best = min(d['worst_mm'] for d in rows.values())
        for d in rows.values():
            d['percent_from_min'] = 100*(d['worst_mm']/best-1)
        group['within_2_percent'] = ([n for n,d in rows.items() if d['worst_mm']<=1.02*best]
                                     if all(d['within_elastic_range'] for d in rows.values()) else None)
    return groups


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--check',action='store_true',help='review existing endpoints only')
    a = p.parse_args()
    verify_protocol()
    dst = a.root/'supplement'/'clearance.json'
    out = {}
    for g in (1,2):
        if not a.check:
            for name in OFFICIAL:
                evaluate(a.root,name,g)
        out[str(g)] = comparison(a.root,g)
        print(g,[v['within_2_percent'] for v in out[str(g)]],flush=True)
    if a.check:
        if read(dst)!=out:
            raise ValueError('clearance summary differs')
    else:
        write(dst,out)
