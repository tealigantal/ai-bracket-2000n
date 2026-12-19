"""Self-contained force/stroke explorer. One series per published history."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .evidence import RESULT,rolling

HERE=Path(__file__).parent
FILE=RESULT/'forces.html'
LABELS={'main':'中网格','coarse':'粗网格','fine':'细网格',
        'half_speed':'半速','small_step':'缩短时间步','volume':'局部体积权重 15%',
        'short':'较早破坏假设','long':'较晚破坏假设','soft':'低硬化','hard':'高硬化',
        'qt1000':'Q 抗拉 1000 MPa','qt1100':'Q 抗拉 1100 MPa','qt1200':'Q 抗拉 1200 MPa',
        'quarter_speed':'四分之一速','tighter':'压头加硬','fixed_pair':'固定配对'}


def make():
    out=[]
    with (RESULT/'comparison.csv').open(encoding='utf8',newline='') as f:
        for r in csv.DictReader(f):
            stem=r['case']
            name,where,profile=stem.split('-',2)
            path=Path(r['evidence']).with_suffix('.csv')
            assert path.stem==stem and profile in LABELS
            hist=np.loadtxt(RESULT/path,delimiter=',',skiprows=1)
            def avg(a):
                sm=rolling(a,10)
                sm[:9]=np.cumsum(a[:9])/np.arange(1,10)
                return np.r_[0,np.rint(sm)].astype(int).tolist()
            def least(*fields):
                return min((float(r[k]) for k in fields if r[k]),default=None)
            peak=float(r['max_before_first_or_observed_N'])
            h=float(r['at_head_mm'])
            foot=avg(hist[:,2])
            assert abs(foot[round(h*10)]-peak)<1.
            out.append(dict(name=name,where=where,profile=profile,solver=r['solver'],
                            limit=int(float(r['travel_limit_mm'])),stop=r['stop'],
                            stage=r['stage'],peak=peak,at=h,
                            loss=least('loss_head_mm'),part=r['loss_part'],pre=least('last_before_loss_N'),
                            cut=least('positive_ligament_cut_mm','negative_ligament_cut_mm'),
                            cutForce=least('before_ligament_cut_N'),
                            both=bool(r['positive_ligament_cut_mm'] and r['negative_ligament_cut_mm']),
                            span=least('arm_span_lost_mm','shoe_free_mm'),
                            pin=least('output_end_to_end_lost_mm','pivot_end_to_end_lost_mm'),
                            end=float(r['end_head_mm']),source=path.as_posix(),
                            foot=foot,fork=avg(-hist[:,4])))
    assert len(out)==len({r['source'] for r in out})
    return dict(profiles=LABELS,records=out)


def page():
    blob=json.dumps(make(),ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert '<' not in blob
    template=(HERE/'forces.html').read_text(encoding='utf8')
    script=(HERE/'forces.js').read_text(encoding='utf8')
    return template.replace('/*LOGIC*/',script).replace('/*EVIDENCE*/',blob)


def verify():
    assert FILE.read_text(encoding='utf8')==page()
    print('Verified all plotted points, events, peak positions and stop labels')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    a=parser.parse_args()
    target=Path('work/forces.html') if a.preview else FILE
    target.write_text(page(),encoding='utf8',newline='\n')
    print(target,target.stat().st_size)
