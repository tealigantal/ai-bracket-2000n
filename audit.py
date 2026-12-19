"""Offline consistency checks for the released data. Does not change the scoring rules."""
import argparse
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import numpy as np

from bench import ROOT, OFFICIAL, entry, read, write, schemes, deck, Assembly
from design import quote
from deformation import OFFSETS, crosscheck
from experiment import PRIMARY, keep
from geometry import boundary
from mechanism import travel
from offset import series
from reverse_hold import reverse
from scoring import check_job, ranking, relative
from submissions import verify_protocol


def require(value, what):
    if not value:
        raise ValueError(what)


def check_record(m,z,steps,plastic):
    """Rebuild input including constraints. Also verify all loads, times and labels."""
    require(z['input_sha256']==sha256(deck(m,steps,plastic)).hexdigest(),'deck digest')
    require((z['level'],z['elements'],z['nodes'],z['plastic'])==
            (m.level,len(m.hex),len(m.nodes),plastic),'mesh or material')
    require(len(z['states'])==len(steps),'step count')
    forces = [np.linalg.norm([st.normal,st.lateral,1000*st.torque/35]) for st in steps]
    reference = max(1.,*forces)
    balance = 0.
    elapsed = 0.
    for st,s in zip(steps,z['states']):
        elapsed += st.seconds
        require(all(s[k]==v for k,v in asdict(st).items()) and s['time']==elapsed,'time or load')
        require(set(s['fields'])==set(m.group),'missing part')
        require(np.allclose(s['applied_N'],[0,st.lateral,st.normal],atol=1.e-6),'foot load')
        require(set(s['RF_N'])=={'fork','left','right'},'missing reaction')
        net = np.sum([s['applied_N'],*s['RF_N'].values()],axis=0)
        error = float(np.linalg.norm(net))
        require(abs(error-s['force_error_N'])<1.e-7,'reaction sum')
        balance = max(balance,error/reference,s['moment_error_Nmm']/(300*reference))
        require(abs(s['patch_mm'][2]-s['edges_mm'][1+st.offset//35])<1.e-10,'gauge')
        require(abs(s['center_mm'][2]-s['edges_mm'][1])<1.e-10,'central gauge')
        if st.normal:
            require(abs(s['applied_Nmm'][0]-st.offset*st.normal)<.001,'eccentric moment')
            require(abs(s['applied_Nmm'][1]+300*st.normal)<.001,'central moment')
        if st.torque:
            require(abs(s['applied_Nmm'][0]-1000*st.torque)<.001,'torsion moment')
    require(abs(balance-z['balance_error'])<1.e-8,'balance normalization')
    return check_job(z)


def check_surface(m,ids,z,raw,case):
    require(z['input_sha256']==raw['input_sha256'],'field source')
    require((ids+1).tolist()==raw['elements'],'surface cell ids')
    phases = {s['phase']:s for s in z['states'] if keep(case,s['phase'])}
    require(set(phases)==set(raw['states']),'surface phases')
    groups = {name:np.isin(ids,np.array(cells)-1) for name,cells in m.group.items()}
    for phase,s in phases.items():
        for key,name,scale in (('mises_x10','mises_MPa',10),('peeq_x1e6','peeq',1.e6)):
            a = np.asarray(raw['states'][phase][key])
            require(a.shape==ids.shape and a.dtype.kind in 'iu' and a.min()>=0,'surface encoding')
            for group,mask in groups.items():
                require(a[mask].max()<=s['fields'][group][name]*scale+.50001,'surface maximum')
    return len(phases)


def overload_rows(z):
    by_phase = {s['phase']:s for s in z['states']}
    out = []
    for level in z['summary']['levels']:
        n = str(level['N'])
        fields = by_phase['peak'+n]['fields']
        parts = {k:v['peeq'] for k,v in fields.items() if v['peeq']>1.e-8}
        u = by_phase['release'+n]['patch_mm'][2]
        out.append(dict(N=level['N'],peak_mm=level['peak_mm'],zero_force_mm=u,
                        max_peeq=level['peeq'],plastic_parts=parts))
    return out


def bearing_check(z,contact,case,level):
    s = z['peak']
    probe = 'N2000' if case=='centre' else 'right'
    control = next(c for c in contact['cases'] if c['gap_mm']==0 and c['kn_N_mm3']==z['kn_N_mm3'])
    u = control['probes'][probe]['patch_mm'][2]
    require(z['level']==level and not z['warnings'] and s['normal']==2000 and
            s['offset']==(0 if case=='centre' else 35),'bearing settings')
    require(abs(u-z['elastic_mm'])<1.e-8,'bearing predictor mismatch')
    require(s['force_error_N']<=2 and s['moment_error_Nmm']<=600,'bearing equilibrium')
    require(z['trace'][-1]['violation_mm']<=2.e-7 and
            z['trace'][-1]['input_sha256']==z['input_sha256'],'open or closed contact')
    peak = max(part['peeq'] for part in s['fields'].values())
    if peak<=1.e-8:
        require(relative(s['patch_mm'][2],u)<1.e-4,'elastic contact mismatch')
    return dict(elastic_mm=u,ccx_mm=s['patch_mm'][2],max_peeq=peak,
                max_violation_mm=z['trace'][-1]['violation_mm'])


def overview(root,name,extra=True):
    p = root/name
    d = entry(name)
    design = read(p/'design.json')
    require(design['design']==d and design['bill']==quote(d),'cost or dimensions '+name)
    motion = travel(d)
    require(not motion['interference'] and design['fit']['interference']==motion['interference'],
            'interference '+name)
    require(len(design['fit']['pre'])==5 and all(v['returned_mm']==0 for v in design['fit']['pre']),
            'rigid sweep '+name)
    report = dict(records=0,steps=0,frames=0,max_balance=0.,main_review=[],
                  centre_overload={},bearing={},offset_overload={},supplement_review=[])
    for g in (1,2,3):
        m = Assembly(d,g)
        if g==2:
            _,owner,node_ids = boundary(m,with_nodes=True)
            ids = np.unique(owner)
            translations = read(root/'geometry'/(name+'-U.json'))['records']
            report['view_displacement_max_error_mm'] = max(
                crosscheck(p,m,k,node_ids,translations[k]) for k in OFFSETS)
        for case in PRIMARY:
            if g==3 and case not in ('reference','edge'):
                continue
            z = read(p/f'{case}-{g}.json')
            steps,plastic = schemes()[case]
            issues = check_record(m,z,steps,plastic)
            report['records'] += 1
            report['steps'] += len(steps)
            report['max_balance'] = max(report['max_balance'],z['balance_error'])
            if issues:
                bucket = 'supplement_review' if case=='overload' else 'main_review'
                report[bucket].append([case,g,issues])
            if g==2 and any(keep(case,s.phase) for s in steps):
                surface = read(p/'fields'/f'{case}.json')
                report['frames'] += check_surface(m,ids,z,surface,case)
            if case=='overload':
                report['centre_overload'][str(g)] = overload_rows(z)
        if g==2:
            rev = read(p/'hold20-2.json')
            require(not check_record(m,rev,reverse(),True),'hold20 audit')
            base = read(p/'basic-2.json')['summary']
            diff = max(abs(base[k]-rev['summary'][k]) for k in ('longitudinal_mm','lateral_mm'))
            require(diff<1.e-6,'plateau change')
            report['reverse_max_change_mm'] = diff
        if g<3:
            contact = read(p/f'contact-{g}.json')
            require(contact['level']==g,'contact grid')
            report['bearing'][str(g)] = {k:bearing_check(
                read(p/f'bearing-{k}-{g}.json'),contact,k,g) for k in ('centre','right')}
        if extra:
            folder = root/'supplement'/name
            z = read(folder/f'offset-{g}.json')
            issues = check_record(m,z,series(),True)
            require(issues==z['review'],'offset review')
            if issues:
                report['supplement_review'].append(['offset',g,issues])
            if g==2:
                report['frames'] += check_surface(m,ids,z,read(folder/'offset-fields.json'),'overload')
            report['offset_overload'][str(g)] = overload_rows(z)
    return report


def audit(root,extra=True):
    verify_protocol()
    rows = ranking(root)
    require(all('worst_mm' in r for r in rows['rows']),'incomplete scores')
    require(rows==read(root/'ranking.json'),'ranking file')
    out = dict(winners=rows['winners'],includes_offset=extra,checks={})
    for name in OFFICIAL:
        row = overview(root,name,extra)
        out['checks'][name] = row
        print(name,row['records'],'primary jobs,',row['steps'],'states,',row['frames'],
              'field frames, max balance',row['max_balance'],
              'review',row['main_review'],row['supplement_review'],flush=True)
    return out


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT/'results')
    p.add_argument('--skip-offset',action='store_true')
    p.add_argument('--save',action='store_true')
    a = p.parse_args()
    summary = audit(a.root,not a.skip_offset)
    if a.save:
        write(a.root/('audit-main.json' if a.skip_offset else 'audit.json'),summary)
