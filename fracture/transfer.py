"""Build a continuous two-instrument view from the guarded, extended stroke.

Only published coordinates, deletion steps and support reactions enter the shot.
The camera is local to bay 03. Other bays are always at the same head travel.
"""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import re

import numpy as np

from .cinema import array,unpack
from .clearance import summarize,history
from .evidence import load,dump,RESULT
from .film import stream,TAG
from .hull_clearance import ROOT,EXTRA
from .payload import pack,skin
from .series import Config,travel
from .topology import geometry
from .transfer_path import NAMES,HERO,COUNT,FPS,SECONDS,stroke,camera,check,angle

CACHE=Path('work/cinema/transfer')
FOLDER=RESULT/'film'
LEDGER=FOLDER/'transfer.csv'
INFO=FOLDER/'transfer.json'
NAME='pedal-transfer-4k.mp4'
KEY=HERO+'-centre-main'


def payload(name):
    key=name+'-centre-main'
    m,_,_=geometry(name,2)
    doc=load(EXTRA/'cases'/(key+'.json'))
    cfg=Config(**doc['config'])
    src=load(ROOT/'snapshots'/(key+'.json'))
    assert src['extension'] and src['unit_mm']==.01 and src['case']==doc['case']==key
    assert cfg.grid==2 and cfg.sliding==6 and cfg.offset==0 and cfg.case=='base'
    assert doc['status']=='travel_limit' and not doc['guard']['statistics']['failure_mask']
    steps=np.asarray(src['steps'])
    delta=array(src['delta_xyz_gzip'],src['dtype']).reshape(-1,len(m.xyz),3)
    assert len(delta)==len(steps)-1 and np.max(np.abs(delta))<32767
    u=np.zeros((len(steps),len(m.xyz),2),np.int32)
    u[1:]=np.cumsum(delta[:,:,[0,2]],axis=0)
    evidence,case=summarize(name,steps,u,target=EXTRA)
    cert=next(q for q in load(EXTRA/'separation.json') if q['case']==key)
    assert evidence==cert and cert['certified_to_end']
    case['delta']=pack(delta[:,:,[0,2]].astype('<i2'))
    case['deltaY']=pack(delta[:,:,1].astype('<i2'))
    # Exactly the same step-to-travel conversion as in the 160 mm film.
    for frame in case['frames']:frame[1]=float(travel(frame[0]*doc['dt_ms'],cfg))
    assert case['frames'][-1][1]>=300
    return case


def export():
    from .markings import generate
    from .guarded import data as original
    CACHE.mkdir(parents=True,exist_ok=True)
    generate(CACHE)
    initial=original()
    for name in NAMES:
        obj=unpack(name,payload(name))
        before=unpack(name,initial[name])
        n=len(before['frames'])
        # Verify points for all coordinates shared by both visible skins.
        for k,low,high in (('foot',0,20000),('fork',-10000,70000)):
            np.testing.assert_array_equal(obj[k][:1600],before[k])
            # Neither dial may pin at a scale limit, including the three
            # surrounding rigs in the wide view and reverse reactions.
            assert low<=np.min(obj[k])<=np.max(obj[k])<=high
        np.testing.assert_allclose(obj['frames'][:n,:2],before['frames'][:,:2],atol=1.e-8)
        np.testing.assert_array_equal(obj['frames'][:n,4],before['frames'][:,4])
        # Later deletions may expose extra internal faces. Compare the
        # original mesh node labels, not the compacted surface array indices.
        m,parts,_=geometry(name,2)
        def node_ids(packet):return skin(m,parts,set(np.flatnonzero(packet['dead'])))[0]
        ids=node_ids(obj)
        old=node_ids(before)
        local=np.searchsorted(ids,old)
        np.testing.assert_array_equal(ids[local],old)
        np.testing.assert_array_equal(obj['position'][:n,local],before['position'])
        final=int(before['frames'][-1,0])
        np.testing.assert_array_equal(np.where(obj['dead']<=final,obj['dead'],0),before['dead'])
        np.savez_compressed(CACHE/(name+'.npz'),**obj)
        print(name,'matched',n,'of',len(obj['frames']),'positions')


def state(row,gap,h):
    q=row['paths']
    if h>=gap:return 'separation_certified'
    if h>=q['negative_z']['trigger_head_mm']:return 'one_side_open'
    if h>=row['first_loss']['trigger_head_mm']:return 'local_loss'
    return 'peak_reached' if h>=row['peak']['head_mm'] else 'loading'


