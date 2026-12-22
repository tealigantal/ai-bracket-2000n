"""Non-competing thicker nylon pad, same steel reference geometry upstream."""
import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from compute import single
from bench import entry,read,write,quote,travel
from scoring import judge
from submissions import verify_protocol

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('work/replay/controls'))
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    n='poly_pad'
    verify_protocol()
    folder=a.root/n
    if not a.check:
        d=entry(n)
        write(folder/'design.json',dict(design=d,bill=quote(d),fit=travel(d)))
        cases=[(c,g) for g in (1,2,3) for c in ['reference','edge']+(
            ['basic','stiffness','proof','centre','left','right','challenge','contact'] if g<3 else [])+(['hold20'] if g==2 else [])]
        with ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(single,a.root,n,c,g) for c,g in cases if not (folder/f'{c}-{g}.json').exists()]
            for f in futures:f.result()
    r=judge(a.root,n)
    print(r)
    if not a.check: write(folder/'review.json',r)
    else:assert r==read(folder/'review.json')
