"""Non-entrant experiment. Same maximum dimensions, different steel grades only."""
import argparse
from hashlib import sha256
from pathlib import Path

from bench import ROOT, Assembly, read, write, deck, run, summarize
from design import presets, quote
from mechanism import fit
from offset import series
from scoring import check_job
from submissions import verify_protocol


def designs():
    library = presets()
    base = library['max_steel']
    q = library['max_premium']
    return dict(ordinary=base,output_only={**base,'output':q['output']},premium=q)


def compare(root,levels):
    verify_protocol()
    for g in levels:
        for key,d in designs().items():
            p = root/'all_sizes'/key
            info = dict(design=d,bill=quote(d),fit=fit(d))
            if info['bill']['within_budget'] or info['fit']['interference']:
                raise ValueError('unexpected control')
            write(p/'design.json',info)
            file = p/f'offset-{g}.json'
            m = Assembly(d,g)
            steps = series()
            if file.exists():
                z = read(file)
            else:
                z = run(m,steps)
                z['summary'] = summarize(z)
                z['review'] = check_job(z)
            if (sha256(deck(m,steps)).hexdigest()!=z['input_sha256'] or
                    z['review']!=check_job(z)):
                raise ValueError('control mismatch')
            write(file,z)
            print(key,g,info['bill']['points'],z['review'],z['summary']['levels'][-1],
                  'zero_mm',z['states'][-1]['patch_mm'][2],flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--levels',type=int,choices=[1,2],nargs='+',default=[1,2])
    p.add_argument('--root',type=Path,default=ROOT/'work'/'controls')
    a = p.parse_args()
    compare(a.root,a.levels)
