"""Four locked cameras at the same simulation time. Run through Blender in the background."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


def view(index,pitch):
    assert 0<=index<4
    lane=index*pitch
    return (lane+109.,-9.,-80.),(lane,-2.,-76.),53.,0.,9.5


def source():
    return sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def main():
    home=Path(__file__).resolve().parent
    sys.path[:0]=[str(home.parent),str(home)]
    import render
    from fracture.force_path import PITCH,FPS,law
    from force_dial import dial
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',choices=('sheet-test','sheet'),required=True)
    args,extra=cli.parse_known_args(sys.argv[sys.argv.index('--')+1:])
    if any(k.startswith('--folder') for k in extra):raise ValueError('Use --output')
    render.CACHE=render.CACHE/'force'
    root=render.CACHE/args.output
    root.mkdir(exist_ok=True,parents=True)
    info=json.loads((render.CACHE/'exposure.json').read_text(encoding='utf8'))
    frozen=info['common_ms']
    assert max(0,frozen)<min(info['ends_ms'].values())
    evidence=dict(code=source(),ms=frozen,N=law(frozen),cameras=[view(i,PITCH) for i in range(4)])
    stamp=root/'fixed.json'
    data=json.dumps(evidence,indent=2,allow_nan=False)+'\n'
    if stamp.is_file() and stamp.read_text()!=data:raise ValueError('Camera changed')
    stamp.write_text(data,encoding='ascii',newline='\n')
    class Fixed(render.Rig):
        def __init__(self,i):
            super().__init__(i)
            dial(i)(law(frozen))
        def update(self,frame):
            super().update(frozen)
    def still(camera,scene):
        scene.render.use_motion_blur=False
        scene.frame_start=0
        scene.frame_end=3
    render.Rig=Fixed
    render.COUNT=4
    render.shutter_path=still
    render.camera=lambda t:view(round(t*FPS),PITCH)
    render.stroke=lambda t:0.
    sys.argv=['blender','--','--folder',str(root)]+extra
    print('Fixed views at',frozen,'ms',law(frozen),'N',flush=True)
    render.main()


if __name__=='__main__':main()
