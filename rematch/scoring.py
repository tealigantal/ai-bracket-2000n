"""Predeclared rules. Numerical eligibility never implies safety or crack resistance."""
from pathlib import Path
import math
from bench import OFFICIAL, entry, ROOT, read, write, summarize, schemes, deck, Assembly
from design import quote
from mechanism import fit
import hashlib

LIMITS = {'longitudinal':2.,'lateral':4.,'stiffness':5.,'proof':5.,
          'centre':5.,'left':5.,'right':5.}
CASES = ('basic','stiffness','proof','centre','left','right')
LOADS = ('centre','left','right')
GRID_TOL = {'reference':.02,'edge':.03}
TIE = .02


def relative(a,b):
    return abs(a-b)/max(1.e-10,abs(b))


def outside(s):
    return (max(map(abs,s['edges_mm']))>15 or
            max((f.get('peeq',0) for f in s['fields'].values()),default=0)>.1)


def check_job(z):
    errors = []
    if z['balance_error']>=.001 or z['warnings']:
        errors.append('solver or equilibrium')
    if summarize(z)!=z['summary']:
        errors.append('summary disagrees with states')
    for s in z['states']:
        if s['normal']:
            force = abs(s['RF_N']['fork'][2]+4*s['normal'])
            if force>max(.05,.001*4*abs(s['normal'])):
                errors.append('lever equilibrium')
        if any(not math.isfinite(v) for v in s['center_mm']+s['edges_mm']):
            errors.append('non-finite gauges')
        if outside(s):
            errors.append('outside small-displacement study')
    return sorted(set(errors))


def metrics(z):
    data = {key:case['summary'] for key,case in z.items()}
    return {'longitudinal':data['basic']['longitudinal_mm'],
            'lateral':data['basic']['lateral_mm'],
            'stiffness':abs(data['stiffness']['loaded_mm']),
            **{key:abs(data[key]['from_preload_mm']) for key in ('proof',*LOADS)}}


def verify_identity(m,case,z):
    steps,plastic = schemes()[case]
    h = hashlib.sha256(deck(m,steps,plastic)).hexdigest()
    if (z['input_sha256']!=h or z['level']!=m.level or
        [s['phase'] for s in z['states']]!=[s.phase for s in steps]):
        raise ValueError('unexpected input / sequence '+case)


def proof_of_concept(folder):
    beam = read(folder/'beam.json')
    if len(beam)!=3 or beam[-1]['relative_error']>.01:
        raise ValueError('cantilever check')
    checks = {'beam_error':beam[-1]['relative_error']}
    for name in ('reference','pliant','weak'):
        vals = []
        for level in (1,2):
            z = read(folder/name/f'proof-{level}.json')
            verify_identity(Assembly(entry(name),level),'proof',z)
            if check_job(z):
                raise ValueError([name,check_job(z)])
            vals.append(z['summary'])
        checks[name] = vals
    for s in checks['reference']:
        assert abs(s['same_force_mm'])<1.e-5 and s['peak_peeq']==0
    for s in checks['pliant']:
        assert s['peak_peeq']>0 and .1<s['from_preload_mm']<5
    for s in checks['weak']:
        assert s['peak_peeq']>0 and s['from_preload_mm']>5
    ref = folder/'reference'
    for case,tolerance in GRID_TOL.items():
        values = []
        for level in (1,2,3):
            z = read(ref/f'{case}-{level}.json')
            m = Assembly(entry('reference'),level)
            verify_identity(m,case,z)
            assert not check_job(z)
            values.append(z['summary']['peak_mm'])
        assert relative(*values[1:])<tolerance
        checks[case+'_mesh_mm'] = values
    B = read(ref/'contact-2.json')
    for name,case in [('N2000','reference'),('right','edge')]:
        assert relative(B['tied'][name]['patch_mm'][2],checks[case+'_mesh_mm'][1])<1.e-4
    assert max(s['balance_error'] for c in B['cases'] for s in c['probes'].values())<1.e-5
    for case in ('basic','stiffness',*LOADS):
        assert not check_job(read(ref/f'{case}-1.json'))
    checks['contact_005_mm'] = next(c['probes']['N2000']['center_mm'][2]
        for c in B['cases'] if c['gap_mm']==.05 and c['kn_N_mm3']==1.e5)
    return checks


