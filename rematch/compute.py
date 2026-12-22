"""Recompute the full frozen static series. Works offline with local CCX."""
import time, json, argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from bench import OFFICIAL, entry, write, read, schemes, solve_task
from submissions import locked, verify_protocol
from geometry import export
from mechanism import travel
from design import quote
from mesh import Assembly
from experiment import experiment
from scoring import ranking,verify_identity
from reverse_hold import check
from sensitivity import evaluate
import threading

special=threading.Semaphore(1)
def single(root,name,case,level):
    start=time.monotonic()
    path=root/name/f'{case}-{level}.json'
    record=path.parent/'timing'/path.name
    if case=='contact':
        with special:
            if not path.exists():evaluate(root,name,level,False)
    elif case=='hold20':
        if not path.exists():check(root,name,level)
    elif level==3:
        with special:experiment(root,name,level,case)
    else:
        experiment(root,name,level,case)
    if not record.exists():
        write(record,dict(seconds=round(time.monotonic()-start,3),
                          label='wall time, including queue for exclusive memory if applicable'))
    return path

def launch(root,names,jobs,watch):
    verify_protocol()
    todo=list(names)
    futures=[]
    with ThreadPoolExecutor(jobs) as queue:
        while todo:
            for n in todo[:]:
                try:d=locked(n)
                except (OSError,ValueError,KeyError):
                    if not watch:raise
                    continue
                print(time.strftime('%T'),n,d,flush=True)
                todo.remove(n)
                write(root/n/'design.json',dict(design=d,bill=quote(d),fit=travel(d)))
                export(Assembly(d,2),root/'geometry'/(n+'.obj'))
                for g in [1,2,3]:
                    for c in ['reference','edge']+(['basic','stiffness','proof','centre','left','right','challenge','contact'] if g<3 else [])+(['hold20'] if g==2 else []):
                        futures.append((n,c,g,queue.submit(single,root,n,c,g)))
            if todo:time.sleep(5)
        for n,c,g,f in futures:
            try:f.result()
            except Exception as e:print('ERROR',n,c,g,type(e).__name__,str(e),flush=True)
    print('completed',time.strftime('%T'))
    if set(names)==set(OFFICIAL):write(root/'ranking.json',ranking(root))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('work/replay'))
    p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--watch',action='store_true')
    p.add_argument('--names',choices=OFFICIAL,nargs='+',default=OFFICIAL)
    a=p.parse_args()
    launch(a.root,a.names,a.jobs,a.watch)
