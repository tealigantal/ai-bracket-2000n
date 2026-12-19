"""Independent CCX three-state solid solution and 2D brittle proxy."""
import os
from pathlib import Path
import tempfile
import subprocess
import hashlib
import math

from design import MATS, check, mesh, deck, properties
from fracture import simulate


def blocks(path):
    with path.open(encoding='ascii') as fp:
        for line in fp:
            if 'for set ' not in line:
                continue
            data=[]
            for row in fp:
                if row.strip():
                    data.append(row.split())
                elif data:
                    break
            yield line.split()[0],float(line.split()[-1]),data


def mises(row):
    x,y,z,a,b,c=map(float,row[2:8])
    return math.sqrt(((x-y)**2+(y-z)**2+(z-x)**2)/2+3*(a*a+b*b+c*c))


def read(path,m,plastic,plate_loads=None):
    stream=iter(blocks(path))
    xyz=m.xyz()
    n=len(m.xy)
    nquad=len(m.quads)
    states=[]
    visual={}
    history=(0,m.force,0) if plate_loads is None else plate_loads
    for step,load in enumerate(history,1):
        def take(kind):
            label,time,rows=next(stream)
            if label!=kind or not math.isclose(time,step):
                raise ValueError('missing step')
            return rows
        rf={int(i)-1:tuple(map(float,v)) for i,*v in take('forces')}
        u={int(i)-1:tuple(map(float,v)) for i,*v in take('displacements')}
        field=take('equivalent' if plastic else 'stresses')
        if (len(field)!=8*m.r*nquad or set(u)!=set(range(len(xyz))) or
            set(rf)!={i+j*n for j,w in m.layers() for i in m.fixed}):
            raise ValueError('incomplete results')
        disp=[[sum(w*u[i+j*n][axis] for j,w in m.layers()) for axis in (0,2)] for i in range(n)]
        tip=sum(disp[i][1]*w for i,w in m.weights.items())
        fx,fy,fz=[math.fsum(v[k] for v in rf.values()) for k in range(3)]
        mx=math.fsum((xyz[i][1]-12)*c-xyz[i][2]*b for i,(a,b,c) in rf.items())
        my=math.fsum(xyz[i][2]*v[0] for i,v in rf.items())
        mz=math.fsum(-(xyz[i][1]-12)*v[0] for i,v in rf.items())
        arm=math.fsum(m.xy[i][0]*w for i,w in m.weights.items())
        rec=dict(plate_load_N=load,uz_mm=tip,RF_N=[fx,fy,fz],M_Nmm=[mx,my,mz],
                 force_error=math.hypot(fx,fy,fz+load)/m.force,
                 moment_error=math.hypot(mx,my-arm*load,mz)/(arm*m.force))
        if plastic:
            rec['peeq_max']=max(float(row[2]) for row in field)
            if plate_loads is not None:
                stress=take('stresses')
                if len(stress)!=len(field):
                    raise ValueError('stress field incomplete')
                rec['mises_max_MPa']=max(map(mises,stress))
            if step==3:
                visual['res']=disp
        elif step==2:
            maxima=[0.]*nquad
            for row in field:
                idx=(int(row[0])-1)%nquad
                maxima[idx]=max(maxima[idx],mises(row))
            rec['mises_max_MPa']=max(maxima)
            visual.update(stress=[v for v in maxima for _ in range(2)],u=disp)
        states.append(rec)
    if next(stream,None) or states[1]['uz_mm']<=0 or abs(states[0]['uz_mm'])>1e-8:
        raise ValueError('unexpected load history')
    return states,visual


def run(d,r,plastic=False,control=False,plate_loads=None):
    m=mesh(d,r)
    if control:
        if d or not plastic:
            raise ValueError('invalid control')
        m.force=650
    if plate_loads is not None:
        m.force=max(plate_loads)
    inp=deck(m,d['material'] if d else 'S',plastic,plate_loads).encode()
    with tempfile.TemporaryDirectory(prefix='mpv-') as folder:
        p=Path(folder)
        (p/'part.inp').write_bytes(inp)
        env={k:v for k,v in os.environ.items() if k.upper() in
             ('SYSTEMROOT','WINDIR','TEMP','TMP','PATH','HOME','USERPROFILE','COMSPEC')}
        env['OMP_NUM_THREADS']='1'
        proc=subprocess.run([os.environ.get('CCX','ccx'),'part'],cwd=p,env=env,capture_output=True)
        if proc.returncode or b'Job finished' not in proc.stdout or b'*ERROR' in proc.stdout:
            raise RuntimeError((proc.stdout+proc.stderr)[-1000:])
        states,view=read(p/'part.dat',m,plastic,plate_loads)
    summary=dict(level=r,nodes=len(m.xyz()),bricks=len(m.quads)*m.r,states=states,
                 input_sha256=hashlib.sha256(inp).hexdigest())
    return summary,view


def balanced(g):
    return all(max(s['force_error'],s['moment_error'])<.001 for s in g['states'])


def linear(d):
    grids=[]
    for r in [1,2,3]:
        g,v=run(d,r)
        grids.append(g)
    tip=grids[-1]['states'][1]['uz_mm']
    change=abs(grids[-2]['states'][1]['uz_mm']/tip-1)
    ok=change<.02 and all(balanced(g) and abs(g['states'][2]['uz_mm'])<1e-7 for g in grids)
    return dict(grids=grids,tip=tip,change=change,verified=ok),v


def reference():
    beam,_=linear(None)
    theory=20*180**3/(3*210000*(12**4/12))
    control,_=run(None,2,True,True)
    end=control['states'][2]
    err=abs(beam['tip']/theory-1)
    if not (beam['verified'] and err<.02 and balanced(control) and end['peeq_max']>0 and end['uz_mm']>1e-4):
        raise ValueError('reference check failed')
    return dict(beam=beam,theory_mm=theory,relative_error=err,positive_control=control)


def damage(d,r):
    m=mesh(d,r)
    E,nu,_,_,limit=MATS[d['material']]
    history=simulate(m.xy,m.triangles(),m.fixed,m.weights,m.t,E,nu,limit)
    return history,dict(xy=m.xy,tri=m.triangles())


def outcome(history):
    for frame in history['frames']:
        if frame['load']<=2000 and frame['status'] in ('separated','indeterminate'):
            return frame['status']
    return 'connected'


def evaluate(d):
    check(d)
    result,fields=linear(d)
    result.update(properties(d))
    plastic,res=run(d,3,True)
    result['plastic']=plastic
    result['residual']=plastic['states'][2]['uz_mm']
    f,geom=damage(d,3)
    coarse,_=damage(d,2)
    result.update(fracture=f,fracture_medium=coarse)
    verified=result['verified'] and balanced(plastic) and outcome(f)==outcome(coarse)!='indeterminate'
    result['verified']=verified
    fails=[]
    if result['tip']>1:
        fails.append('位移超限')
    if result['nominal_ratio']>.8:
        fails.append('名义应力超限')
    if outcome(f)==outcome(coarse)=='separated':
        fails.append('二维承载路径断开')
    result['failures']=fails
    result['pass']=not fails if verified else None
    return result,dict(**geom,**fields,**res)
