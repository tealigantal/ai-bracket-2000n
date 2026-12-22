"""Compare fresh CCX steel controls against published non-entrant records only."""
from pathlib import Path
from bench import write,read,entry
from scoring import verify_identity,check_job
from mesh import Assembly
import json
import argparse

def verify(root):
    checks=[]
    for case in ('reference','edge','proof'):
        for g in (1,2):
            filename=f'{case}-{g}.json'
            z=read(root/'reference'/filename)
            old=read(Path('../results/checks/reference')/filename)
            verify_identity(Assembly(entry('reference'),g),case,z)
            assert not check_job(z) and old==z
            checks.append(dict(filename=filename,sha=z['input_sha256'],identical=True))
    return checks

if __name__=='__main__':
    q=argparse.ArgumentParser()
    q.add_argument('--root',type=Path,default=Path('results/controls'))
    args=q.parse_args()
    print(json.dumps(verify(args.root),indent=2))
