"""Finite sensitivity matrix, serial runs. The branch never contacts a provider."""
import argparse
from dataclasses import replace
from pathlib import Path
from time import perf_counter

from . import ring, variants, overtravel, reference, check, shared
from .series import OFFICIAL, cases
from .evidence import dump,load
from .gauge import simulate as gauge
from .gpu import Device


def section_benchmarks(duty):
    path=ring.WORK/'proof.json'
    if path.exists() and load(path)['ring_revision']==ring.revision():
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    gpu=shared.Paced(ring.RingDevice(),duty)
    try:
        proof={'ring_revision':ring.revision(),
               'contact':check.contact_check(gpu,distributed=True),
               'low':reference.reference(gpu)}
    finally:
        gpu.close()
    dump(path,proof)


def beyond(duty,profile='main'):
    folder=Path('work/extended')
    source=ring.WORK
    if (source/'variant.txt').read_text().strip()!=ring.revision():
        raise ValueError('Ring version')
    g=shared.Paced(ring.RingDevice(),duty)
    try:
        for key,cfg in cases([profile],[0],OFFICIAL):
            case=source/(key+'.npz')
            overtravel.run(g,replace(cfg,sliding=2),case,folder)
    finally:
        g.close()


def gauges(duty):
    folder=Path('work')
    settings=[(.5,.001),(1.,.0005),(1.,.002)]
    here=Path(__file__).parent
    gpu=shared.Paced(Device('\n'.join((here/f).read_text(encoding='utf8')
                                      for f in ['solid.cu','gauge.cu'])),duty)
    try:
        for speed,flaw in settings:
            path=folder/f'gauge-{speed}-{flaw}.json'
            if path.exists():continue
            rows=[gauge(gpu,label,speed,flaw) for label in ('S355','S690Q')]
            print(speed,flaw,[(r['grade'],r['first_loss']) for r in rows],flush=True)
            dump(path,rows)
    finally:
        gpu.close()


STAGES=('contact','main','beyond','grades','ductility','hardening','speed','coarse',
        'fine','offset','volume','gauges','step','perforated',
        'beyond_coarse','beyond_half_speed','beyond_fine','offset_coarse','offset_fine')


def stage(label,duty):
    if label=='contact':section_benchmarks(duty)
    elif label=='main':ring.simulate(['main'],[0],OFFICIAL,duty)
    elif label=='beyond':beyond(duty)
    elif label.startswith('beyond_'):beyond(duty,label.removeprefix('beyond_'))
    elif label.startswith('offset_'):ring.simulate([label.removeprefix('offset_')],[35],OFFICIAL,duty)
    elif label=='grades':variants.simulate(list(variants.QT),[0],OFFICIAL,duty)
    elif label=='ductility':ring.simulate(['short','long'],[0],OFFICIAL,duty)
    elif label=='hardening':ring.simulate(['soft','hard'],[0],OFFICIAL,duty)
    elif label=='speed':ring.simulate(['half_speed'],[0],OFFICIAL,duty)
    elif label=='coarse':ring.simulate(['coarse'],[0],OFFICIAL,duty)
    elif label=='fine':ring.simulate(['fine'],[0],OFFICIAL,duty)
    elif label=='offset':ring.simulate(['main'],[35],OFFICIAL,duty)
    elif label=='volume':ring.simulate(['volume'],[0,35],OFFICIAL,duty)
    elif label=='gauges':gauges(duty)
    elif label=='step':ring.simulate(['small_step'],[0],OFFICIAL,duty)
    elif label=='perforated':
        from .perforated import run
        run([1,2],[2,4],.6,duty,Path('work/perforated'))
        run([1],[2,4],.3,duty,Path('work/perforated'))
    else:raise ValueError(label)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stages',choices=STAGES,nargs='+',default=STAGES)
    parser.add_argument('--duty',type=float,default=.62)
    flags=parser.parse_args()
    if not 0<flags.duty<=1:raise ValueError('duty')
    for name in flags.stages:
        start=perf_counter()
        print('stage',name,flush=True)
        stage(name,flags.duty)
        print('done',name,round(perf_counter()-start,1),'seconds',flush=True)
