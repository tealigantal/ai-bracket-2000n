"""Background Blender runner for the direct-force film, with real-time gauges."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE)]
from fracture import force_path as path
from force_dial import dial
import render


def digest():
    h=sha256()
    for source in ('force_render.py','force_dial.py','force_path.py','ramp_motion.py'):
        h.update((HERE/source).read_bytes().replace(b'\r\n',b'\n'))
    return h


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',choices=['study','master','draft','stills'],default='master')
    flags,extra=parser.parse_known_args(sys.argv[sys.argv.index('--')+1:])
    if any(k.startswith('--folder') for k in extra):raise ValueError('Use --output')
    render.CACHE=render.CACHE/'force'
    plan=render.CACHE/'exposure.json'
    code=digest()
    code.update(plan.read_bytes().replace(b'\r\n',b'\n'))
    info=json.loads(plan.read_text(encoding='utf8'))
    root=render.CACHE/flags.output
    root.mkdir(parents=True,exist_ok=True)
    stamp=root/'path.txt'
    if stamp.exists() and stamp.read_text().strip()!=code.hexdigest():
        raise ValueError('Flight, code or data changed, use a fresh folder')
    stamp.write_text(code.hexdigest()+'\n',encoding='ascii')
    common=info['common_ms']
    final=info['last_ms']
    path.check(common,final)
    class Driven(render.Rig):
        def __init__(self,i):
            super().__init__(i)
            self.reading=dial(i)
            self.end_ms=info['ends_ms'][path.NAMES[i]]
        def update(self,t):
            # The camera keeps rolling. Each bay is held at its own limit.
            live=min(t,self.end_ms)
            super().update(live)
            self.reading(path.law(live))
    render.Rig=Driven
    render.COUNT=path.TOTAL
    render.camera=path.camera
    render.stroke=lambda t:path.time_at(t,common,final)
    sys.argv=['blender','--','--folder',str(root)]+extra
    render.main()


if __name__=='__main__':main()
