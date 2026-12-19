"""Independent check that ±20 N readouts are unchanged by an explicit plateau.

The sealed basic deck has 5 s ramp endpoints and no rate dependence. This
audit separates each ramp from a real 5 s time plateau without re-scoring.
"""
from pathlib import Path
import argparse
from solver import Step, run
from mesh import Assembly
from bench import entry, ROOT, write, summarize
from scoring import check_job


def reverse():
    seq = []
    for key,F,Y in [('front',20,0),('back',-20,0),('right',0,20),('left',0,-20)]:
        seq.extend([Step(key+'_ramp',F,lateral=Y),Step(key,F,lateral=Y,seconds=5.),
                    Step(key+'_off')])
    return seq


def check(root,name,level):
    m = Assembly(entry(name),level)
    z = run(m,reverse())
    z['summary'] = summarize(z)
    if check_job(z):
        raise ValueError(check_job(z))
    write(root/name/f'hold20-{level}.json',z)
    print(name,level,z['summary'],flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('names',nargs='+')
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--level',type=int,choices=[1,2],default=2)
    a = p.parse_args()
    for name in a.names:
        check(a.root,name,a.level)
