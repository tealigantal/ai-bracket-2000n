"""Run a coupled assembly in CalculiX, audit supports and retain time histories."""
import os
from pathlib import Path
from dataclasses import dataclass, asdict
import hashlib
import math
import subprocess
import tempfile
import numpy as np

from design import STOCK
from mesh import Assembly


@dataclass(frozen=True)
class Step:
    phase: str
    normal: float = 0.
    offset: int = 0
    lateral: float = 0.
    torque: float = 0.
    seconds: float = 1.

    def apply(self,m):
        return m.load(self.normal,self.offset,self.lateral,self.torque)


def cycle(peak,count=5,offset=0,preload=15):
    """Hold time follows the static path. The model has no rate or creep law."""
    return [Step('zero'),Step('preload',preload,offset)] + [
        step for i in range(1,count+1) for step in (
        Step('ramp'+str(i),peak,offset),
        Step('hold'+str(i),peak,offset,seconds=5.),
        Step('release'+str(i),0,offset))] + [Step('reprobe',preload,offset)]


def low_force():
    return [Step('front',20,seconds=5.),Step('off'),Step('back',-20,seconds=5.),
            Step('off'),Step('right',lateral=20,seconds=5.),Step('off'),
            Step('left',lateral=-20,seconds=5.),Step('off'),
            Step('twist+',torque=15),Step('off'),Step('twist-',torque=-15),Step('off')]


def deck(m,steps,plastic=True,hardening=.01,nlgeom=False,record_field=True):
    rows = ['*HEADING','Virtual pedal bench: ideal bushed bearings, N and mm','*NODE,NSET=BODY']
    rows.extend(f'{i},{x:.10g},{y:.10g},{z:.10g}' for i,(x,y,z) in enumerate(m.nodes,1))
    for name,indices in m.group.items():
        rows.append('*ELEMENT,TYPE=C3D8I,ELSET='+name)
        rows.extend(','.join(map(str,(i,*m.hex[i-1]))) for i in indices)
    rows.extend(['*ELSET,ELSET=METAL',','.join(m.group)])
    for key,indices in (('SIDE',m.bounds['left']+m.bounds['right']),('GUIDE',m.bounds['fork']),
                        ('SUPPORT',m.root),('GAUGE',m.corners)):
        rows.append('*NSET,NSET='+key)
        rows.extend(str(i) for i in indices)
    for grade in sorted({v[0] for v in m.design.values()}):
        mat = STOCK[grade]
        rows.extend(['*MATERIAL,NAME=MAT'+grade,'*ELASTIC',f'{mat.E},{mat.nu}'])
        if plastic:
            if grade=='P':
                end=.0377-131.08/mat.E
                rows.extend(['*PLASTIC','60.,0.',f'131.08,{end:.12g}'])
            else:
                rows.extend(['*PLASTIC',f'{mat.sy},0.',f'{mat.sy+mat.E*hardening*.10},.10'])
    for name in m.group:
        component = 'cheeks' if name in ('left','right') else name
        rows.append('*SOLID SECTION,ELSET='+name+',MATERIAL=MAT'+m.design[component][0])
    rows.append('*EQUATION')
    for eq in m.equations:
        rows.append(str(len(eq)))
        rows.append(','.join(f'{i},{j},{w:.12g}' for i,j,w in eq))
    rows.extend(['*BOUNDARY','SIDE,1,3','GUIDE,3,3'])
    last = {}
    for step in steps:
        rows.extend(['*STEP,INC=160'+(',NLGEOM' if nlgeom else ''),'*STATIC,SOLVER=SPOOLES',
                     f'{step.seconds},{step.seconds},1.e-5,{step.seconds}','*CLOAD,OP=NEW'])
        forces = step.apply(m)
        # Keep explicit zero forces at release and if the load patch changes.
        for i in sorted(set(forces)|set(last)):
            for j,f in enumerate(forces.get(i,(0.,0.,0.)),1):
                if f or (i in last and last[i][j-1]) or (j==3 and not last):
                    rows.append(f'{i},{j},{f:.12g}')
        last = forces
        rows.extend(['*NODE PRINT,NSET=SUPPORT,FREQUENCY=99999','RF',
                     '*NODE PRINT,NSET=GAUGE,FREQUENCY=99999','U'])
        if record_field:
            rows.extend(['*EL PRINT,ELSET=METAL,FREQUENCY=99999','S'])
            if plastic:
                rows.append('PEEQ')
        rows.append('*END STEP')
    return ('\n'.join(rows)+'\n').encode('ascii')


def execute(folder,inp):
    (folder/'pedal.inp').write_bytes(inp)
    env = {k:v for k,v in os.environ.items() if k.upper() in
           ('SYSTEMROOT','WINDIR','TEMP','TMP','PATH','HOME','USERPROFILE','COMSPEC')}
    env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    proc = subprocess.run([os.environ.get('CCX','ccx'),'pedal'],cwd=folder,
                          env=env,capture_output=True)
    output = (proc.stdout+proc.stderr).decode('ascii','replace')
    (folder/'run.log').write_text(output,encoding='utf-8')
    if proc.returncode or 'Job finished' not in output or '*ERROR' in output:
        error = [line for line in output.splitlines() if 'error' in line.lower()]
        raise RuntimeError('ccx did not finish: '+str(error[-3:])+'\n'+output[-450:])
    return [l.strip() for l in output.splitlines() if '*WARNING' in l]


