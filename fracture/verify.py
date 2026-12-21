"""Verify the supplied summaries, event histories and connectivity on CPU only."""
import numpy as np

from bench import OFFICIAL
from .evidence import RESULT, load, review
from .series import cases


def audit():
    if not __debug__:raise RuntimeError('Run without -O')
    proof=load(RESULT/'validation.json')
    tests=proof['path_checks']
    assert len(tests)==9
    for q in tests:
        assert 0<=q['force_error']<.002
        if q['mode']=='compression':continue
        assert abs(q['measured_onset']-q['expected_onset'])<.001
        assert abs(q['measured_cut']-q['expected_cut'])<.001
    assert proof['rotation_135deg_max_face_force_N']<.1
    contact=proof['sliding']
    assert contact['force_imbalance']<1.e-6 and contact['moment_imbalance']<1.e-6
    assert contact['virtual_work_error']<.001 and contact['open_force_N']==0.
    assert {(q['name'],q['offset']) for q in proof['low']}=={(n,k) for n in OFFICIAL for k in (0,35)}
    for q in proof['low']:
        ref=load(RESULT.parents[1]/q['source'])['peak']
        assert ref['patch_mm'][2]==q['ccx_mm'] and q['max_ep']==0.
        assert abs(q['gpu_mm']/q['ccx_mm']-1-q['relative_displacement'])<1.e-9
        assert abs(q['fork_N']/ref['RF_N']['fork'][2]-1-q['relative_fork'])<1.e-9
        assert abs(q['relative_displacement'])<.02 and abs(q['relative_fork'])<.02
    notch=load(RESULT/'notch.json')
    for level,q in enumerate(notch,1):
        a=np.array(q['history'])
        assert q['grid']==level and 0<q['onset_ms']<q['first_loss_ms']<=q['split_by_ms']
        assert (np.diff(a[:,4])>=0).all() and q['peak_N']==a[:,2].max()
        assert a[-1,4]==q['lost']==12*level**2
        assert a[a[:,0]>q['split_by_ms']+.7,2].mean()==q['post_mean_N']==0.
    directory=RESULT/'cases'
    rows=[review(f) for f in sorted(directory.glob('*.json'))]
    assert rows==load(RESULT/'summary.json')
    keys={q['case'] for q in rows}
    assert {p.stem for p in directory.glob('*.csv')}==keys
    assert {key for key,cfg in cases(['main','coarse'],[0,35])}<=keys
    for branch in ('ring','extended','surface','surface/extended','smooth','smooth/extended','dense','dense/extended','hull','hull/extended'):
        root=RESULT/branch
        if not (root/'summary.json').is_file():continue
        records=[review(f) for f in sorted((root/'cases').glob('*.json'))]
        assert records==load(root/'summary.json')
        assert {r['case'] for r in records}=={f.stem for f in (root/'cases').glob('*.csv')}
        if branch in ('ring','surface','smooth','dense','hull') and (root/'proof.json').exists():
            proof2=load(root/'proof.json')
            if branch=='ring':
                from .ring import revision
                assert proof2['ring_revision']==revision()
                assert proof2['contact']['virtual_work_error']<.001
                assert proof2['contact']['force_imbalance']<1.e-6
                assert proof2['contact']['moment_imbalance']<1.e-6
                assert proof2['contact']['open_force_N']==0
            else:
                from . import surface,smooth,dense,hull
                variant={'surface':surface,'smooth':smooth,'dense':dense,'hull':hull}[branch]
                from .surface_test import check_record
                assert proof2['surface_revision']==variant.revision()
                if variant is hull:
                    from .hull_test import review as check_guard
                    check_guard(proof2['contact'])
                else:
                    expect=[2,3] if variant is dense else [1,2,3]
                    assert [q['grid'] for q in proof2['contact']]==expect
                    from .dense_test import review as check_dense
                    for item in proof2['contact']:
                        (check_dense if variant is dense else check_record)(item)
            assert {(r['name'],r['offset']) for r in proof2['low']}=={
                (name,side) for name in OFFICIAL for side in (0,35)}
            for case in proof2['low']:
                ref=load(RESULT.parents[1]/case['source'])['peak']
                assert case['ccx_mm']==ref['patch_mm'][2]
                assert abs(case['gpu_mm']/case['ccx_mm']-1-case['relative_displacement'])<1e-9
                assert abs(case['fork_N']/ref['RF_N']['fork'][2]-1-case['relative_fork'])<1e-9
                assert abs(2000+case['body_N']+case['fork_N']-case['balance_N'])<1e-6
                if branch in ('ring','hull'):
                    assert abs(case['relative_displacement'])<.02
                    assert abs(case['relative_fork'])<.02
                if branch=='hull':
                    ring=load(RESULT/'ring'/'proof.json')['low']
                    peer=next(q for q in ring if (q['name'],q['offset'])==(case['name'],case['offset']))
                    assert abs(case['gpu_mm']-peer['gpu_mm'])<1.e-6
                    assert abs(case['fork_N']-peer['fork_N'])<.05 and case['max_ep']==0.
        if branch in ('surface','smooth','dense','hull'):
            from .surface_screen import verify as verify_screen
            from . import surface,smooth,dense,hull
            verify_screen({'surface':surface,'smooth':smooth,'dense':dense,'hull':hull}[branch])
        if branch in ('surface/extended','smooth/extended','dense/extended','hull/extended'):
            from .terminal import verify as check_end
            check_end(root)
        if branch.endswith('extended'):
            primary=RESULT/'ring' if branch=='extended' else root.parent
            for r in records:
                name=r['case']+'.csv'
                a=np.loadtxt(primary/'cases'/name,delimiter=',',skiprows=1)
                b=np.loadtxt(root/'cases'/name,delimiter=',',skiprows=1)
                assert len(b)>=len(a)
                # Last bin can differ if its centre is at a stored cut-off.
                np.testing.assert_allclose(a[:-1,:3],b[:len(a)-1,:3],rtol=1e-6,atol=.01)
        print('Verified',branch,len(records),'cases')
    from .faces import check as check_faces
    for grid in (1,2,3):
        for design in OFFICIAL:check_faces(design,grid)
    from .comparison import table
    assert table()==(RESULT/'comparison.csv').read_text(encoding='utf8')
    from .transmission import verify as check_transmission
    check_transmission()
    from .forces import verify as check_forces
    check_forces()
    from .inclusion import verify as check_overlap
    check_overlap()
    if (RESULT/'dense'/'spacing.json').is_file():
        from .dense_spacing import verify as check_precise_spacing
        check_precise_spacing()
    if (RESULT/'hull'/'summary.json').exists():
        from .spacing import verify as check_clearances
        check_clearances()
        if (RESULT/'hull'/'extended'/'summary.json').exists():
            from .hull_clearance import verify as check_whole_pins
            check_whole_pins()
            if (RESULT/'hull'/'extended'/'pin-travel'/'history.json').is_file():
                from .gap_history import build as check_travel
                check_travel()
                if (RESULT/'hull'/'extended'/'comparison'/'inspect.html').is_file():
                    from .breakmap import verify as check_breakmap
                    check_breakmap()
    if (RESULT/'hull'/'checkpoints.json').exists():
        from .hull_replay import verify as check_guard_states
        check_guard_states()
    from . import columns
    if columns.ready() or columns.PAGE.exists():columns.verify()
    if (RESULT/'hull'/'lateral'/'paired.html').is_file():
        from .lateral import verify as check_lateral
        check_lateral()
    if (RESULT/'hull'/'inspect.html').is_file():
        from .inspect3d import verify as check_inspector
        check_inspector()
    if (RESULT/'ramp'/'masses.json').is_file():
        from .force_check import verify as check_force_device
        check_force_device()
    if (RESULT/'ramp'/'summary.json').is_file():
        from .force_levels import check as check_plateaus
        from .ramp_evidence import verify as check_applied
        check_plateaus()
        check_applied()
    if (RESULT/'ramp'/'rebound.html').is_file():
        from .rebound import build as check_matched
        check_matched()
    if (RESULT/'reach').is_dir():
        from .reach import build as check_reach
        check_reach()
    if (RESULT/'reach'/'pair.html').is_file():
        from .paired import verify as check_pairs
        check_pairs()
    if (RESULT/'reach'/'fine'/'summary.json').is_file():
        from .fine_reach import build as check_fine_overtravel
        check_fine_overtravel()
    if (RESULT/'reach'/'fourth'/'summary.json').is_file():
        from .fourth_reach import build as check_fourth_overtravel
        check_fourth_overtravel()
    if (RESULT/'reach'/'levels'/'summary.json').is_file():
        from .near import build as check_levels
        check_levels()
    if (RESULT/'reach'/'lower'/'summary.json').is_file():
        from .anchors import build as check_lower
        check_lower()
    if (RESULT/'supports'/'sides.csv').is_file():
        from .supports import verify as check_supports
        check_supports()
    if (RESULT/'reach'/'grids'/'bench.html').is_file():
        from .last_frames import verify as check_recent_frames
        check_recent_frames()
    if (RESULT/'reach'/'limits'/'chart.html').is_file():
        from .event_chart import build as check_event_chart
        check_event_chart()
    if (RESULT/'ramp'/'wide.json').is_file():
        from .wide_check import verify as check_wide_ring
        check_wide_ring()
    if (RESULT/'ramp'/'hold.html').is_file():
        from .plateau import verify as check_plateaus_view
        check_plateaus_view()
    if (RESULT/'ramp'/'motion').is_dir():
        from .ramp_motion import verify as check_ramp_motion
        check_ramp_motion()
    if (RESULT/'ramp'/'inspect.html').is_file():
        from .ramp_scope import verify as check_scope
        check_scope()
    from .report import verify as check_guide
    check_guide()
    if (RESULT/'film'/'timeline.csv').is_file():
        from .film import verify as check_film
        check_film()
    if (RESULT/'film'/'synchronized.csv').is_file():
        from .quad import verify as check_quad
        check_quad()
    if (RESULT/'film'/'prescribed.csv').is_file():
        from .force_film import verify as check_direct
        check_direct()
    if (RESULT/'film'/'transfer.csv').is_file():
        from .transfer import verify as check_gauges_film
        from .transfer_titles import verify as check_gauges_cues
        check_gauges_film()
        check_gauges_cues()
    if (RESULT/'film'/'pedal-study.html').is_file():
        from .watch import verify as check_monitor
        check_monitor()
    if (RESULT/'film'/'passage.csv').is_file():
        from .voyage.readings import verify as check_passage
        check_passage()
    if (RESULT/'film'/'passage.json').is_file():
        from .voyage.sequence import verify as check_sequence
        check_sequence()
    if (RESULT/'film'/'pedal-passage.html').is_file():
        from .voyage.player import verify as check_cutaways
        check_cutaways()
    if (RESULT/'film'/'study.csv').is_file():
        from .study import verify as check_study
        check_study()
    if (RESULT/'film'/'designs.json').is_file():
        from .catalogue import verify as check_catalogue
        check_catalogue()
    if (RESULT/'film'/'ligaments.json').is_file():
        from .ligaments import build as check_connections
        check_connections()
    if (RESULT/'film'/'same-force.json').is_file():
        from .force_plate import verify as check_plate
        check_plate()
    from .check_gauge import review as gauge_review
    gauge_review(RESULT/'gauges.json')
    for path in (RESULT/'gauges').glob('*.json'):gauge_review(path)
    from .perforated import verify as verify_coupon
    for path in (RESULT/'perforated').glob('*.json'):verify_coupon(path)
    if (RESULT/'perforated'/'section.html').is_file():
        from .ligament import verify as verify_section
        verify_section(checked=True)
    if (RESULT/'extended'/'clearance.json').is_file():
        from .clearance import verify as check_clearance
        check_clearance()
        if (RESULT/'extended'/'terminal.json').is_file():
            from .terminal import verify as check_final
            check_final()
        if (RESULT/'extended'/'interference.json').is_file():
            from .interference import verify as check_envelopes
            check_envelopes()
    from .payload import verify_replay
    verify_replay()
    print('Fracture evidence checked:',len(rows),'overload histories,',len(notch),'notch meshes,',
          len(proof['low']),'low-load comparisons.')


if __name__=='__main__':
    audit()
