"""Reproducible offline cases. No network calls. Store only public numerical records."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
from design import presets, quote
from mechanism import travel
from mesh import Assembly
from solver import Step, cycle, low_force, deck, run

ROOT = Path(__file__).resolve().parent
OFFICIAL = ('doubao','qwen','deepseek','kimi')
CONTROLS = ('reference','weak','pliant')


def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',
                   encoding='utf8',newline='\n')
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def entry(name):
    if name in presets():
        return presets()[name]
    from submissions import locked
    return locked(name)


def staircase():
    return [Step('zero'),Step('preload',15)]+[
        s for F in range(2000,5001,500) for s in (Step('peak'+str(F),F),Step('release'+str(F)))]


def schemes():
    return {'proof':(cycle(1500),True),'stiffness':(cycle(500),True),
            'refine':([Step('load1500',1500),Step('off')],True),
            'basic':(low_force(),True),
            'reference':([Step('linear2000',2000)],False),
            'edge':([Step('linear2000',2000,35)],False),
            'left':(cycle(2000,1,-35),True),'right':(cycle(2000,1,35),True),
            'challenge':(cycle(2500,1),True),'centre':(cycle(2000,1),True),'overload':(staircase(),True)}


def summarize(z):
    S = z['states']
    rows = {s['phase']:s for s in S}
    def u(phase,probe='patch_mm',axis=2):
        return rows[phase][probe][axis]
    m = dict(balance=z['balance_error'])
    if 'reprobe' in rows:
        count = 5 if 'hold5' in rows else 1
        peak, end = 'hold'+str(count), 'release'+str(count)
        m.update(peak_mm=u(peak),pre_mm=u('preload'),loaded_mm=u(peak)-u('preload'),
                 unloaded_mm=u(end),from_preload_mm=u(end)-u('preload'),
                 same_force_mm=u('reprobe')-u('preload'),
                 peak_peeq=max(x['peeq'] for x in rows[peak]['fields'].values()),
                 output_N=-rows[peak]['RF_N']['fork'][2])
    if 'front' in rows:
        m.update(longitudinal_mm=abs(u('front')-u('back')),
                 lateral_mm=abs(u('right',axis=1)-u('left',axis=1)))
    if 'linear2000' in rows:
        m.update(peak_mm=u('linear2000'),output_N=-rows['linear2000']['RF_N']['fork'][2])
    if 'load1500' in rows:
        m.update(peak_mm=u('load1500'), unloaded_mm=u('off'),
                 peak_peeq=max(x['peeq'] for x in rows['load1500']['fields'].values()))
    if 'peak2000' in rows:
        m['levels'] = [dict(N=F,peak_mm=u('peak'+str(F)),
                          residual_mm=u('release'+str(F))-u('preload'),
                          peeq=max(x['peeq'] for x in rows['peak'+str(F)]['fields'].values()))
                       for F in range(2000,5001,500)]
    return m


def solve_task(root,name,case,level,refresh=False):
    folder = root/name
    file = folder/f'{case}-{level}.json'
    d = entry(name)
    started = time.monotonic()
    m = Assembly(d,level)
    steps,plastic = schemes()[case]
    if file.exists() and not refresh:
        z = read(file)
        assert z['input_sha256']==hashlib.sha256(deck(m,steps,plastic)).hexdigest(),file
    else:
        z = run(m,steps,plastic)
        z['summary'] = summarize(z)
        write(file,z)
    print(name,case,level,round(time.monotonic()-started,1),z['summary'],flush=True)
    return z


def pipeline(root,names,cases,levels,jobs=1,refresh=False):
    for name in names:
        d = entry(name)
        kinematics = travel(d)
        if kinematics['interference']:
            raise ValueError(kinematics)
        write(root/name/'design.json',dict(design=d,bill=quote(d),fit=kinematics))
    tasks = [(n,c,g) for c in cases for g in levels for n in names]
    def evaluate(task):
        return solve_task(root,*task,refresh=refresh)
    with ThreadPoolExecutor(jobs) as pool:
        return list(pool.map(evaluate,tasks))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('names',nargs='+',choices=[*presets(),*OFFICIAL])
    p.add_argument('--cases',nargs='+',choices=schemes(),default=['proof'])
    p.add_argument('--levels',nargs='+',type=int,choices=[1,2,3],default=[1,2])
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--refresh',action='store_true')
    a = p.parse_args()
    pipeline(a.root,a.names,a.cases,a.levels,a.jobs,a.refresh)
