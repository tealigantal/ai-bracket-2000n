"""Four independently ray-traced synchronized views, never estimates from stills."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE)]
from fracture import matched as path
import render
from tracking import NAMES


def main():
    flags=argparse.ArgumentParser(description=__doc__)
    flags.add_argument('--bays',nargs='+',choices=NAMES,default=NAMES)
    flags.add_argument('--output',choices=['study','synchronized'],default='synchronized')
    args,extra=flags.parse_known_args(sys.argv[sys.argv.index('--')+1:])
    if any(k.startswith('--folder') for k in extra):raise ValueError('Use --output and --bays')
    render.CACHE=render.CACHE/'guarded'
    root=render.CACHE/args.output
    root.mkdir(parents=True,exist_ok=True)
    seal=root/'path.txt'
    code=sha256()
    for name in ('matched.py','quad_render.py','guarded.py'):
        code.update((HERE/name).read_bytes().replace(b'\r\n',b'\n'))
    if seal.exists() and seal.read_text().strip()!=code.hexdigest():
        raise ValueError('Use fresh matched-camera outputs')
    seal.write_text(code.hexdigest()+'\n',encoding='ascii')
    path.check()
    # These variables live only in this independent background Blender job.
    render.COUNT=path.TOTAL
    render.stroke=path.stroke
    for name in args.bays:
        i=NAMES.index(name)
        render.camera=lambda t:path.lane(i,t)
        sys.argv=['blender','--','--folder',str(root/name)]+extra
        print('Camera',name,flush=True)
        render.main()


if __name__=='__main__':main()
