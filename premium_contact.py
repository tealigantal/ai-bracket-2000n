"""How sensitive is the small plastic signal on the non-entrant premium control?"""
import argparse
from pathlib import Path

import elastic
from bench import ROOT, Assembly, Step, entry, read, write
from peak_contact import KN, TOL, evaluate, test_end
from submissions import verify_protocol

STIFFNESS = (50000,100000,200000)


def study(root,values=STIFFNESS,check=False):
    verify_protocol()
    folder = root/'supplement/max_premium'
    step = Step('right',5000,35)
    rows = []
    for g in (1,2,3):
        m = Assembly(entry('max_premium'),g)
        baseline = read(folder/f'peak-right-{g}.json')
        for kn in values:
            if kn==KN:
                z = baseline
            else:
                file = folder/f'kn-{kn}-{g}.json'
                if check or file.exists():
                    z = read(file)
                else:
                    contact = elastic.Contact(m,elastic.assemble(m),kn)
                    z = dict(level=g,kn_N_mm3=kn,tolerance_mm=TOL,ideal=baseline['ideal'],
                             unilateral=test_end(m,step,contact,kn))
                    del contact
                    write(file,z)
            if z['ideal']!=baseline['ideal']:
                raise ValueError('unmatched ideal endpoint')
            result = evaluate(m,step,z,kn)
            record = dict(level=g,kn_N_mm3=kn,iterations=result['iterations'])
            if 'contact' not in result:
                record['review'] = result['review']
            else:
                peak = z['unilateral']['peak']['fields']['output']
                a = result['contact']
                record.update(patch_mm=a['patch_mm'],max_peeq=a['peeq'],
                              plastic_parts=a['plastic_parts'],output_peak_MPa=peak['mises_MPa'],
                              output_peeq=peak['peeq'],max_violation_mm=result['max_violation_mm'])
            rows.append(record)
            print(g,kn,record.get('output_peeq','review'),record.get('patch_mm'),flush=True)
    if tuple(values)==STIFFNESS:
        file = folder/'contact-stiffness.json'
        if check:
            if read(file)!=rows:
                raise ValueError('contact stiffness summary')
        else:
            write(file,rows)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--kn',type=int,nargs='+',choices=STIFFNESS,default=STIFFNESS)
    p.add_argument('--check',action='store_true')
    a = p.parse_args()
    study(a.root,a.kn,a.check)
