"""Where is strain energy stored? Small-load elastic diagnosis, no rescoring."""
from pathlib import Path
import argparse,time
import numpy as np
import elastic
from bench import Assembly,OFFICIAL,entry,Step,read,write

def diagnostic(name,level,root):
    start=time.monotonic()
    m=Assembly(entry(name),level)
    steps=[Step('centre',20),Step('right',20,35)]
    k=elastic.assemble(m)
    f=elastic.forces(m,steps)
    u=elastic.tied(m,k,f)
    energy=np.zeros((len(m.cells),len(steps)))
    for cells,X,dofs,D in elastic.group_chunks(m):
        local=elastic.integrate(X,D)[0]
        U=u[dofs]
        energy[cells]=np.sum(U*(local@U),axis=1)*.5
    total=energy.sum(axis=0)
    np.testing.assert_allclose(total,np.sum(f*u,axis=0)*.5,rtol=2e-6,atol=1e-10)
    assert np.min(energy)>-1e-9
    output={}
    for col,key in enumerate(('centre','right')):
        c='edge' if col else 'reference'
        z=read(root/name/f'{c}-{level}.json')
        check=u[3*(m.corners[col+1]-1)+2,col]*100
        assert abs(check/z['summary']['peak_mm']-1)<1e-4
        parts={part:float(energy[np.array(ids)-1,col].sum()/total[col]) for part,ids in m.group.items()}
        arm=np.array(m.group['arm'])-1
        station=m.centres[arm,0]
        bins=[-18.,18.,57.,93.,160.,240.,280.,320.]
        bands=np.histogram(station,bins=bins,weights=energy[arm,col])[0]/total[col]
        output[key]=dict(applied_N=20,energy_Nmm=float(total[col]),average_loaded_mm=float(2*total[col]/20),
                         probe_mm=float(check/100),parts=parts,arm_stations_mm=bins,arm_by_band=bands.tolist())
    return dict(name=name,level=level,elastic=output,seconds=round(time.monotonic()-start,3))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('work/replay'))
    p.add_argument('--watch',action='store_true')
    a=p.parse_args()
    todo=list(OFFICIAL)
    while todo:
        for name in todo[:]:
            if a.watch and not (a.root/name/'edge-2.json').exists():continue
            cases=[diagnostic(name,g,a.root) for g in (1,2)]
            write(a.root/name/'flex.json',cases)
            print(name,[r['parts'] for r in cases[-1]['elastic'].values()],flush=True)
            todo.remove(name)
        if todo:time.sleep(10)