def judge(folder,name):
    design = entry(name)
    b = quote(design)
    issues = []
    fails = []
    if not b['within_budget']:
        fails.append('budget')
    if fit(design)['interference']:
        fails.append('assembly')
    histories = {}
    for level in (1,2,3):
        m = Assembly(design,level)
        z = {}
        for k in ((*CASES,*GRID_TOL) if level<3 else GRID_TOL):
            job = read(folder/name/f'{k}-{level}.json')
            verify_identity(m,k,job)
            z[k] = job
            for part in ('arm','pad','left','right'):
                key='cheeks' if part in ('left','right') else part
                if design[key][0]=='P' and max(s['fields'][part].get('peeq',0) for s in job['states'])>.0377-131.08/9228:
                    issues.append(f'{k}-{level}: {part} PA6-GF30 beyond tensile proxy')
            issues.extend([f'{k}-{level}: {reason}' for reason in check_job(job)])
        histories[level] = z
    Q = [metrics(histories[i]) for i in (1,2)]
    for key,limit in LIMITS.items():
        states = [q[key]<=limit for q in Q]
        if states[0]!=states[1]:
            issues.append(key+' threshold changes with mesh')
        elif not states[1]:
            fails.append(key)
    change = {}
    for key,tol in GRID_TOL.items():
        u,v = [histories[i][key]['summary']['peak_mm'] for i in (2,3)]
        change[key] = relative(u,v)
        if change[key]>=tol:
            issues.append(key+' mesh tolerance')
    S = {k:v['summary'] for k,v in histories[2].items()}
    U = {k:abs(S[k]['loaded_mm']) for k in LOADS}
    if relative(U['left'],U['right'])>.001:
        issues.append('asymmetric mirror check')
    C = read(folder/name/'contact-2.json')
    for probe,case in [('N2000','reference'),('right','edge')]:
        if relative(C['tied'][probe]['patch_mm'][2],S[case]['peak_mm'])>=1.e-4:
            issues.append('elastic cross-check '+probe)
    if any(s['balance_error']>1.e-5 for c in C['cases'] for s in c['probes'].values()):
        issues.append('sensitivity equilibrium')
    status = 'review' if issues else 'excluded' if fails else 'eligible'
    return dict(name=name,points=b['points'],net_g=b['net_g'],status=status,
                failures=fails,review=issues,mesh_change=change,metrics=Q,
                loaded_mm=U,worst_mm=max(U.values()),proof=S['proof'],
                max_peeq_2000=max(S[k]['peak_peeq'] for k in LOADS))


def decide(rows):
    valid = [r for r in rows if r['status']=='eligible']
    best = min((r['worst_mm'] for r in valid),default=None)
    return [r['name'] for r in valid if r['worst_mm']<=best*(1+TIE)]


def ranking(root):
    rows = []
    for name in OFFICIAL:
        try:
            rows.append(judge(root,name))
        except (ValueError,KeyError,FileNotFoundError) as exc:
            rows.append(dict(name=name,status='review',review=[type(exc).__name__]))
    valid = [r for r in rows if r['status']=='eligible']
    cheapest = min((r['points'] for r in valid),default=None)
    return dict(winners=[r['name'] for r in valid if r['points']==cheapest],
                stiffness_winners=decide(rows),rows=rows)


if __name__=='__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=ROOT/'work'/'replay')
    p.add_argument('--controls',action='store_true')
    a = p.parse_args()
    if a.controls:
        print(proof_of_concept(a.root))
    else:
        q = ranking(a.root)
        write(a.root/'ranking.json',q)
        print(q)
