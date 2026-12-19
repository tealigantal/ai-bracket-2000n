"""Independent solver sanity check in the same N–mm system as the contest."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import math
import numpy as np
from solver import blocks, execute

L,H,E,F = 240.,12.,210000.,10.


def witness(n):
    nx = 20*n
    def node(i,j,k):
        return i*(n+1)**2+j*(n+1)+k+1
    xyz = [(i*L/nx,H*(j/n-.5),H*(k/n-.5)) for i in range(nx+1)
           for j in range(n+1) for k in range(n+1)]
    elems = [[node(i+a,j+b,k+c) for c in (0,1)
              for a,b in ((0,0),(1,0),(1,1),(0,1))]
             for i in range(nx) for j in range(n) for k in range(n)]
    root = [node(0,j,k) for j in range(n+1) for k in range(n+1)]
    w = lambda j: (.5 if j in (0,n) else 1)/n
    end = {node(nx,j,k):w(j)*w(k) for j in range(n+1) for k in range(n+1)}
    rows = ['*HEADING','Euler Bernoulli control','*NODE']
    rows.extend(f'{i},{x},{y},{z}' for i,(x,y,z) in enumerate(xyz,1))
    rows.append('*ELEMENT,TYPE=C3D8I,ELSET=BEAM')
    rows.extend(','.join(map(str,[i,*el])) for i,el in enumerate(elems,1))
    for name,ids in [('RS',root),('TIP',end)]:
        rows.append('*NSET,NSET='+name)
        rows.extend(map(str,ids))
    rows.extend(['*MATERIAL,NAME=S','*ELASTIC',f'{E},.30','*SOLID SECTION,ELSET=BEAM,MATERIAL=S',
                 '*BOUNDARY','RS,1,3','*STEP','*STATIC,SOLVER=SPOOLES','*CLOAD'])
    rows.extend(f'{i},3,{a*F}' for i,a in end.items())
    rows.extend(['*NODE PRINT,NSET=RS','RF','*NODE PRINT,NSET=TIP','U','*END STEP'])
    inp = ('\n'.join(rows)+'\n').encode('ascii')
    with TemporaryDirectory(prefix='beam-check-') as tmp:
        folder = Path(tmp)
        if execute(folder,inp):
            raise ValueError('unexpected warning')
        (_,_,rf),(_,_,u) = list(blocks(folder/'pedal.dat'))
    forces = rf[:,1:].sum(axis=0)
    moments = np.cross(np.array(xyz)[rf[:,0].astype(int)-1],rf[:,1:]).sum(axis=0)
    theory = F*L**3/(3*E*H**4/12)
    tip = math.fsum(end[int(i)]*z for i,x,y,z in u)
    if np.linalg.norm(forces+[0,0,F])>1.e-4 or np.linalg.norm(moments-[0,F*L,0])>.01:
        raise ValueError('force or moment equilibrium')
    return dict(mesh=n,elements=len(elems),input_sha256=hashlib.sha256(inp).hexdigest(),
                RF_N=forces.tolist(),reaction_Nmm=moments.tolist(),tip_mm=tip,
                theory_mm=theory,relative_error=abs(tip/theory-1))


def verify():
    records = [witness(i) for i in (1,2,3)]
    if records[-1]['relative_error']>.01 or abs(records[-2]['tip_mm']/records[-1]['tip_mm']-1)>.01:
        raise ValueError('beam validation failed')
    return records


if __name__=='__main__':
    print(verify())
