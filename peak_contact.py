"""5000 N from rest, with a matched ideal control. No preload, holds or unloading.

Test the inequalities only at peak. A consistent endpoint does not prove that
the same contact set was active during the whole ramp. No fracture inference.
"""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np

import elastic
from bearing import iteration, bearing_deck
from bench import OFFICIAL, ROOT, Assembly, Step, entry, read, write, deck, run
from design import STOCK
from submissions import verify_protocol

NAMES = (*OFFICIAL,'max_premium')
LOCATIONS = {'centre':0,'right':35}
KN = 1.e5
TOL = 2.e-7


def measures(model,state,step):
    if (state['normal'],state['offset'],state['phase'],state['time'])!=(5000,step.offset,step.phase,1):
        raise ValueError('load history')
    if set(state['fields'])!=set(model.group):
        raise ValueError('parts')
    scale = max(state['force_error_N']/5000,state['moment_error_Nmm']/1500000,
                abs(state['RF_N']['fork'][2]+20000)/20000)
    if scale>=.001:
        raise ValueError('support balance')
    peaks = {k:v['peeq'] for k,v in state['fields'].items()}
    if max(peaks.values())>.1 or max(map(abs,state['edges_mm']))>15:
        raise ValueError('outside study range')
    stress = {}
    for k,v in state['fields'].items():
        p = 'cheeks' if k in ('left','right') else k
        stress[k] = v['mises_MPa']/STOCK[model.design[p][0]].sy
    return dict(patch_mm=state['patch_mm'][2],balance=scale,
                peeq=max(peaks.values()),plastic_parts=[k for k,v in peaks.items() if v>1.e-8],
                stress_over_yield=stress)


def test_end(model,step,contact,kn=KN):
    f = elastic.forces(model,[step])[:,0]
    disp,info = contact.solve(f,0.)
    closed = contact.B@disp>1.e-10
    trace = []
    for i in range(12):
        u,body = iteration(model,step,closed,kn)
        gap = contact.B@u
        err = np.where(closed,-gap,gap)
        trace.append(dict(active_ids=np.flatnonzero(closed).tolist(),closure_mm=gap.tolist(),
                          input_sha256=body['input_sha256'],warnings=body['warnings'],
                          max_violation_mm=float(max(0.,max(err)))))
        if max(err)<=TOL or body['warnings']:
            break
        closed = closed^(err>TOL)
    return dict(initial_elastic=info,trace=trace,peak=body['peak'])


def evaluate(model,step,z,kn=KN):
    if z['level']!=model.level or z['kn_N_mm3']!=kn or z['tolerance_mm']!=TOL:
        raise ValueError('model')
    ideal = z['ideal']
    if (ideal['input_sha256']!=sha256(deck(model,[step],True)).hexdigest() or
            ideal['warnings'] or len(ideal['states'])!=1):
        raise ValueError('ideal case')
    reference = measures(model,ideal['states'][0],step)
    unilateral = z['unilateral']
    trace = unilateral['trace']
    if not trace or unilateral['initial_elastic']['radial_gap_mm']!=0.:
        raise ValueError('no zero-gap trial')
    n = len(model.bearings)
    updated = None
    for row in trace:
        closed = np.zeros(n,dtype=bool)
        closed[row['active_ids']] = True
        if updated is not None and not np.array_equal(updated,closed):
            raise ValueError('contact update')
        deck_hash = sha256(bearing_deck(model,step,closed,kn)).hexdigest()
        if deck_hash!=row['input_sha256'] or row['warnings']:
            raise ValueError('contact deck or warning')
        gap = np.array(row['closure_mm'])
        if gap.shape!=(n,) or not np.isfinite(gap).all():
            raise ValueError('contact coordinates')
        err = np.where(closed,-gap,gap)
        if float(max(0.,max(err)))!=row['max_violation_mm']:
            raise ValueError('contact error')
        updated = closed^(err>TOL)
    if max(err)>TOL:
        return dict(ideal=reference,review='unresolved contact at peak',iterations=len(trace))
    peak = measures(model,unilateral['peak'],step)
    return dict(ideal=reference,contact=peak,iterations=len(trace),
                active=int(closed.sum()),max_violation_mm=trace[-1]['max_violation_mm'],
                max_pressure_MPa=float(max(gap)*kn))


def batch(root,names,levels,check):
    verify_protocol()
    out = {}
    for g in levels:
        for name in names:
            m = Assembly(entry(name),g)
            C = None
            for kind,off in LOCATIONS.items():
                step = Step(kind,5000,off)
                file = root/'supplement'/name/f'peak-{kind}-{g}.json'
                if check or file.exists():
                    z = read(file)
                else:
                    if C is None:
                        C = elastic.Contact(m,elastic.assemble(m),KN)
                    z = dict(level=g,kn_N_mm3=KN,tolerance_mm=TOL,
                             ideal=run(m,[step]),unilateral=test_end(m,step,C))
                    write(file,z)
                v = evaluate(m,step,z)
                key = file.relative_to(root).as_posix()
                out[key] = v
                print(name,g,kind,v['ideal']['plastic_parts'],
                      v.get('contact',{}).get('plastic_parts',v.get('review')),
                      'iterations',v['iterations'],flush=True)
            del C
    if set(names)==set(NAMES) and set(levels)=={1,2,3}:
        file = root/'supplement'/'peak-contact.json'
        if check:
            if read(file)!=out:
                raise ValueError('peak contact summary')
        else:
            write(file,out)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--names',nargs='+',choices=NAMES,default=NAMES)
    p.add_argument('--levels',nargs='+',type=int,choices=[1,2,3],default=[1,2,3])
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--check',action='store_true')
    a = p.parse_args()
    batch(a.root,a.names,a.levels,a.check)
