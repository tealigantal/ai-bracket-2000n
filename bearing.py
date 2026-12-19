"""Supplement. Couple an elastic active-set estimate to an elastoplastic CCX run.

A seated zero-gap case with radial penalty contacts. Iterate open/closed facets
until nodal inequalities hold at peak. No unloading prediction in this branch.
"""
from collections import defaultdict
from pathlib import Path
import tempfile
import hashlib
import argparse
import numpy as np

import elastic
from bench import entry, write, ROOT, Assembly, Step, deck
from solver import execute, read, blocks


def bearing_deck(m,step,active,kn):
    inp = deck(m,[step],True).decode('ascii')
    prefix,rest = inp.split('*EQUATION\n')
    _,steps_text = rest.split('*BOUNDARY\n')
    nodes,groups,equations = [],defaultdict(list),[]
    j = 0
    for i,eq in enumerate(m.equations):
        if i in m.bearings:
            j += 1
            if not active[j-1]:
                continue
            _,area = m.bearings[i]
            node = len(m.nodes)+len(nodes)+1
            nodes.append(f'{node},0.,0.,0.')
            groups[round(area,9)].append((len(m.hex)+len(nodes),node))
            eq = [(node,1,1.)]+eq
        equations.append(str(len(eq)))
        for k in range(0,len(eq),4):
            equations.append(','.join(f'{a},{b},{c:.12g}' for a,b,c in eq[k:k+4]))
    lines = ['*NODE,NSET=AUX',*nodes]
    for i,(area,ids) in enumerate(groups.items()):
        lines.append(f'*ELEMENT,TYPE=SPRING1,ELSET=K{i}')
        lines.extend(f'{el},{n}' for el,n in ids)
        lines.extend([f'*SPRING,ELSET=K{i}','1',f'{kn*area:.10e}'])
    # Include all node displacements so the assumed active set can be checked.
    steps_text = steps_text.replace('*END STEP','*NODE PRINT,NSET=BODY,FREQUENCY=99999\nU\n*END STEP')
    lines.extend(['*EQUATION',*equations,'*BOUNDARY','AUX,2,3',steps_text])
    return (prefix+'\n'.join(lines)).encode('ascii')


def iteration(m,step,active,kn):
    inp = bearing_deck(m,step,active,kn)
    with tempfile.TemporaryDirectory(prefix='bearing-') as folder:
        p = Path(folder)
        alerts = execute(p,inp)
        file = p/'pedal.dat'
        raw = file.read_text(encoding='ascii')
        pos = raw.rfind('displacements (vx,vy,vz) for set BODY')
        if pos<0:
            raise ValueError('missing bearing solution')
        (p/'end.dat').write_text(raw[pos:],encoding='ascii')
        later = [raw.find(k,pos) for k in ('stresses ','equivalent ')]
        end = min([z for z in later if z>pos]+[len(raw)])
        file.write_text(raw[:pos]+raw[end:],encoding='ascii')
        s = read(file,m,[step],True)[0]
        label,_,values = next(blocks(p/'end.dat'))
        if label!='displacements' or len(values)!=len(m.nodes):
            raise ValueError('incomplete nodal field')
        u = np.empty_like(m.xyz)
        u[values[:,0].astype(int)-1] = values[:,1:]
    return u.ravel(),dict(warnings=alerts,input_sha256=hashlib.sha256(inp).hexdigest(),peak=s)


def measure(m,step,K,C,kn=1.e5):
    f = elastic.forces(m,[step])[:,0]
    u,probe = C.solve(f,0.)
    initial = float(u[3*m.corners[1+step.offset//35]-1])
    closed = C.B@u>1.e-10
    trace = []
    for attempt in range(1,13):
        disp,rec = iteration(m,step,closed,kn)
        gap = C.B@disp
        violation = np.where(closed,-gap,gap)
        trace.append(dict(active=int(closed.sum()),violation_mm=float(max(0.,max(violation))),
                          input_sha256=rec['input_sha256']))
        # Printed CCX displacement precision is finite. Also bound the corresponding pressure.
        if max(violation)<=2.e-7:
            break
        closed = np.where(violation>2.e-7,~closed,closed)
    else:
        raise ArithmeticError('contact inequalities unresolved')
    return dict(level=m.level,kn_N_mm3=kn,elastic_mm=initial,
                max_pressure_MPa=float(np.max(np.maximum(gap,0))*kn),
                trace=trace,**rec)


def supplement(root,name,g=1):
    m = Assembly(entry(name),g)
    K = elastic.assemble(m)
    C = elastic.Contact(m,K)
    for tag,off in [('centre',0),('right',35)]:
        z = measure(m,Step(tag,2000,off),K,C)
        s = z['peak']
        if z['warnings'] or s['force_error_N']>2 or s['moment_error_Nmm']>600:
            raise ValueError('unverified coupled-contact peak')
        write(root/name/f'bearing-{tag}-{g}.json',z)
        print(name,tag,z['elastic_mm'],s['patch_mm'][2],z['trace'],flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('names',nargs='+')
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--level',type=int,choices=[1,2],default=1)
    a = p.parse_args()
    for n in a.names:
        supplement(a.root,n,a.level)
