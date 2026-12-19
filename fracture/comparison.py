"""One auditable row per case, including censored and interrupted histories."""
import csv
import io
from pathlib import Path

import numpy as np

from .evidence import RESULT,load
from .faces import separate
from .series import Config,travel


def values(directory,row):
    data=load(directory/'cases'/(row['case']+'.json'))
    diagnostics=np.array(data['diagnostics'])
    err=row['checks']
    first=row['first_loss']
    pre=diagnostics[:,0]<(first['step'] if first else np.inf)
    qmin=float(diagnostics[pre,8].min())
    qmax=float(diagnostics[pre,9].max())
    qlast=float(diagnostics[:,8].min())
    stage='local_loss' if first else 'none_observed'
    if row['status'] in ('contact_search','numerical_limit'):
        stage='censored_numerics'
    elif row['status']=='face_turned':
        stage='face_turned'
    elif row['status']=='patch_lost':
        stage='patch_lost'
    elif row['paths']['shoe_free'] or row['paths']['arm_span']:
        stage='metal_path_lost'
    elif row['paths']['positive_z'] or row['paths']['negative_z']:
        stage='ligament_cut'
    onset=row['onset']
    def when(p):
        return round(p['trigger_head_mm'],3) if p else ''
    def at(p):
        return p['last_intact_sample']['foot_N'] if p else ''
    half=row['half_load_10mm']
    low=row['lowest_10mm']
    paths=row['paths']
    cfg=Config(**data['config'])
    dead=np.zeros(data['cells'],int)
    for eid,step,*_ in data['deleted']:dead[eid-1]=step
    by_face=separate(cfg.name,cfg.grid,cfg.offset,dead)
    for key,item in paths.items():
        if item:assert by_face[key] and by_face[key]<=item['step']
    def faces(key):
        step=by_face[key]
        return round(float(travel((step-1)*data['dt_ms'],cfg)),3) if step else ''
    def earliest(*keys):
        return min((paths[k] for k in keys if paths[k]),key=lambda q:q['step'],default=None)
    side=earliest('negative_z','positive_z')
    span=earliest('arm_span','shoe_free')
    return dict(solver={0:'fixed',1:'axis',2:'ring',3:'surface',4:'smooth',5:'dense',6:'hull'}[cfg.sliding],
                travel_limit_mm=data.get('upper_mm',160.),
                case=row['case'],grid=row['grid'],offset_mm=row['offset'],
                stage=stage,stop=row['status'],max_before_first_or_observed_N=row['peak']['foot_N'],
                at_head_mm=row['peak']['head_mm'],at_shoe_mm=row['peak']['shoe_mm'],
                onset_part=onset['part'] if onset else '',onset_N=at(onset),
                loss_part=first['part'] if first else '',loss_head_mm=when(first),
                last_before_loss_N=at(first),
                negative_ligament_cut_mm=when(row['paths']['negative_z']),
                positive_ligament_cut_mm=when(row['paths']['positive_z']),
                before_ligament_cut_N=at(side),
                max_until_ligament_cut_N=side['max_to_event_N'] if side else '',
                arm_span_lost_mm=when(row['paths']['arm_span']),
                shoe_free_mm=when(row['paths']['shoe_free']),
                before_metal_path_lost_N=at(span),
                max_until_metal_path_lost_N=span['max_to_event_N'] if span else '',
                output_end_to_end_lost_mm=when(row['paths']['output_pin']),
                pivot_end_to_end_lost_mm=when(row['paths']['pivot_pin']),
                face_negative_cut_mm=faces('negative_z'),face_positive_cut_mm=faces('positive_z'),
                face_span_lost_mm=faces('arm_span'),face_shoe_free_mm=faces('shoe_free'),
                face_output_lost_mm=faces('output_pin'),face_pivot_lost_mm=faces('pivot_pin'),
                below_half_10mm_end=half['head_end_mm'] if half else '',
                lowest_10mm_N=low['mean_foot_N'] if low else '',
                lowest_10mm_fraction=low['fraction'] if low else '',
                min_J_before=round(qmin,4),max_J_before=round(qmax,4),min_J=round(qlast,4),
                peak_KE_internal=err['kinetic_internal_peak'],
                peak_force_imbalance=err['support_imbalance_peak'],
                max_work_error=err['work_error_max_after_5mm'],
                max_bearing_gap_mm=err['max_gap_to_first_mm'],
                largest_tilt_deg=round(float(np.degrees(np.arccos(
                    np.clip(err['min_face_cos_to_first'],-1,1)))),2),
                end_head_mm=row['end_head_mm'],eroded=row['cut_count'],
                evidence=directory.relative_to(RESULT).joinpath(
                    'cases',row['case']+'.json').as_posix())


def all_cases():
    for directory in [RESULT,RESULT/'ring',RESULT/'extended',RESULT/'surface',RESULT/'surface'/'extended',
                      RESULT/'smooth',RESULT/'smooth'/'extended',RESULT/'dense',RESULT/'dense'/'extended',
                      RESULT/'hull',RESULT/'hull'/'extended']:
        if (directory/'summary.json').is_file():
            for row in load(directory/'summary.json'):
                yield values(directory,row)


def table():
    rows=list(all_cases())
    s=io.StringIO()
    out=csv.DictWriter(s,fieldnames=rows[0].keys(),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return s.getvalue()


if __name__=='__main__':
    (RESULT/'comparison.csv').write_text(table(),encoding='utf8',newline='\n')
