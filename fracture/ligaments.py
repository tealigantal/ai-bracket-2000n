"""Relate two views of the same hole to the original 3-D material paths."""
import argparse
import csv

import numpy as np

from .columns import projection
from .evidence import dump,load,RESULT
from .faces import separate
from .force_ramp import PROFILES,ROOT
from .topology import paths

FOLDER=RESULT/'film'
FILE=FOLDER/'ligaments.json'
SAMPLES=(744,808)


def record(d,frame):
    name='doubao'
    assert d['name']==name and d['profile']=='rise' and d['law']['grid']==2
    t=float(frame['doubao_ms'])
    assert frame['doubao_finished']=='0' and frame['doubao_state']=='one_side_open'
    law=PROFILES['rise']
    assert abs(law.target(t)-float(frame['doubao_applied_N']))<.001
    dead=np.zeros(d['cells'],int)
    for eid,step,*_ in d['losses']:
        if (step-1)*d['dt_ms']<=t:dead[eid-1]=step
    assert np.count_nonzero(dead)==int(frame['doubao_removed'])
    # Test the entire surviving solid by both graph definitions.
    shared_node=paths(law.config(name),dead)
    shared_face=separate(name,2,0,dead)
    for q in [shared_node,shared_face]:
        assert q['negative_z'] and not q['positive_z'] and not q['arm_span']
    sides={'negative_z':[],'positive_z':[]}
    indexes=[]
    for index,(part,points,cells) in enumerate(projection(name,2)['columns']):
        ids=[k for k,_,_ in cells if dead[k-1]]
        if not ids:continue
        assert part==0 and len(ids)==len(cells)==4
        side='negative_z' if np.mean(points,axis=0)[1]<0 else 'positive_z'
        sides[side].extend(ids)
        indexes.append(index)
    assert sorted(sides['negative_z']+sides['positive_z'])==(np.flatnonzero(dead)+1).tolist()
    return dict(frame=int(frame['frame_zero_based']),film_s=float(frame['film_s']),simulation_ms=t,
                shoe_mm=float(frame['doubao_shoe_mm']),force_N=float(frame['doubao_applied_N']),
                removed=int(frame['doubao_removed']),column_indices=indexes,deleted_by_side=sides,
                lost_path_step_shared_vertex=shared_node,lost_path_step_shared_face=shared_face)


def build(write=False):
    d=load(ROOT/'cases'/'doubao-rise.json')
    with (FOLDER/'prescribed.csv').open(encoding='utf8',newline='') as f:
        seen={int(q['frame_zero_based']):q for q in csv.DictReader(f)}
    a,b=(record(d,seen[k]) for k in SAMPLES)
    assert a['removed']==12 and b['removed']==20
    assert len(b['deleted_by_side']['positive_z'])==8 and not a['deleted_by_side']['positive_z']
    assert a['deleted_by_side']['negative_z']==b['deleted_by_side']['negative_z']
    info=dict(name='doubao',case='doubao-rise',frames=[a,b],
              columns_xz_mm=projection('doubao',2)['columns'])
    if write:dump(FILE,info)
    else:assert load(FILE)==info
    print('Verified the two missing regions and surviving connections at frames',*SAMPLES)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    build(parser.parse_args().write)
