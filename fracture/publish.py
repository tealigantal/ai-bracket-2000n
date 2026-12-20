"""Pack the local history files for CPU-only review. Never calls an AI service."""
import argparse
from pathlib import Path

from .comparison import table
from .evidence import RESULT,FOLDER,export,dump,load
from .ring import WORK,RELEASE,revision
from . import surface,smooth,dense,hull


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
        if folder in (surface.WORK,smooth.WORK,dense.WORK,hull.WORK):
            kind={s.WORK:s for s in (surface,smooth,dense,hull)}[folder]
            assert check['surface_revision']==kind.revision()
        else:
            assert check['ring_revision']==revision()
        dump(out/'proof.json',check)


def coupons():
    from .check_gauge import review
    from .perforated import verify
    for folder,pattern,check,output in (
        (Path('work'),'gauge-*.json',review,RESULT/'gauges'),
        (Path('work/perforated'),'R*-G*-v*.json',verify,RESULT/'perforated')):
        for f in sorted(folder.glob(pattern)):
            check(f)
            output.mkdir(parents=True,exist_ok=True)
            target=output/f.name
            if target.exists() and load(target)!=load(f):
                raise ValueError('Would replace a released coupon: '+str(target))
            target.write_text(f.read_text(encoding='utf8').strip()+'\n',encoding='utf8',newline='\n')


def publish(branches):
    for branch in branches:
        folder,out={'axis':(FOLDER,RESULT),'ring':(WORK,RELEASE),
                    'extended':(Path('work/extended'),RESULT/'extended'),
                    'surface':(surface.WORK,surface.RELEASE),
                    'smooth':(smooth.WORK,smooth.RELEASE),
                    'dense':(dense.WORK,dense.RELEASE),
                    'hull':(hull.WORK,hull.RELEASE)}[branch]
        pack(folder,out)
        if branch in ('surface','smooth','dense','hull') and (out/'summary.json').is_file():
            from .terminal import collect
            from .surface_screen import build
            pack(folder/'extended',out/'extended')
            if (out/'extended'/'summary.json').is_file():
                collect(out/'extended',folder/'extended')
            build({'surface':surface,'smooth':smooth,'dense':dense,'hull':hull}[branch])
    if 'dense' in branches and (dense.RELEASE/'summary.json').is_file():
        from .dense_spacing import save as precise_spacing,NAMES
        if all((dense.RELEASE/'snapshots'/(n+'-centre-main.json')).exists() and
               (hull.RELEASE/'cases'/(n+'-centre-main.json')).exists() for n in NAMES):
            precise_spacing()
    if 'hull' in branches and (hull.RELEASE/'summary.json').is_file():
        from .spacing import save as publish_spacing
        publish_spacing()
        if (hull.RELEASE/'extended'/'summary.json').exists():
            from .hull_clearance import save as check_pins
            check_pins()
    if 'extended' in branches and (RESULT/'extended'/'summary.json').is_file():
        from .terminal import collect
        collect()
    if 'hull' in branches and (hull.WORK/'checkpoints.json').exists():
        from .hull_replay import TRIAL,FILE as controls,verify
        verify(TRIAL)
        controls.parent.mkdir(exist_ok=True,parents=True)
        dump(controls,load(TRIAL))
    coupons()
    (RESULT/'comparison.csv').write_text(table(),encoding='utf8',newline='\n')
    from .transmission import save as publish_transmission
    publish_transmission()
    from .forces import page,FILE
    FILE.write_text(page(),encoding='utf8',newline='\n')
    from .inclusion import save as check_overlap
    check_overlap()
    from .report import save
    save()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    choices=['axis','ring','extended','surface','smooth','dense','hull']
    parser.add_argument('--branches',nargs='+',choices=choices,default=choices)
    publish(parser.parse_args().branches)
