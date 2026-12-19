"""Pack the local history files for CPU-only review. Never calls an AI service."""
import argparse
from pathlib import Path

from .comparison import table
from .evidence import RESULT,FOLDER,export,dump,load
from .ring import WORK,RELEASE,revision


def pack(folder,out):
    cases=[p for p in sorted(folder.glob('*.npz')) if not p.stem.endswith(('-frames','.tmp'))]
    if not cases:return
    dest=out/'cases'
    missing={f.stem for f in dest.glob('*.json')}-{p.stem for p in cases}
    if missing:
        raise ValueError('Would orphan existing histories: '+str(missing))
    rows=[export(f,out) for f in cases]
    dump(out/'summary.json',rows)
    print(out,len(rows),'histories')
    proof=folder/'proof.json'
    if proof.is_file():
        check=load(proof)
        assert check['ring_revision']==revision()
        dump(out/'proof.json',check)


def publish(branches):
    for branch in branches:
        folder,out={'axis':(FOLDER,RESULT),'ring':(WORK,RELEASE),
                    'extended':(Path('work/extended'),RESULT/'extended')}[branch]
        pack(folder,out)
    (RESULT/'comparison.csv').write_text(table(),encoding='utf8',newline='\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--branches',nargs='+',choices=['axis','ring','extended'],
                        default=['axis','ring','extended'])
    publish(parser.parse_args().branches)
