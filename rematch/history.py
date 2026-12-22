"""Collect values from the public CCX records into a flat, spreadsheet-readable file."""
import argparse
import csv
from pathlib import Path

from bench import ROOT, OFFICIAL, read
from design import STOCK
from experiment import PRIMARY


def files(root,name):
    for level in (1,2,3):
        for case in PRIMARY:
            if level!=3 or case in ('reference','edge'):
                yield case,root/name/f'{case}-{level}.json'
        yield 'offset',root/'supplement'/name/f'offset-{level}.json'
    yield 'hold20',root/name/'hold20-2.json'


def row(name,case,file,root,z,i,s,d):
    # Displacements here are signed raw coordinates measured from the original geometry.
    ref = next((v for v in z['states'] if v['phase']=='preload'),None)
    delta = (s['patch_mm'][2]-ref['patch_mm'][2]
             if ref is not None and s['time']>=ref['time'] else None)
    out = dict(design=name,case=case,mesh=z['level'],elements=z['elements'],step=i,
               phase=s['phase'],time_s=s['time'],duration_s=s['seconds'],
               normal_N=s['normal'],lateral_N=s['lateral'],torque_Nm=s['torque'],
               offset_y_mm=s['offset'],x_mm=s['patch_mm'][0],y_mm=s['patch_mm'][1],
               z_mm=s['patch_mm'][2],from_preload_z_mm=delta,pad_center_z_mm=s['center_mm'][2],
               left_mount_z_N=s['RF_N']['left'][2],right_mount_z_N=s['RF_N']['right'][2],
               fork_z_N=s['RF_N']['fork'][2],force_imbalance_N=s['force_error_N'],
               moment_imbalance_Nmm=s['moment_error_Nmm'],plastic_model=int(z['plastic']))
    for part,fields in s['fields'].items():
        grade = d['cheeks' if part in ('left','right') else part][0]
        out[part+'_peak_MPa'] = fields['mises_MPa']
        out[part+'_stress_over_initial_yield'] = fields['mises_MPa']/STOCK[grade].sy
        out[part+'_peak_peeq'] = fields.get('peeq')
    out['source'] = file.relative_to(root).as_posix()
    return out


def export(root,target):
    writer = None
    count = 0
    target.parent.mkdir(exist_ok=True,parents=True)
    tmp = target.with_suffix('.tmp')
    with tmp.open('w',encoding='utf8',newline='') as stream:
        for name in OFFICIAL:
            d = read(root/name/'design.json')['design']
            for case,file in files(root,name):
                z = read(file)
                for i,s in enumerate(z['states'],1):
                    data = row(name,case,file,root,z,i,s,d)
                    if writer is None:
                        writer = csv.DictWriter(stream,fieldnames=list(data),lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(data)
                    count += 1
    tmp.replace(target)
    print(target,count,'time points')
    return count


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT/'results')
    p.add_argument('--out',type=Path,default=ROOT/'work'/'history.csv')
    a = p.parse_args()
    export(a.root,a.out)