def blocks(path):
    with path.open(encoding='ascii') as stream:
        for line in stream:
            if 'for set ' not in line:
                continue
            rows = []
            for row in stream:
                if row.strip():
                    rows.append(row)
                elif rows:
                    break
            kind = line.split()[0]
            cols = {'forces':4,'displacements':4,'stresses':8,'equivalent':3}[kind]
            values = np.fromstring(''.join(rows),sep=' ').reshape(-1,cols)
            if not np.isfinite(values).all() or len(values)!=len(rows):
                raise ValueError('missing/non-finite ccx values')
            yield kind,float(line.split()[-1]),values


def tensors(m,arr):
    if len(arr)!=len(m.hex)*8:
        raise ValueError('unexpected integration point count')
    if not np.array_equal(arr[:,0], np.repeat(np.arange(1,len(m.hex)+1),8)):
        raise ValueError('element order')
    return arr[:,2:]


def mises(S):
    x,y,z,a,b,c = S.T
    return np.sqrt(((x-y)**2+(y-z)**2+(z-x)**2)/2+3*(a*a+b*b+c*c))


def resultants(m,rf,load):
    applied = np.array(list(load.values()))
    points = m.xyz[np.array(list(load))-1]
    ri = rf[:,0].astype(int)
    if set(ri)!=set(m.root) or len(ri)!=len(m.root):
        raise ValueError('missing reaction nodes')
    F = rf[:,1:]
    f = applied.sum(axis=0)
    mom = np.cross(points,applied).sum(axis=0)
    reactions = {}
    for part,ids in m.bounds.items():
        mask = np.isin(ri,ids)
        reactions[part] = F[mask].sum(axis=0).tolist()
    return dict(applied_N=f.tolist(), applied_Nmm=mom.tolist(), RF_N=reactions,
                force_error_N=float(np.linalg.norm(f+F.sum(axis=0))),
                moment_error_Nmm=float(np.linalg.norm(mom+np.cross(m.xyz[ri-1],F).sum(axis=0))))


def read(path,m,steps,plastic,record_field=True,save=None):
    records = []
    stream = iter(blocks(path))
    t = 0.
    for step in steps:
        t += step.seconds
        def take(label):
            item = next(stream,None)
            if item is None or item[0]!=label or not math.isclose(item[1],t,abs_tol=1.e-6):
                raise ValueError(f'missing {label} at {t}')
            return item[2]
        rec = dict(**asdict(step),time=t,**resultants(m,take('forces'),step.apply(m)))
        U = take('displacements')
        probes = {int(row[0]):row[1:].tolist() for row in U}
        if set(probes)!=set(m.corners):
            raise ValueError('missing probe')
        rec.update(center_mm=probes[m.probe], patch_mm=probes[m.corners[step.offset//35+1]],
                   edges_mm=[probes[i][2] for i in m.corners])
        if record_field:
            vm = mises(tensors(m,take('stresses'))).reshape(-1,8)
            pe = tensors(m,take('equivalent')).reshape(-1,8) if plastic else None
            if save is not None:
                save(step,m,vm,pe)
            parts = {}
            for group,ids in m.group.items():
                I = np.array(ids)-1
                val = vm[I].max(axis=1)
                idx = int(I[np.argmax(val)])
                row = dict(mises_MPa=float(val.max()),hotspot_mm=m.centres[idx].tolist())
                if plastic:
                    row.update(peeq=float(pe[I].max()),
                               plastic_volume_mm3=float(m.vol[I]@((pe[I]>1e-8).mean(axis=1))))
                parts[group] = row
            rec['fields'] = parts
        records.append(rec)
    if next(stream,None) is not None:
        raise ValueError('extra time steps')
    return records


def run(m,steps,plastic=True,hardening=.01,record_field=True,save=None):
    inp = deck(m,steps,plastic,hardening,False,record_field)
    with tempfile.TemporaryDirectory(prefix='pedal-') as folder:
        p = Path(folder)
        warnings = execute(p,inp)
        states = read(p/'pedal.dat',m,steps,plastic,record_field,save)
    ref = max(1,max(math.hypot(s.normal,s.lateral,1000*s.torque/35) for s in steps))
    err = max(max(s['force_error_N']/ref,s['moment_error_Nmm']/(ref*300)) for s in states)
    return dict(level=m.level,nodes=len(m.nodes),elements=len(m.hex),mpc=len(m.equations),
                plastic=plastic,hardening=hardening if plastic else None,
                balance_error=err,volume_error=m.vol_error,
                input_sha256=hashlib.sha256(inp).hexdigest(),warnings=sorted(set(warnings)),
                states=states)
