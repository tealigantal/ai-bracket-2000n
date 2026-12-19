"""Offline sensitivity check of the 2-D deletion model. No score changes."""
import argparse
from collections import Counter
import os
from pathlib import Path


def summarize(history):
    frames = history['frames']
    last = frames[-1]
    if [f['load'] for f in frames] != list(range(0, last['load'] + 1, 250)):
        raise ValueError('missing or out-of-order load steps')
    if last['load'] < 5000 and last['status'] not in ('separated', 'indeterminate'):
        raise ValueError('unexpected early stop')
    # Never assume a frame that was not reached to be intact.
    at_2000 = next((f['status'] for f in frames if f['load'] == 2000), 'not_reached')
    return dict(status_2000_N=at_2000,
                first_damage_N=history['first_damage_N'],
                first_damage_regions=history['first_damage_regions'],
                last_load_N=last['load'], last_status=last['status'],
                removed_at_stop=len(last['removed']),
                separation_N=history['separation_N'], reason=history.get('reason'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('work/mesh-study.json'))
    args = parser.parse_args()
    # Configure before importing SciPy, including indirectly through contest.
    for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ[key] = '1'
    from contest import LABELS, dump, load, submission
    from design import MATS, mesh
    from fracture import simulate

    archive_fields = {2: 'fracture_medium', 3: 'fracture'}
    rows = []
    for key in LABELS:
        design, _ = submission(key, Path('entries'))
        archive = load(Path('results') / f'{key}.json')
        if design != archive['design']:
            raise ValueError(f'{key}: design differs from archive')
        E, nu, _, _, limit = MATS[design['material']]
        for r in (2, 3, 4, 5):
            m = mesh(design, r)
            for diagonal in ('ac', 'bd'):
                # Flip every local diagonal; hold all vertices and loads fixed.
                tri = (m.triangles() if diagonal == 'ac' else
                       [t for a, b, c, d in m.quads for t in ((a, b, d), (b, c, d))])
                history = simulate(m.xy, tri, m.fixed, m.weights, m.t, E, nu, limit)
                source = archive_fields.get(r) if diagonal == 'ac' else None
                if source and history != archive[source]:
                    raise ValueError(f'{key}: {source} history differs from archive')
                result = summarize(history)
                rows.append(dict(model=key, level=r, diagonal=diagonal, nodes=len(m.xy),
                                 triangles=len(tri), matched_archive=source, **result))
                print(key, r, diagonal, result['status_2000_N'],
                      result['first_damage_N'], result['last_status'], flush=True)

    report = dict(pedal_step_N=250, pedal_limit_N=5000,
                  diagonals={'ac': 'original', 'bd': 'flipped'},
                  archive_histories_matched=sum(bool(r['matched_archive']) for r in rows),
                  counts_2000_N=Counter(r['status_2000_N'] for r in rows),
                  counts_at_stop=Counter(r['last_status'] for r in rows),
                  rows=rows)
    dump(args.out, report)


if __name__ == '__main__':
    main()
