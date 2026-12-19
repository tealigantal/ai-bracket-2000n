"""Elastic checks and unilateral bearing sensitivities in a separate formulation."""
import argparse
from pathlib import Path

import numpy as np

import elastic
from bench import ROOT, entry, write, Step, Assembly
from design import STOCK

LEVELS = [15,20,-20,65,250,500,1000,1480,1500,1520,2000]
NORMAL = [Step('N'+str(F),F) for F in LEVELS]
DIRECTIONS = [Step('left',2000,-35),Step('right',2000,35)]
PROBES = NORMAL+DIRECTIONS
GAPS = (.00,.02,.05,.10)


def fields(m,vm):
    out = {}
    for group,ids in m.group.items():
        I = np.array(ids)-1
        grade = m.design['cheeks' if group in ('right','left') else group][0]
        limit = STOCK[grade].sy
        peak = vm[I].max()
        out[group] = dict(peak_MPa=float(peak),utilization=float(peak/limit),
                          above_yield_mm3=float(m.vol[I]@((vm[I]>limit).mean(axis=1))))
    return out


def inspect(m,K,F,U,steps,detail=None):
    # Reactions only at actual external restraints. Bore forces are internal.
    n = len(steps)
    reactions = (K@U-F).reshape(-1,3,n)
    V = U.reshape(-1,3,n)
    vm = elastic.recover(m,U)
    results = {}
    for j,s in enumerate(steps):
        R = {}
        total = F[:,j].reshape(-1,3).copy()
        for name,ids in m.bounds.items():
            I = np.array(ids)-1
            r = reactions[I,:,j].copy()
            if name=='fork':
                r[:,:2] = 0
            R[name] = r.sum(axis=0).tolist()
            total[I] += r
        origin = m.probe-1
        probe = m.corners[s.offset//35+1]-1
        f_err = np.linalg.norm(total.sum(axis=0))
        t_err = np.linalg.norm(np.cross(m.xyz,total).sum(axis=0))
        norm = max(abs(s.normal),abs(s.lateral),abs(s.torque)*1000/35,1.)
        info = dict(force_N=s.normal,offset_mm=s.offset,center_mm=V[origin,:,j].tolist(),
                    patch_mm=V[probe,:,j].tolist(),RF_N=R,
                    balance_error=float(max(f_err/norm,t_err/(300*norm))),
                    fields=fields(m,vm[:,:,j]))
        if detail:
            info['contact'] = detail[j]
        results[s.phase] = info
    return results


def sensitivity(m,extra=False):
    steps = PROBES + [Step('side',lateral=20),Step('torque',torque=15)]
    K = elastic.assemble(m)
    F = elastic.forces(m,steps)
    U = elastic.tied(m,K,F)
    paired = inspect(m,K,F,U,steps)
    study = dict(level=m.level,tied=paired,cases=[])
    for kn in ([1.e5,5.e4,2.e5] if extra else [1.e5]):
        C = elastic.Contact(m,K,kn)
        for gap in (GAPS if kn==1.e5 else (.05,)):
            outputs = []
            meta = []
            for f in F.T[:len(PROBES)]:
                u,details = C.solve(f,gap)
                outputs.append(u)
                meta.append(details)
            contact = inspect(m,K,F[:,:len(PROBES)],np.column_stack(outputs),PROBES,meta)
            disp = lambda key: contact[key]['center_mm'][2]
            change = disp('N20')-disp('N-20')
            study['cases'].append(dict(gap_mm=gap,kn_N_mm3=kn,reversal_mm=change,
                                  reference_500_mm=disp('N500')-disp('N15'),probes=contact))
        del C
    return study


def evaluate(root,name,level,extra):
    m = Assembly(entry(name),level)
    z = sensitivity(m,extra)
    write(root/name/f'contact-{level}.json',z)
    print(name,level,'ideal',z['tied']['N2000']['center_mm'][2],
          'gap, reversal, centre, side, equilibrium',flush=True)
    for v in z['cases']:
        S = v['probes']
        print(v['gap_mm'],v['reversal_mm'],S['N2000']['center_mm'][2],S['right']['patch_mm'][2],
              max(k['balance_error'] for k in S.values()),flush=True)
    return z


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('names',nargs='+')
    p.add_argument('--levels',nargs='+',type=int,choices=[1,2],default=[1,2])
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--stiffness-study',action='store_true')
    args = p.parse_args()
    for name in args.names:
        for level in args.levels:
            evaluate(args.root,name,level,args.stiffness_study)