def timeline():
    check()
    case=payload(HERO)
    row=case['reference']
    assert not any(row['paths'][k] for k in ('positive_z','arm_span','shoe_free','output_pin','pivot_pin'))
    data=next(q for q in load(EXTRA/'separation.json') if q['case']==KEY)
    certificates=data['certificates']
    gap=certificates[0]['head_mm']
    hist=np.loadtxt(EXTRA/'cases'/(KEY+'.csv'),delimiter=',',skiprows=1)
    avg=history(hist)
    indices=np.arange(len(hist)+1)/10.
    np.testing.assert_allclose(indices[1:],hist[:,0])
    f=[np.r_[0.,case[key]] for key in ('foot','fork')]
    for j in range(2):np.testing.assert_allclose(f[j][1:],avg[j],atol=.501)
    heights=np.array([q[1] for q in case['frames']])
    ids=np.array([q[0] for q in case['frames']])
    assert np.all(np.diff(heights)>0)
    dead=array(case['dead'],'<i4')
    origin=load(EXTRA/'cases'/(KEY+'.json'))
    step_time=origin['dt_ms']
    w=io.StringIO()
    writer=csv.writer(w,lineterminator='\n')
    writer.writerow(('frame_zero_based','second','head_mm','foot_N','fork_N','step_interpolated',
                     'simulation_ms','removed','state','certificate_step','gap_lower_mm_at_certificate',
                     'camera_x','camera_y','camera_z','aim_x','aim_y','aim_z','lens_mm','roll_deg','f_stop'))
    seen=set()
    for i in range(COUNT):
        t=i/FPS
        h=stroke(t)
        pos,aim,lens,roll,ap=camera(t)
        a,b=[float(np.interp(h,indices,col)) for col in f]
        assert 0.<=a<=20000.
        angle(b)
        step=float(np.interp(h,heights,ids))
        gone=int(np.sum((dead>0)&(dead<=step)))
        phase=state(row,gap,h)
        seen.add(phase)
        assert bool(gone)==(phase not in ('loading','peak_reached'))
        cert=next((q for q in reversed(certificates) if q['step']<=step),None)
        assert bool(cert)==(phase=='separation_certified')
        # Foot and fork are plotted on the same timebase. The gap is only
        # certified at the specific stored step, never between snapshots.
        writer.writerow((i,round(t,6),round(h,6),round(a,3),round(b,3),round(step,4),
                         round(step_time*step,7),gone,phase,cert['step'] if cert else '',
                         cert['lower_mm'] if cert else '',
                         *[round(x,5) for x in (*pos,*aim,lens,roll,ap)]))
    assert len(seen)==5
    return w.getvalue()


def rows():
    return list(csv.DictReader(io.StringIO(LEDGER.read_text(encoding='utf8'))))


def path_signature():
    h=sha256()
    for name in ('transfer_render.py','transfer_path.py','force_dial.py'):
        h.update(Path(__file__).with_name(name).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def sign():
    from .finish import validate
    frames=CACHE/'master'
    assert sorted(p.name for p in frames.glob('*.png'))==[f'{i:04}.png' for i in range(COUNT)]
    ledger=timeline()
    assert ledger==LEDGER.read_text(encoding='utf8')
    assert path_signature()==(frames/'path.txt').read_text(encoding='ascii').strip()
    path=CACHE/NAME
    validate(path,frames=COUNT)
    dump(INFO,dict(asset=NAME,release=TAG,sha256=stream(path),bytes=path.stat().st_size,
                   camera='continuous',case=KEY,branch='hull/extended',
                   timeline_sha256=sha256(ledger.encode('utf8')).hexdigest(),
                   frame_cache_signature=(frames/'signature.txt').read_text(encoding='ascii').strip(),
                   path_signature=(frames/'path.txt').read_text(encoding='ascii').strip(),
                   width=3840,height=2160,frames=COUNT,seconds=SECONDS,fps=FPS,
                   renderer='Blender 4.5.17 Cycles',audio='AAC simulated stereo 48 kHz'))


def verify(video=None):
    ledger=timeline()
    assert LEDGER.read_text(encoding='utf8')==ledger
    if INFO.exists() or video is not None:
        r=load(INFO)
        assert (r['case'],r['branch'],r['release'],r['asset'])==(KEY,'hull/extended',TAG,NAME)
        assert (r['width'],r['height'],r['frames'],r['fps'],r['seconds'])==(3840,2160,COUNT,FPS,SECONDS)
        assert r['timeline_sha256']==sha256(ledger.encode('utf8')).hexdigest()
        assert r['path_signature']==path_signature() and r['camera']=='continuous'
        for k in ('frame_cache_signature','path_signature','sha256'):assert re.fullmatch('[0-9a-f]{64}',r[k])
        if video is not None:
            from .finish import validate
            assert video.stat().st_size==r['bytes'] and stream(video)==r['sha256']
            validate(video,frames=COUNT)
    print('Recomputed both gauges and camera for',COUNT,'frames')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--prepare',action='store_true')
    cli.add_argument('--sign',action='store_true')
    cli.add_argument('--video',type=Path)
    flags=cli.parse_args()
    if flags.prepare:
        export()
        LEDGER.write_text(timeline(),encoding='utf8',newline='\n')
    if flags.sign:sign()
    verify(flags.video)
