"""Supplementary right-offset nonlinear grid study, never changes ranking."""
from bench import solve_task,OFFICIAL,entry
from pathlib import Path
import time
import argparse
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('work/replay'))
    p.add_argument('--watch',action='store_true')
    args=p.parse_args()
    todo=list(OFFICIAL)
    while todo:
        for name in todo[:]:
            if args.watch and not (args.root/name/'edge-3.json').exists():continue
            try:solve_task(args.root,name,'right',3)
            except Exception as e:print(name,'fine nonlinear exception',type(e).__name__,str(e),flush=True)
            todo.remove(name)
        if todo:time.sleep(12)
