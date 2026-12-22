"""Matched geometry controls only. No entrants, resubmissions, ranking or GPU."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic
from unittest.mock import patch
import argparse
import hashlib

import bench
import scoring
from design import BASE, quote
from mechanism import travel
from reverse_hold import reverse
from sensitivity import sensitivity
from submissions import verify_protocol


SAME = 'same_steel'
CONTROLS = {SAME: BASE}
for key in ('arm', 'cheeks', 'pad'):
    CONTROLS['same_P_' + key] = {**BASE, key: ['P', *BASE[key][1:]]}
CASES = (*scoring.CASES, *scoring.GRID_TOL, 'challenge')


def prepare(out, check):
    verify_protocol()
    if set(CONTROLS) & set(bench.OFFICIAL):
        raise ValueError('Control must not be an entrant')
    for name, d in CONTROLS.items():
        fit = travel(d)
        bill = quote(d)
        if not bill['within_budget'] or fit['interference']:
            raise ValueError('Invalid control: ' + name)
        record = dict(design=d, fit=fit, bill=bill, non_competitive=True)
        path = out/name/'design.json'
        if path.is_file() and bench.read(path) != record:
            raise ValueError('Different control in existing output: ' + name)
        if not path.exists() and check:
            raise FileNotFoundError(path.name)
        if not path.exists():
            bench.write(path, record)


def run_case(out, name, case, level, check):
    start = monotonic()
    m = bench.Assembly(CONTROLS[name], level)
    path = out/name/f'{case}-{level}.json'
    source = 'new'
    if case == 'contact':
        if path.exists():
            z = bench.read(path)
            source = 'saved'
        elif check:
            raise FileNotFoundError(path.name)
        else:
            z = sensitivity(m)
            bench.write(path, z)
        if z['level'] != level or [r['gap_mm'] for r in z['cases']] != [0.,.02,.05,.10]:
            raise ValueError('Incomplete contact control ' + name)
    else:
        steps, plastic = (reverse(), True) if case == 'hold20' else bench.schemes()[case]
        reference = bench.ROOT/'results'/'controls'/'reference'/path.name
        if path.exists():
            source = 'saved'
            z = bench.read(path)
        elif check:
            raise FileNotFoundError(path.name)
        elif name == SAME and reference.is_file():
            source = 'reference'
            z = bench.read(reference)
        else:
            z = bench.run(m, steps, plastic)
            z['summary'] = bench.summarize(z)
        if case == 'hold20':
            if z['input_sha256'] != hashlib.sha256(bench.deck(m,steps,plastic)).hexdigest():
                raise ValueError('Unexpected hold20 input')
            if scoring.check_job(z) or [s.phase for s in steps] != [s['phase'] for s in z['states']]:
                raise ValueError('Invalid hold20 states')
        else:
            scoring.verify_identity(m, case, z)
        if bench.summarize(z) != z['summary']:
            raise ValueError('Invalid summary ' + path.name)
        if source != 'saved':
            bench.write(path, z)
    elapsed = round(monotonic()-start, 3)
    print(name, case, level, source, elapsed, flush=True)
    return dict(name=name, case=case, level=level, source=source, elapsed_s=elapsed,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def summary(out):
    rows = []
    # Only the name lookup is redirected, in this process, to the fixed
    # non-competitive designs. Use the frozen judge without changing thresholds.
    with patch.object(scoring, 'entry', CONTROLS.__getitem__):
        for name, d in CONTROLS.items():
            row = scoring.judge(out, name)
            hold = bench.read(out/name/'hold20-2.json')['summary']
            row['low_force_hold_delta_mm'] = {
                axis: hold[axis+'_mm'] - row['metrics'][1][axis] for axis in ('longitudinal','lateral')}
            challenge = bench.read(out/name/'challenge-2.json')
            row['challenge_2500'] = challenge['summary']
            row['challenge_flags'] = scoring.check_job(challenge)
            changed = next((k for k in BASE if d[k] != BASE[k]), None)
            row['only_change'] = changed
            if changed:
                parts = ('left','right') if changed == 'cheeks' else (changed,)
                def peak(case):
                    job = bench.read(out/name/f'{case}-2.json')
                    return max(s['fields'][p].get('peeq',0) for p in parts for s in job['states'])
                row['P_peak_peeq'] = {case:peak(case) for case in (*scoring.CASES,'challenge')}
                if row['P_peak_peeq']['challenge'] > .0377-131.08/9228:
                    row['challenge_flags'].append('PA6-GF30 beyond tensile proxy')
            rows.append(row)
    return dict(non_competitive=True, shared_steel_control=SAME, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=bench.ROOT/'work'/'extra')
    parser.add_argument('--check', action='store_true', help='audit a completed folder without solving')
    parser.add_argument('--jobs', type=int, choices=(1,2), default=2)
    opts = parser.parse_args()
    out = opts.root
    start = monotonic()
    prepare(out,opts.check)
    tasks = [(n,c,l) for l in (1,2,3) for c in (CASES if l < 3 else scoring.GRID_TOL)
             for n in CONTROLS] + [(n,c,l) for c,l in (('contact',2),('contact',1),('hold20',2))
                                   for n in CONTROLS]
    def run_task(task):
        try:
            return run_case(out,*task,opts.check)
        except (ValueError,RuntimeError,ArithmeticError,OSError) as e:
            print('ERROR', *task, type(e).__name__, str(e)[-430:], flush=True)
            return dict(name=task[0], case=task[1], level=task[2], error=type(e).__name__)
    with ThreadPoolExecutor(opts.jobs) as pool:
        audit = list(pool.map(run_task,tasks))
    if any('error' in job for job in audit):
        if not opts.check:
            bench.write(out/'incomplete.json',audit)
        raise RuntimeError('Incomplete control run')
    results = summary(out)
    elapsed = round(monotonic()-start,3)
    if opts.check:
        if bench.read(out/'summary.json') != results:
            raise ValueError('Inconsistent summary')
        if [i['sha256'] for i in bench.read(out/'timing.json')['jobs']] != [i['sha256'] for i in audit]:
            raise ValueError('Changed job records')
    else:
        bench.write(out/'summary.json',results)
        timing = out/'timing.json'
        if not timing.exists() or any(i['source']!='saved' for i in audit):
            previous = bench.read(timing) if timing.exists() else {}
            original = {job['sha256']:job for job in previous.get('jobs',[])}
            history = previous.get('wall_segments_s',[previous['wall_s']] if previous else [])
            history.append(elapsed)
            jobs = [original.get(i['sha256'], i) if i['source']=='saved' else i for i in audit]
            bench.write(timing,dict(jobs=jobs, parallelism=opts.jobs,wall_s=round(sum(history),3),
                                    wall_segments_s=history))
    for row in results['rows']:
        print(row['name'],row['points'],row['status'],row['worst_mm'],row['review'])
    print('Total wall seconds',elapsed)


if __name__ == '__main__':
    main()
