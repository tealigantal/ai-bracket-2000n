"""CPU regression checks for the isolated overload branch."""
import unittest

import numpy as np

from fracture.evidence import bins,rolling
from fracture.model import interfaces,metals,nodal_mass,parts,sliding_geometry
from fracture.series import Config, travel
from fracture.topology import geometry, paths, connected


class FractureTest(unittest.TestCase):
    def test_partial_matrix_never_drops_a_single_design(self):
        from fracture import near as n
        rows=n.groups([3,4],True)
        self.assertEqual(rows,[(3,14500),(3,14750),(4,14500)])
        self.assertEqual(n.groups([3,4]),rows+[(4,14750)])
        with self.assertRaises(AssertionError):n.groups([3],True)
        with self.assertRaises(AssertionError):n.report([3,4],[],True)

    def test_adjacent_level_preserves_inputs_and_finishes_reference(self):
        from fracture import anchor_driver as d
        d.check()
        full=d.original()
        self.assertEqual(len(full),4)
        self.assertTrue(all(r['accepted_until_ms']==137.25 for r in full))
        programs=d.base.drive.PROFILES.copy()
        for g in (3,4):
            p=d.LAWS[d.label(g)]
            self.assertEqual(p.target(77.25),14250)
            self.assertEqual(p.target(137.25),14250)
            self.assertEqual(p.target(77.0),14200)
            with self.assertRaisesRegex(RuntimeError,'early'):
                with d.registered(g) as key:
                    self.assertIs(d.base.drive.PROFILES[key],p)
                    with d.base.drive.registered(key,{}):raise RuntimeError('early')
            self.assertEqual(d.base.drive.PROFILES,programs)
            self.assertIs(d.base.rig.ForceDevice,d.base.WideDevice.__bases__[0])

    def test_adjacent_table_distinguishes_expiry_stop_and_tear(self):
        from fracture import anchors as a
        r=a.driver.original()[0]
        p=a.near.point(dict(case=r['case'],name=r['name'],events=r,eligible=True,
                            first_sustained=None),a.near.evidence.ROOT/'cases'/(r['case']+'.csv'))
        self.assertIn('60',a.entry(p))
        early=dict(p,observed_ms=17.1,stop='crossed_fork')
        self.assertIn('17.10',a.entry(early))
        self.assertNotIn('60',a.entry(early))
        self.assertIn('撕穿',a.entry(dict(early,tear_ms=4.1)))
        self.assertIn('分离',a.entry(dict(early,tear_ms=4.1,release_ms=9.4)))
        self.assertIn('整臂',a.entry(dict(early,tear_ms=4.1,release_ms=9.4,arm_break_ms=9.7)))
        self.assertIn('未判读',a.entry(dict(early,used=0)))

    def test_nine_ms_readout_uses_only_active_deepseek_batches(self):
        import csv
        from fracture import plateau as p
        rows=list(csv.DictReader(p.grid_matrix((9.,)).splitlines()))
        chosen=[x for x in rows if x['name']=='deepseek' and x['candidate_steps']=='64']
        self.assertEqual([x['grid'] for x in chosen],list('1234'))
        self.assertEqual([x['state_at_last'] for x in chosen],['damage','tear','damage','damage'])
        self.assertTrue(all(x['earlier_stop']=='0' and float(x['reaction_at_ms'])<=9<float(x['stop_ms'])
                            for x in chosen))
        for size in (1,2,4,8):
            v=[float(x[f'fork_{size}_batches_kN']) for x in chosen]
            self.assertLess(v[1],min(v[0],v[2],v[3]))
        ten=list(csv.DictReader(p.grid_matrix((10.,)).splitlines()))
        g4=next(x for x in ten if x['case']=='deepseek-hold15G4')
        self.assertEqual(g4['earlier_stop'],'1')
        self.assertEqual(g4['tear_by_time'],'unknown')
        self.assertLess(float(g4['reaction_at_ms']),float(g4['stop_ms']))

    def test_event_chart_keeps_two_release_samples_and_stop_separate(self):
        from fracture import event_chart as e
        import copy
        rows=e.load(e.ROOT/'summary.json')
        x=next(r for r in rows if r['case']=='doubao-beyondRise')
        current=e.station(x,0)
        self.assertLess(current['loss'],current['tear'])
        self.assertLess(current['tear'],current['release'])
        self.assertLess(current['release'],current['confirm'])
        self.assertLess(current['confirm'],current['end'])
        self.assertAlmostEqual(current['end'],(current['end_ms']-6)*.2)
        self.assertEqual(current['arm'],'')
        bad=copy.deepcopy(x)
        del bad['frames'][bad['frames'].index(bad['first_sustained'])+1:]
        with self.assertRaises(AssertionError):e.station(bad,0)
        withheld=e.station(dict(x,eligible=False),0)
        self.assertTrue(all(withheld[k]=='' for k in ('end','release','loss','arm','snapshots')))

    def test_event_chart_includes_complete_grids_and_intact_stops(self):
        from fracture import event_chart as e
        all_rows=e.assemble()
        for cap in e.CAPS:
            rows=[r for r in all_rows if r['cap_N']==cap]
            grids=sorted({r['grid'] for r in rows})
            self.assertIn(grids,([2],[2,3],[2,3,4]))
            for g in grids:
                self.assertEqual([r['name'] for r in rows if r['grid']==g],list(e.NAMES))
            self.assertTrue(all(r['unit']==('ms' if cap else 'kN') for r in rows))
        old=next(r for r in all_rows if r['case']=='deepseek-hold14500N')
        self.assertEqual((old['loss'],old['tear'],old['release'],old['end']),('','','',60.))
        self.assertEqual(old['snapshots'],0)

    def test_level_programs_share_history_and_restore_after_failure(self):
        from fracture import near_driver as n
        n.check()
        self.assertEqual(set(n.LAWS),{'level14500G3','level14750G3','level14500G4','level14750G4'})
        before=n.drive.PROFILES.copy()
        for g in n.GRIDS:
            n.prerequisites(g)
            with self.assertRaisesRegex(RuntimeError,'intentional'):
                with n.registered(g):
                    self.assertEqual(n.rig.ForceDevice is n.WideDevice,g==4)
                    for force in n.CAPS:
                        law=n.LAWS[n.label(g,force)]
                        self.assertEqual(law.end(),force/200+66)
                        self.assertAlmostEqual(law.target(law.end()-60.25),force-50)
                        self.assertAlmostEqual(law.target(law.end()-59.75),force)
                    with n.drive.registered(n.label(g,14500),{}):
                        raise RuntimeError('intentional')
            self.assertEqual(before,n.drive.PROFILES)
            self.assertEqual(n.rig.PROFILES,n.drive.BASE)
            self.assertEqual(n.rig.LIMIT,160)
            self.assertIs(n.rig.ForceDevice,n.WideDevice.__bases__[0])
        for pair in [(1,14500),(3,15000),(4,14000)]:
            with self.assertRaises(ValueError):n.label(*pair)

    def test_level_alignment_checks_batches_events_and_snapshots(self):
        from dataclasses import replace
        from fracture import near as q, fine_driver
        path=q.reach.ROOT/'fine'/'cases'/'deepseek-waitG3.json'
        d=q.load(path)
        rows=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1)
        u=q.reach.coordinates(d)
        p=replace(fine_driver.LAWS['waitG3'],reference='fine')
        checked=q.alignment(d,rows,p,u)
        self.assertGreater(checked['identical_snapshots'],0)
        self.assertEqual(checked['columns'],24)
        self.assertEqual(checked['plateau_ms'],81.)
        j=checked['batches']
        self.assertLessEqual(rows[j-1,25],81.)
        self.assertGreater(rows[j,25],81.)
        bad=rows.copy()
        bad[j,1]+=1.
        self.assertEqual(q.alignment(d,bad,p,u),checked)
        bad[j-1,1]+=1.
        with self.assertRaises(AssertionError):q.alignment(d,bad,p,u)
        with self.assertRaises(AssertionError):q.alignment(d,rows[:j-1],p,u)
        with self.assertRaises(AssertionError):q.alignment(dict(d,changes=[[1,0,0]]+d['changes']),rows,p,u)
        moved=u.copy()
        moved[:,:,0]+=1
        with self.assertRaises(AssertionError):q.alignment(d,rows,p,moved)

    def test_level_readings_do_not_extrapolate_or_backdate_separation(self):
        from fracture import near as q
        base=q.load(q.reach.ROOT/'summary.json')
        for cap in (14500,14750):
            sample=q.existing(cap,2,'doubao',base)
            path=q.reach.ROOT/'cases'/(sample['case']+'.csv')
            v=q.point(sample,path)
            self.assertTrue(v['release_ms']>v['tear_ms']>v['first_loss_ms']>0)
            if cap==14500:
                self.assertTrue(v['tear_ms']<v['batch_ms']<=16<v['release_ms'])
                self.assertEqual((v['torn_at_clock'],v['certified_at_clock']),(1,0))
                self.assertAlmostEqual(v['fork_4_N'],7461.0664,places=3)
            else:
                self.assertLess(v['observed_ms'],16)
                self.assertEqual(v['fork_4_N'],'')
            censored=q.point(dict(sample,eligible=False),path)
            self.assertEqual(censored['used'],0)
            self.assertTrue(all(censored[k]=='' for k in ('tear_ms','fork_1_N','release_ms','arm_break_ms')))
        raw,doc=q.report([],[])
        self.assertEqual(len(raw.splitlines()),13)
        self.assertIn('../../ramp/cases/deepseek-hold14500N.csv',doc)
        self.assertIn('../../reach/cases/doubao-beyond14500.csv',doc)

    def test_comparison_surface_preserves_fourth_mesh_owner_ids(self):
        from fracture.payload import skin
        m,p,_=geometry('deepseek',4)
        ids,faces=skin(m,p,set(),wide=True)
        self.assertEqual(faces.dtype,np.dtype('<i4'))
        self.assertEqual(int(faces[:,4].max()),len(p)-1)
        self.assertGreater(int(faces[:,4].max()),32767)
        self.assertTrue((faces[:,:4]>=0).all() and (faces[:,:4]<len(ids)).all())
        self.assertTrue((faces[:,5]>=-3).all())

    def test_last_frames_wait_until_evidence_and_exclude_limit_batch(self):
        import copy
        from fracture import last_frames as f
        rows=f.load(f.reach.ROOT/'summary.json')
        row=next(r for r in rows if r['case']=='doubao-beyondRise')
        d=f.valid_source(row,f.reach.ROOT)
        m,p,_=geometry(row['name'],2)
        frames,_,u=f.clock_samples(row,d,m,p)
        self.assertEqual(len(u),len(row['frames']))
        self.assertEqual(frames[-1]['step'],row['events']['last_complete']['step'])
        self.assertLess(frames[-1]['step'],d['first_300_step'])
        first=next(x for x in frames if x['plane'])
        self.assertEqual(first['clock'],f.clock_tick(row['first_sustained']['time_ms']))
        self.assertFalse(any(x['plane'] for x in frames if x['step']<first['step']))
        self.assertIsNone(f.valid_source(dict(row,eligible=False),f.reach.ROOT))
        fake=copy.deepcopy(row)
        fake['frames'][-1]['step']=d['first_300_step']
        with self.assertRaises(AssertionError):f.clock_samples(fake,d,m,p)

    def test_both_support_criteria_ignore_an_intact_but_detached_root(self):
        from fracture.supports import features,inspect,check_side
        for g in (1,2,3,4):
            name='deepseek'
            m,p,_=geometry(name,g)
            left=features(name,g,'left')
            right=features(name,g,'right')
            rows=np.unique(m.centres[left[0],0])
            cuts=(p==2)&np.isclose(m.centres[:,0],rows[1])
            self.assertEqual(inspect(left,np.zeros(len(p),bool))['connected_root_mm2'],272.)
            self.assertEqual(inspect(right,cuts)['connected_root_mm2'],272.)
            split=check_side(name,g,'left',cuts.astype(int)*12,12)
            self.assertEqual(split['live_root_mm2'],272.)
            self.assertEqual(split['connected_root_mm2'],0.)
            self.assertEqual(split['first_vertex_break_step'],12)
            self.assertEqual(split['first_face_break_step'],12)
            self.assertEqual(check_side(name,g,'left',cuts.astype(int)*12,11)['face'],1)

    def test_corner_contact_is_not_a_full_face_across_a_lug(self):
        from fracture.supports import features,inspect
        m,p,_=geometry('deepseek',3)
        left=features('deepseek',3,'left')
        x=m.centres[:,0]
        rows=np.unique(x[left[0]])
        deleted=(p==2)&np.isin(x,rows[1:3])
        a=np.flatnonzero(deleted&(x==rows[1]))[0]
        b=next(j for j in np.flatnonzero(deleted&(x==rows[2]))
               if len(set(m.cells[a])&set(m.cells[j]))==1)
        deleted[[a,b]]=False
        proof=inspect(left,deleted)
        self.assertEqual((proof['vertex'],proof['face']),(1,0))
        self.assertEqual(proof['connected_root_mm2'],0.)

    def test_force_comparison_never_guesses_at_missing_separation(self):
        from fracture import fourth_reach as q
        from fracture.evidence import load
        rows=load(q.reach.ROOT/'summary.json')
        d=[r for r in rows if r['case']=='deepseek-beyondRise'][0]
        m=q.reading(d)
        self.assertEqual(m['assessment'],'used')
        self.assertEqual(m['release_N'],d['first_sustained']['force_N'])
        self.assertGreater(m['release_N'],m['side_N'])
        self.assertEqual(m['pin_cells_deleted_at_release'],0)
        self.assertEqual(m['split'],'no')
        earlier=dict(d,eligible=False,mode='earlier_stop',first_sustained=None,frames=[])
        for status,mode in [('earlier_stop','earlier_stop'),('withheld','extended')]:
            value=q.reading(dict(earlier,mode=mode))
            self.assertEqual(value['assessment'],status)
            self.assertEqual(value['split'],'unknown')
            for field in ['side_N','release_N','last_valid_N','speed_before_side_m_s','first_N']:
                self.assertEqual(value[field],'')
        with self.assertRaises(AssertionError):q.reading(dict(d,frames=[d['first_sustained']]))

    def test_fourth_extension_honours_each_short_stop(self):
        from fracture import fourth_driver as fd
        from fracture import force_ramp as rig
        from fracture import reach_driver
        base,device,limit=reach_driver.PROFILES.copy(),rig.ForceDevice,rig.LIMIT
        fd.check()
        for key,ref in fd.REF.items():
            name='deepseek'
            q=dict(profile=ref,name=name,inputs=rig.signature(fd.fourth.NEW[ref],name),
                   status='stroke',first_160_step=9,guard={'statistics':{'failure_mask':0}})
            self.assertTrue(fd.eligible(q,name,key))
            for reason in ('crossed_fork','patch_lost','time','face_turned','numerical_limit','contact_search'):
                self.assertFalse(fd.eligible(dict(q,status=reason),name,key))
            with self.assertRaises(AssertionError):fd.eligible(dict(q,inputs='wrong'),name,key)
            with self.assertRaises(AssertionError):fd.eligible(dict(q,first_160_step=-1),name,key)
        with self.assertRaises(RuntimeError):
            with fd.registered():
                with reach_driver.registered('waitG4',{}):
                    self.assertEqual(rig.LIMIT,300)
                    self.assertIs(rig.ForceDevice,fd.WideDevice)
                    raise RuntimeError('check cleanup on exception')
        self.assertEqual(reach_driver.PROFILES,base)
        self.assertIs(rig.ForceDevice,device)
        self.assertEqual(rig.LIMIT,limit)

    def test_displacement_view_uses_earlier_bins_and_real_failure_ticks(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from fracture.breakmap import trace,LOW,HIGH,WINDOW
        from fracture.gap_history import group
        cfg=group()['deepseek-centre-fine']
        # Past the ramp, h = 2 * (t - 6). At index 2300 the display
        # must include the 229.96 mm loss but not the 230.02 mm one.
        dt=.01
        doc={'dt_ms':dt,'deleted':[[1,12099],[2,12102],[3,6000]]}
        rows=np.zeros((HIGH,5))
        rows[:,0]=np.arange(1,HIGH+1)/10
        rows[:,1]=rows[:,0]
        rows[2290:2300,2]=500
        rows[2290:2300,4]=-700
        rows[2300,2]=12000
        rows[2289,4]=-6000
        cols='head_end_mm,shoe_mean_mm,foot_mean_N,body_mean_N,fork_mean_N'
        with TemporaryDirectory() as folder:
            data=Path(folder)/'trial.csv'
            np.savetxt(data,rows,delimiter=',',header=cols,comments='')
            when,first,v=trace(doc,data,np.array([0,5,3]),cfg)
        self.assertEqual(WINDOW,10)
        self.assertEqual(len(v),HIGH-LOW+1)
        self.assertEqual(list(when[:2]),[2300,2301])
        self.assertEqual(first[0],229.96)
        self.assertEqual(first[5],230.02)
        self.assertEqual(v[2300-LOW],[230.,229.55,500.,700.,1,0,0,1,0,0])
        self.assertEqual(v[2301-LOW][-1],1)
        self.assertEqual(v[0][7],1)

    def test_snapshot_residuals_round_in_both_directions(self):
        from fracture.dense_spacing import residual,FINE,ROUNDING
        from fracture.spacing import separation
        from fracture.hull_test import BOX
        raw=np.array([.00499,-.00499,1.00715,-.00002,.09501,-101.62345],dtype='f4')
        coarse=np.rint(raw.astype(float)*100).astype(np.int64)
        extra=residual(raw,coarse)
        self.assertEqual(extra.dtype,np.dtype('i1'))
        self.assertEqual(list(extra[:2]),[50,-50])
        np.testing.assert_allclose(FINE*(coarse*100+extra),raw,atol=.0000501,rtol=0.)
        with self.assertRaises(AssertionError):residual(raw,coarse+1)
        a=BOX[None]
        self.assertEqual(separation(a,a+[1.001,0,0]),0)
        self.assertTrue(.00080<separation(a,a+[1.001,0,0],ROUNDING)<=.00082)
        self.assertEqual(separation(a,a+[1.0001,0,0],ROUNDING),0)
        with self.assertRaises(AssertionError):separation(a,a,0)

    def test_pin_certificate_requires_an_unbroken_terminal_run(self):
        from fracture.gap_history import final_run
        proof={'lower_mm':.1}
        for items in ([],[None],[proof],[proof,None],[proof,proof,None,proof]):
            self.assertIsNone(final_run(items))
        self.assertEqual(final_run([proof,proof]),0)
        self.assertEqual(final_run([proof,None,proof,proof,proof]),2)

    def test_pin_plane_is_conservative_about_rounding_and_all_material(self):
        from fracture.clearance import plane
        left=np.array([[0.,0.],[1.,0.],[1.,1.],[0.,1.]])
        self.assertIsNone(plane(left,left+[1.012,0.]))
        right=left+[1.1,0.]
        cert=plane(left,right)
        self.assertGreater(cert['lower_mm'],0)
        self.assertLess(cert['lower_mm'],.1)
        self.assertIsNone(plane(np.vstack([left,[1.2,.5]]),right))

    def test_gallery_frame_order_exposes_repeats_and_swaps(self):
        from fracture.voyage.sequence import blocks,search,clock,audit
        from contextlib import redirect_stdout
        from io import StringIO
        # Presentation order can differ from H.264 storage order.
        info={'streams':[{'time_base':'1/12288'}],
              'packets':[dict(pts=i*512,duration=512) for i in (0,2,1)]}
        clock(info,3)
        info['packets'][1]['pts']=512
        with self.assertRaises(ValueError):clock(info,3)
        imgs=np.stack([np.full((108,480),c,dtype=np.uint8) for c in (12,40,100)])
        b=blocks(imgs)
        self.assertEqual(b.shape,(3,1440))
        clean=list(search(b,blocks(imgs+1)))
        self.assertEqual([r[0] for r in clean],[0,1,2])
        self.assertEqual([r[2] for r in clean],[1.]*3)
        marks=lambda a:[(1.,.5 if j else None,*r) for j,r in enumerate(a)]
        with redirect_stdout(StringIO()):audit(marks(clean),'nominal',3)
        for order in ([0,0,2],[1,0,2],[0,2,1]):
            with self.assertRaises(ValueError):audit(marks(search(b,b[order])),'wrong',3)
        for event in ((-.1,.5,*clean[1]),(1.,0.,*clean[1]),(1.,.5,1,0,2.,2.)):
            edited=marks(clean)
            edited[1]=event
            with self.assertRaises(ValueError):audit(edited,'ambiguous',3)

    def test_fine_extension_isolated_from_reference(self):
        from fracture import fine_driver as driver
        from fracture.reach import PROFILES
        from fracture.force_ramp import LIMIT
        from unittest.mock import patch
        import tempfile
        from pathlib import Path
        before=PROFILES.copy()
        driver.check()
        with self.assertRaises(LookupError):
            with driver.registered():
                self.assertEqual(set(PROFILES)-set(before),{'throughG3','waitG3'})
                self.assertTrue(all(PROFILES[k].travel_mm==300 for k in driver.LAWS))
                raise LookupError('exercise cleanup')
        self.assertEqual(before,PROFILES)
        self.assertEqual(LIMIT,160.)
        with tempfile.TemporaryDirectory() as td,patch.object(driver,'LOCKS',Path(td)):
            a=driver.jobs(False)
            try:
                first=next(a)
                rest=list(driver.jobs(True))
                self.assertNotIn(first,rest)
                self.assertEqual(len(rest),7)
            finally:a.close()
            self.assertEqual([first,*rest[::-1]],list(driver.jobs(False)))

    def test_fine_extension_allows_new_events_after_160(self):
        from fracture.fine_reach import compare_event
        old={'time_ms':87.0,'force_N':15000.}
        new={'time_ms':92.1,'force_N':15000.}
        self.assertTrue(compare_event(None,new,91.))
        self.assertFalse(compare_event(old,old,91.))
        self.assertFalse(compare_event(None,None,91.))
        with self.assertRaises(ValueError):compare_event(old,None,91.)
        with self.assertRaises(ValueError):compare_event(None,old,91.)
        with self.assertRaises(ValueError):compare_event(old,new,91.)

    def test_post_15_comparison_needs_identical_early_histories(self):
        from fracture.paired import compare
        first=np.zeros((4,26))
        first[:,25]=[.2,80.5,81.,81.2]
        first[:,19]=[.2,14900.,15000.,15040.]
        other=first.copy()
        other[1,22]=-.0007
        other[-1,19]=15000.
        info=compare(first,other)
        self.assertEqual((info['same_batches'],info['columns'],info['to_ms']),(3,24,81.))
        self.assertEqual(info['max_fork_diff_N'],.0007)
        for j in [0,1,7,19,20,23,24,25]:
            changed=other.copy()
            changed[2,j]+=.000001
            with self.assertRaises(AssertionError):compare(first,changed)
        with self.assertRaises(AssertionError):compare(first,first)

    def test_gallery_stops_before_traversal(self):
        from fracture.voyage.flight import COUNT,FPS,RAIL,C,drive,pose
        from fracture.voyage.gallery import PITCH,TRANSFORM
        from fracture.voyage.notes import bay
        xyz=np.asarray(RAIL)
        np.testing.assert_allclose(C(xyz[:,0]),xyz[:,1:],rtol=0,atol=2.e-10)
        np.testing.assert_allclose(TRANSFORM.T@TRANSFORM,np.eye(3))
        self.assertAlmostEqual(float(np.linalg.det(TRANSFORM)),1.)
        t=np.arange(COUNT+1)/FPS
        pos=C(t)
        for j in range(4):
            y=pos[:,1]-j*PITCH
            crossings=np.where((y[:-1]<0)&(y[1:]>=0)&(t[:-1]>110))[0]
            self.assertEqual(len(crossings),1)
            sec=t[crossings[0]]
            self.assertEqual(bay(sec),j)
            self.assertEqual(drive(sec),300.)
            cam,_=pose(sec)
            np.testing.assert_allclose(cam[0],pos[crossings[0],:3])

    def test_gallery_distance_includes_swept_faces(self):
        from fracture.voyage.optical_clearance import boxes
        base=np.array([[-1.,-1,0],[1.,-1,0],[1.,1,0],[-1.,1,0]])
        face=np.arange(4).reshape(1,4)
        eye=np.array([0.,0.,2.5])
        self.assertAlmostEqual(boxes(base,base,face,eye,eye),2.5)
        # The camera sits above one endpoint and below the other.
        self.assertLessEqual(boxes(base,base+[0,0,4],face,eye,eye),0.)
        self.assertLessEqual(boxes(base,base,face,-eye,eye),0.)

    def test_gallery_captions_follow_the_new_clock(self):
        from fracture.voyage.notes import check_cues,subtitle,CUES
        from fracture.voyage.readings import read
        rows=read()
        check_cues(rows)
        self.assertEqual(subtitle().count('-->'),len(CUES))
        rows[1873]['deepseek_state']='loading'
        with self.assertRaises(AssertionError):check_cues(rows)

    def test_mirrored_force_inversion_and_spring(self):
        from fracture.rebound import LAW,pair,csv_text
        self.assertEqual(pair(0),(0.,212.))
        self.assertEqual(pair(2000),(16.,196.))
        self.assertEqual(pair(14000),(76.,136.))
        with self.assertRaises(ValueError):pair(-1)
        with self.assertRaises(ValueError):pair(14001)
        last=-1
        for f in [0.,.1,50,500,1199.99,1200.,1400,2000,13999.9,14000.]:
            a,b=pair(f)
            self.assertGreater(a,last)
            self.assertAlmostEqual(a+b,212.)
            np.testing.assert_allclose(LAW.target([a,b]),[f,f],atol=1.e-7)
            last=a
        t=np.arange(0,332.125,.125)
        ctrl=dict(name='spring',t=t,z=LAW.target(t)/1000,
                  zero=0.,tail=0.,span=0.,file='spring')
        for line in csv_text(dict(series=[ctrl])).splitlines()[1:]:
            x=line.split(',')
            self.assertAlmostEqual(float(x[4]),float(x[5]),places=6)
            self.assertEqual(float(x[6]),0.)

    def test_forty_point_contact_includes_final_eight_nodes(self):
        from fracture import fourth
        from fracture.wide_check import fixture,analytical,check
        from fracture.wide_ring import digest,WideDevice
        original=fourth.rig.ForceDevice
        with fourth.registered():
            self.assertIs(fourth.rig.ForceDevice,WideDevice)
            self.assertEqual(fourth.NEW['g4'].ring_sha256,digest())
        self.assertIs(fourth.rig.ForceDevice,original)
        x,u,_,_,_=fixture(40)
        frames=analytical(40,x,u)
        np.testing.assert_allclose(frames[:,:3],u[-3:],rtol=0,atol=2.e-7)
        np.testing.assert_allclose(np.linalg.norm(frames[:,9:12],axis=1),1.,atol=1.e-12)
        self.assertGreater(abs(u[160:192].mean(axis=0)-frames[1,:3]).max(),.1)
        u[199,1]+=.125
        moved=analytical(40,x,u)
        self.assertAlmostEqual(moved[1,1]-frames[1,1],.125/40.,places=7)
        np.testing.assert_array_equal(moved[[0,2]],frames[[0,2]])
        with self.assertRaises(AssertionError):check([])

    def test_fourth_grid_keeps_g2_schedule_and_patch(self):
        from fracture import fourth
        from fracture.columns import projection
        fourth.check()
        with fourth.registered():
            self.assertEqual(fourth.rig.PROFILES['g4'].grid,4)
            self.assertEqual(fourth.rig.PROFILES['hold15G4'].end(),141)
        self.assertEqual(fourth.rig.PROFILES,fourth.BASE)
        for n in fourth.rig.OFFICIAL:
            mesh=projection(n,4)
            self.assertEqual(mesh['total'],47280)
            self.assertEqual({len(q[2]) for q in mesh['columns']},{8,32})

    def test_fourth_workers_do_not_repeat_an_active_station(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from fracture import fourth as g
        recorded=[]
        def run(labels,names,duty):
            self.assertEqual((len(labels),len(names),duty),(1,1,.4))
            profile,name=labels[0],names[0]
            recorded.append((profile,name))
            (g.rig.WORK/(name+'-'+profile+'.npz')).touch()
        with TemporaryDirectory() as d,patch.object(g.rig,'WORK',Path(d)),patch.object(g.rig,'run',run):
            order=list(g.rig.OFFICIAL)[::-1]
            locks=Path(d)/'g4-locks'
            with g.claim(locks,order[1]) as first:
                self.assertTrue(first)
                g.shared_run(['g4','hold15G4'],.4,reverse=True)
                self.assertEqual(recorded,[(label,k) for label in ['g4','hold15G4'] for k in order if k!=order[1]])
            with g.claim(locks,order[1]) as free:
                self.assertTrue(free)
            self.assertEqual(g.rig.PROFILES,g.BASE)
            with self.assertRaises(AssertionError):g.shared_run(['hold15G4'],.4)
            with self.assertRaises(ValueError):g.shared_run(['g4','g4'],.4)

    def test_hold_mesh_windows_reuse_baseline_and_withhold_interruptions(self):
        from fracture import plateau as p
        import csv
        cases=list(csv.DictReader(p.grid_matrix().splitlines()))
        baseline={(r['case'],r['window_ms']):r for r in csv.DictReader(p.MATRIX.read_text().splitlines())
                  if r['cap_N']=='15000'}
        self.assertEqual(len(cases)%(len(p.NAMES)*len(p.WINDOWS)),0)
        found=set()
        for r in cases:
            if r['grid']=='2':
                key=(r['case'],r['window_ms'])
                found.add(key)
                self.assertEqual(baseline[key],{k:r[k] for k in baseline[key]})
            if r['withheld']=='1':
                self.assertTrue(all(not r[k] for k in r if k.startswith('fork_') or k in
                                    ('at_2000_mm','shoe_mm','elapsed_ms','state_at_last')))
                self.assertEqual(r['tear_by_time'],'unknown')
            else:
                self.assertAlmostEqual(float(r['fork_kN']),float(r['fork_4_batches_kN']),places=6)
                self.assertLessEqual(float(r['reaction_at_ms']),float(r['elapsed_ms']))
        self.assertEqual(found,set(baseline))

    def test_columns_suppress_censored_events(self):
        from fracture import columns as c
        root=c.RESULT/'ramp'
        rows=[r for r in c.load(root/'summary.json') if r['profile']=='coarse']
        self.assertEqual(len(rows),4)
        for r in rows:
            data=c.record('rise',r['name'],1,'coarse',r,root)
            self.assertEqual(data['stopped'],r['numerically_censored'])
            if data['stopped']:
                self.assertFalse(data['events'])
                self.assertTrue(all(data[k] is None for k in ('first','cut','span','pin')))

    def test_face_and_travel_same_batch_use_previous_state(self):
        from fracture.force_ramp import Program
        from fracture.ramp_evidence import accepted_end
        rows=np.array([[64],[128],[192]],float)
        d=dict(status='stroke',first_160_step=173,dt_ms=.01)
        self.assertEqual(accepted_end(rows,d,Program()),(1.73,174))
        for mode in ('face_turned','patch_lost','crossed_fork'):
            for hit in (173,-1):
                d.update(status=mode,first_160_step=hit)
                self.assertEqual(accepted_end(rows,d,Program()),(1.28,128))

    def test_reach_publishes_complete_design_sets(self):
        from fracture.reach import active,SOURCE,ROOT
        from fracture.evidence import load
        self.assertEqual(active('beyondRise'),['beyondRise'])
        self.assertEqual(active('beyond14500'),list(SOURCE))
        self.assertEqual(active(None),list(SOURCE))
        with self.assertRaises(ValueError):active('unknown')
        if (ROOT/'summary.json').is_file():
            rows=load(ROOT/'summary.json')
            for key in active(rows[-1]['law']):
                selected=[r for r in rows if r['law']==key]
                self.assertEqual(len(selected),4)
                self.assertEqual({v['name'] for v in selected},{'doubao','qwen','deepseek','kimi'})
                for trial in selected:
                    first=trial['first_sustained']
                    if not first:continue
                    self.assertTrue(trial['eligible'])
                    frames=trial['frames']
                    i=frames.index(first)
                    self.assertGreaterEqual(len(frames)-i,2)
                    self.assertTrue(all(frame['plane']['lower_mm']>0 for frame in frames[i:]))
                    self.assertTrue(i==0 or frames[i-1]['plane'] is None)

    def test_reach_stops_and_registration(self):
        from fracture import reach_driver as a
        from fracture.ramp_evidence import limit_field
        self.assertEqual(limit_field(a.BASE['rise']),'first_160_step')
        for key,p in a.PROFILES.items():
            a.same_input('deepseek',p)
            self.assertEqual(limit_field(p),'first_300_step')
            with self.assertRaisesRegex(ValueError,'exercise'):
                with a.registered(key,{}):
                    self.assertEqual(a.rig.LIMIT,300)
                    self.assertTrue(issubclass(a.rig.Press,a.Press))
                    self.assertEqual(a.rig.PROFILES[key],p)
                    raise ValueError('exercise')
            self.assertIs(a.rig.Press,a.Press)
            self.assertEqual(a.rig.LIMIT,160.)
            self.assertEqual(a.rig.PROFILES,a.BASE)
        frames={4:np.ones((6,3)),8:np.zeros((6,3))}
        data=dict(steps=[1,4],u=np.ones((2,6,3)))
        merged=a.merge(data,frames)
        np.testing.assert_array_equal(merged['steps'],[1,4,8])
        with self.assertRaises(AssertionError):a.merge(merged,{4:-frames[4]})

    def test_reach_requires_every_live_node_and_later_confirmation(self):
        from fracture.reach import certificate,sustained
        block=np.array([[x,y,z] for x in (0.,1.) for y in (0.,1.) for z in (0.,1.)])
        parts=np.array([0,1,5,4])
        cells=np.arange(32).reshape(4,8)
        live=np.ones(4,bool)
        xyz=np.vstack([block,block-2,block+[2.,0.,0.],block])
        sep=certificate(xyz,cells,parts,live)
        self.assertTrue(.97<sep['lower_mm']<1.)
        xyz[8:16]=xyz[16:24]
        self.assertIsNone(certificate(xyz,cells,parts,live))
        live[1]=False
        self.assertEqual(sep,certificate(xyz,cells,parts,live))
        xyz[16:24]=block+[1.01,0.,0.]
        self.assertIsNone(certificate(xyz,cells,parts,live))
        frames=[dict(step=k,plane=sep if k!=2 else None) for k in range(5)]
        for n in (0,1,3,4):self.assertIsNone(sustained(frames[:n]))
        self.assertEqual(sustained(frames[:2]),frames[0])
        self.assertEqual(sustained(frames),frames[3])

    def test_reach_prefix_checks_both_history_and_geometry(self):
        from fracture.reach import common,coordinates,PROFILES,evidence
        file=evidence.FOLDER/'doubao-rise.json'
        d=evidence.load(file)
        rows=np.loadtxt(file.with_suffix('.csv'),delimiter=',',skiprows=1)
        u=coordinates(d)
        law=PROFILES['beyondRise']
        rows[-1,22]+=.25
        report=common(d,rows,law,u)
        self.assertEqual(report['max_fork_difference_N'],.25)
        self.assertTrue(report['matched_to_last_batch'])
        rows[-1,20]+=.01
        with self.assertRaises(AssertionError):common(d,rows,law,u)
        rows=np.loadtxt(file.with_suffix('.csv'),delimiter=',',skiprows=1)
        u[-1,0,0]+=1
        with self.assertRaises(AssertionError):common(d,rows,law,u)

    def test_refresh_only_changes_contact_candidate_cadence(self):
        from fracture import contact_refresh as c
        c.check()
        for n in (0,-8,7,65,2.5):
            with self.assertRaises(ValueError):c.Refresh(list().append,n)
        flags=[]
        capture=c.Refresh(flags.append,16)
        with self.assertRaises(AssertionError):capture(False)
        for i in range(64):capture(i==0)
        self.assertEqual(sum(flags),4)
        with self.assertRaises(AssertionError):capture(False)
        original=c.rig.ForceDevice
        with self.assertRaisesRegex(RuntimeError,'test exit'):
            with c.registered():
                self.assertIs(c.rig.ForceDevice,c.RefinedDevice)
                self.assertEqual(c.rig.PROFILES,{**c.BASE,**c.SPECIAL})
                raise RuntimeError('test exit')
        self.assertIs(original,c.rig.ForceDevice)
        self.assertEqual(c.rig.PROFILES,c.BASE)

    def test_early_stop_does_not_create_a_pass_at_sixty_ms(self):
        from fracture.plateau import slot
        row=dict(samples=[(0.,70.),(10.,160.)],fork=[[-.1,58.],[4.,52.],[9.,7.]],
                 cut=False,stop=10.,damage=-.3,loss=5.,tear=None,split=None)
        self.assertEqual(slot(row,5.)['tear_by_time'],'no')
        self.assertEqual(slot(row,60.)['tear_by_time'],'unknown')
        self.assertEqual(slot(row,60.)['split_by_time'],'unknown')
        row['tear']=5.6
        self.assertEqual(slot(row,5.6)['tear_by_time'],'yes')
        self.assertEqual(slot(row,5.6)['fork_kN'],52.)
        self.assertEqual(slot(row,60.)['tear_by_time'],'yes')
        self.assertEqual(slot(row,60.)['reaction_at_ms'],9.)
        self.assertEqual(slot(row,60.)['earlier_stop'],1)
        self.assertEqual(slot(dict(row,cut=True),5.)['tear_by_time'],'unknown')

    def test_projection_keeps_distinct_tapers_and_depth_ids(self):
        from fracture.columns import projection
        for grade in (1,2,3):
            base=projection('deepseek',grade)
            other=projection('qwen',grade)
            self.assertNotEqual(base['columns'],other['columns'])
            ids=set()
            pin=0
            for part,polygon,layers in base['columns']:
                self.assertEqual(len(polygon),4)
                self.assertEqual(len(layers),grade*(2 if part==0 else 8))
                self.assertAlmostEqual(sum(b-a for _,a,b in layers),12 if part==0 else 30)
                for idx,_,_ in layers:
                    self.assertNotIn(idx,ids)
                    ids.add(idx)
                if part==5:pin+=len(layers)
            _,parts,_=geometry('deepseek',grade)
            self.assertEqual(pin,np.count_nonzero(parts==5))

    def test_reaction_display_never_looks_ahead(self):
        from fracture.study import row_at
        q=dict(damage=-1.,loss=.2,tear=.35,split=None,stop=.5,
               fork=[[-.15,57],[.1,58],[.3,36],[.48,7]],
               samples=[(0.,30.),(.5,130.)])
        for at,x,k,state,stop in [(0.,30.,57,'damage',0),(.2,70.,58,'loss',0),
                                  (.349,99.8,36,'loss',0),(.35,100.,36,'tear',0),
                                  (.8,130.,7,'tear',1)]:
            v=row_at(q,at)
            self.assertEqual((v['mm'],v['kN'],v['state'],v['finished']),(x,k,state,stop))
            self.assertLessEqual(v['sample'],min(at,q['stop']))

    def test_two_gauges_show_reversal_without_clamping(self):
        from fracture.transfer_path import angle,stroke
        from fracture.transfer_titles import value
        self.assertLess(angle(-1.),angle(0.))
        self.assertAlmostEqual(np.degrees(angle(70000)-angle(-10000)),270.)
        for x in (-10001.,70001.):
            with self.assertRaises(ValueError):angle(x)
        self.assertEqual(value(-1000.),'-1.00 kN')
        self.assertEqual(value(-.7),'0.00 kN')
        self.assertEqual(stroke(18.),160.)
        self.assertLess(stroke(494/24),247.925)
        self.assertGreater(stroke(495/24),247.925)
        self.assertEqual(stroke(22.75),300.)

    def test_distinct_mesh_positions_never_reset(self):
        from fracture.study import mesh_mm
        stroke=[mesh_mm(i) for i in range(432)]
        self.assertEqual(stroke[0],0.)
        self.assertTrue(np.all(np.diff(stroke)>=0))
        self.assertGreater(stroke.count(94),48)
        self.assertEqual(stroke[-1],160.)

    def test_plateau_must_match_its_own_grid(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from fracture.evidence import dump
        from fracture.force_levels import CROSS,PROFILES
        from fracture.ramp_evidence import same_ramp
        identity=dict(name='doubao',dt_ms=.001,onset=[[7,1]],losses=[])
        rows=np.zeros((4,26))
        rows[:,0]=np.arange(79,83)*1000
        rows[:,25]=[79.,80.,81.,82.]
        with TemporaryDirectory() as d:
            for key,source in CROSS.items():
                path=Path(d)/('doubao-'+key+'.json')
                before=path.with_name('doubao-'+source+'.json')
                base=dict(identity,profile=source,case=before.stem)
                dump(before,base)
                np.savetxt(before.with_suffix('.csv'),rows,header='header',delimiter=',')
                current=dict(identity,profile=key)
                changed=rows.copy()
                changed[-1,5]=10
                verified=same_ramp(path,current,changed,PROFILES[key])
                self.assertEqual((verified['batches'],verified['reference']),(3,before.stem))
                changed[1,5]=1
                with self.assertRaises(AssertionError):
                    same_ramp(path,current,changed,PROFILES[key])
                with self.assertRaises(AssertionError):
                    same_ramp(path,current,rows,PROFILES['hold15'])

    def test_pushrod_window_has_no_future_values(self):
        from fracture.reaction import mean_response
        # Unequal batch durations, mixed signs. The fifth reaction cannot
        # influence the first four-batch reading.
        rows=np.zeros((5,26))
        rows[:,0]=[2,5,6,10,11]
        rows[:,25]=rows[:,0]*.005
        rows[:,22]=[-1000,-2000,500,-5000,30000]
        t,v=mean_response(rows)
        np.testing.assert_allclose(t,[.05,.055])
        np.testing.assert_allclose(v,[(2+6-.5+20)/10,(6-.5+20-30)/9])
        rows[-1,22]=0
        self.assertEqual(mean_response(rows)[1][0],v[0])

    def test_censored_and_bracketed_events(self):
        from fracture.report import span
        self.assertEqual(span(None),'—')
        self.assertEqual(span([8.4447765,8.4607248]),'8.444–8.461')
        self.assertEqual(span([1.,1.]),'1.000–1.000')
        with self.assertRaises(AssertionError):
            span([3.,2.])

    def test_cross_section_loss(self):
        from fracture.ligament import payload
        q=payload(check=False)
        for r,d in ((2,11.6),(4,10.7)):
            a,b=(q[f'R{r}-G{g}-v0.6'] for g in (1,2))
            self.assertLess(a['samples'][a['splitIndex']][0],d)
            self.assertGreater(b['samples'][b['firstIndex']-1][0],d)
            for item in (a,b):
                self.assertGreater(item['firstX'],0.)
                self.assertLess(item['firstX'],15.)
                self.assertEqual(item['samples'][-1][2],len(item['rects']))


    def test_geometry_and_mass(self):
        for name in ('doubao','qwen','deepseek','kimi'):
            m,_,_=geometry(name,2)
            links,axis,nr=sliding_geometry(m,interfaces(m))
            self.assertEqual(nr,24)
            self.assertEqual(len(axis),len(m.bearings))
            self.assertTrue(np.all(links[:len(axis),3]==0))
            self.assertTrue(np.all(m.xyz[axis[:,0],1]<m.xyz[axis[:,1],1]))
            expected=np.dot(m.vol,np.array([.00785,.0078])[parts(m)[1]])
            self.assertAlmostEqual(nodal_mass(m,parts(m)[1]).sum(),expected)
            self.assertGreater(expected,2000)
            self.assertLess(expected,2500)

    def test_one_cell_is_not_a_tear(self):
        cfg=Config('doubao',2)
        m,_,tests=geometry(cfg.name,cfg.grid)
        dead=np.zeros(len(m.cells),int)
        possible=tests['negative_z'][0]
        dead[np.flatnonzero(possible)[0]]=100
        self.assertFalse(any(paths(cfg,dead).values()))

    def test_two_ligaments(self):
        cfg=Config('kimi',2)
        m,_,tests=geometry(cfg.name,cfg.grid)
        dead=np.zeros(len(m.cells),int)
        dead[tests['negative_z'][0]]=17
        a=paths(cfg,dead)
        self.assertEqual(a['negative_z'],17)
        self.assertIsNone(a['positive_z'])
        self.assertIsNone(a['arm_span'])
        dead[tests['positive_z'][0]]=31
        a=paths(cfg,dead)
        self.assertEqual(a['arm_span'],31)
        self.assertEqual(a['positive_z'],31)
        self.assertEqual(a['shoe_free'],31)
        self.assertIsNone(a['output_pin'])

    def test_shared_vertex(self):
        cells=np.array([[0,1,2,3,4,5,6,7],[7,8,9,10,11,12,13,14]])
        self.assertTrue(connected(15,cells,[0],[14]))
        self.assertFalse(connected(15,cells[:1],[0],[14]))

    def test_ramp_and_causal_average(self):
        cfg=Config()
        t=np.linspace(0.,18.,3601)
        x=travel(t,cfg)
        self.assertEqual(x[0],0.)
        self.assertTrue(np.all(np.diff(x)>0))
        self.assertAlmostEqual(travel(12.,cfg),12.)
        self.assertAlmostEqual(x[-1],24.)
        trace=np.column_stack((t[1:],x[1:],100*x[1:],t[1:]*0,300*x[1:],-400*x[1:]))
        a=bins(trace,cfg,1.)
        f=rolling(a[:,2],10)
        self.assertAlmostEqual(f[139],1350.,places=2)
        self.assertLess(abs(a[139,2]+a[139,3]+a[139,4]),1.e-4)
        a[140:,2]=1.e8
        self.assertEqual(f[139],rolling(a[:,2],10)[139])

    def test_same_section_does_not_imply_same_assembly(self):
        from fracture.section import section
        dimensions=[section(name) for name in ('doubao','qwen','deepseek','kimi')]
        self.assertTrue(all(row==dimensions[0] for row in dimensions))
        self.assertAlmostEqual(dimensions[0]['plastic_modulus_mm3'],7507.08)

    def test_qt_sensitivity_scope(self):
        from fracture.variants import QT,material
        from fracture.section import uniform_true_to_nominal
        original=metals('base')
        for option,target in QT.items():
            with material(option):
                table=metals(option)
                np.testing.assert_array_equal(table[0],original[0])
                self.assertEqual(table[1,0],original[1,0])
                np.testing.assert_array_equal(table[1,4:],original[1,4:])
                self.assertAlmostEqual(uniform_true_to_nominal(table[1]),target,places=3)
            np.testing.assert_array_equal(metals('base'),original)

    def test_gauge_plane_coordinates(self):
        from fracture.gauge import PAPER,sample
        for label,params in PAPER.items():
            x,c,law,faces,z=sample(label,.001)
            marker=params[3]/2
            self.assertAlmostEqual(np.interp(marker,z,x[faces,2].mean(axis=(1,2,3))),marker)
            self.assertGreater(law[4],.04)

    def test_only_specified_parameters_vary(self):
        b=metals('base')
        for case in ('short','long','soft','hard'):
            table=metals(case)
            np.testing.assert_array_equal(table[:,0],b[:,0])
            np.testing.assert_array_equal(table[:,8],b[:,8])
            if case in ('short','long'):
                np.testing.assert_array_equal(table[:,:6],b[:,:6])
            else:
                np.testing.assert_array_equal(table[:,6:],b[:,6:])


if __name__=='__main__':
    unittest.main()
