"""Independently reproduce the gallery camera path and both force readings at each station."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import re

import numpy as np

from fracture.clearance import history
from fracture.evidence import load,RESULT
from fracture.film import stream
from fracture.hull_clearance import EXTRA
from fracture.transfer import state

if __package__:
    from .flight import COUNT,FPS,SECONDS,C,S
    from .gallery import trace,NAMES
    from .optical_clearance import check
else:
    from flight import COUNT,FPS,SECONDS,C,S
    from gallery import trace,NAMES
    from optical_clearance import check

HERE=Path(__file__).resolve().parent
FOLDER=RESULT/'film'
TABLE=FOLDER/'passage.csv'
INFO=FOLDER/'passage.json'
OUT=Path('work/cinema/voyage')
TITLE='pedal-passage-4k.mp4'
SMALL='pedal-passage-1080p.mp4'
MARKS='pedal-passage.srt'
TAG='passage-1'
KEYS=['foot_N','fork_N','removed','state','sample_step','certificate_step']
NICK=['豆包','Qwen','DeepSeek','Kimi']
COUNTER=dict(loading=0,peak_reached=1,local_loss=2,one_side_open=3,separation_certified=4)
EVENTS=['loading','peak_reached','local_loss','one_side_open','separation_certified']
RENDER=['scope.cpp','scope.py','optics.py','gallery.py','flight.py','shoot.py','optical_clearance.py']


def signature(width,samples):
    digest=sha256(f'{width}/{samples}/{COUNT}/{FPS}\n'.encode('ascii'))
    for name in RENDER:
        digest.update((HERE/name).read_bytes().replace(b'\r\n',b'\n'))
    for i in range(4):
        d=trace(i)
        for key in ['dead','part','position','faces','frames']:
            digest.update(np.asarray(d[key]).tobytes())
    return digest.hexdigest()


def series(i,h):
    name=NAMES[i]
    d=trace(i)
    key=name+'-centre-main'
    get=lambda p:next(item for item in load(EXTRA/p) if item['case']==key)
    r=get('summary.json')
    s=get('separation.json')
    assert s['certified_to_end'] and r['grid']==2
    assert r['status']=='travel_limit'
    assert all(not r['paths'][k] for k in ['positive_z','arm_span','pivot_pin','output_pin','shoe_free'])
    c=s['certificates']
    gap=c[0]['head_mm']
    bins=np.arange(3001)*.1
    data=np.loadtxt(EXTRA/'cases'/(key+'.csv'),delimiter=',',skiprows=1)
    np.testing.assert_allclose(data[:,0],bins[1:],rtol=0,atol=1.e-9)
    # The visible gauges use the same rolling average as the other displacement films.
    ref=history(data)
    gauges=[]
    for k,p in enumerate(('foot','fork')):
        np.testing.assert_allclose(d[p],ref[k],atol=.501,rtol=0.)
        gauges.append(np.interp(h,bins,np.r_[0.,d[p]]))
    q=d['frames']
    assert np.all(np.diff(q[:,1])>0) and q[0,1]==0. and q[-1,1]>=h[-1]
    steps=np.interp(h,q[:,1],q[:,0])
    teeth=np.sort(d['dead'][d['dead']>0])
    loss=np.searchsorted(teeth,steps,side='right')
    certs=np.array([v['step'] for v in c],dtype=int)
    last=np.r_[0,certs][np.searchsorted(certs,steps,side='right')]
    phase=[state(r,gap,x) for x in h]
    order=np.array([COUNTER[s] for s in phase])
    assert set(order)==set(range(5)) and (np.diff(order)>=0).all()
    assert np.array_equal(order>=2,loss>0)
    assert np.array_equal(order==4,last>0)
    stamps=[int(np.argmax(order>=k)) for k in range(5)]
    values=list(zip(*gauges,loss,phase,steps,last,strict=True))
    meta=dict(case=key,first_frame=dict(zip(EVENTS,stamps)),peak_foot_N=r['peak']['foot_N'],
              tear_head_mm=r['paths']['negative_z']['trigger_head_mm'],
              separation_head_mm=gap,arm_span=False)
    return values,meta


def ledger():
    times=np.arange(COUNT)/FPS
    h=S(times)[:,0].clip(0,300)
    rail=C(times)
    lower,crosses=check()
    out=io.StringIO()
    dest=csv.writer(out,lineterminator='\n')
    dest.writerow(['frame_zero_based','second','head_mm','camera_clearance_lower_mm','crossing',
        'camera_x','camera_y','camera_z','aim_x','aim_y','aim_z','lens_mm','roll_deg','defocus',
        *[name+'_'+key for name in NAMES for key in KEYS]])
    data,meta=zip(*(series(i,h) for i in range(4)))
    for i,k in enumerate(crosses):
        assert h[k]==300 and all(k>m['first_frame']['separation_certified'] for m in meta)
        meta[i]['crossing_during_frame']=k
    for j in range(COUNT):
        bay=NAMES[crosses.index(j)] if j in crosses else ''
        row=[j,'%.6f'%times[j],'%.6f'%h[j],'%.3f'%(np.floor(lower[j]*1000)/1000),bay,
             *['%.5f'%x for x in rail[j]]]
        for s in data:
            a,b,n,phase,k,v=s[j]
            row.extend(['%.3f'%a,'%.3f'%b,int(n),phase,'%.4f'%k,int(v) if v else ''])
        dest.writerow(row)
    return out.getvalue(),list(meta)


def read(path=TABLE):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding='utf8'))))


def verify(video=None,write=False):
    table,stations=ledger()
    if write:TABLE.write_text(table,encoding='utf8',newline='\n')
    assert TABLE.read_text(encoding='utf8')==table
    from .notes import check_cues,subtitle
    check_cues(read())
    if INFO.exists() or video:
        r=load(INFO)
        assert r['release']==TAG and r['frames']==COUNT and r['fps']==FPS and r['seconds']==SECONDS
        assert r['stations']==stations and r['timeline_sha256']==sha256(table.encode()).hexdigest()
        assert r['geometry_and_camera_sha256']==signature(3840,4)
        assert r['camera']=='continuous' and [d['file'] for d in r['assets']]==[TITLE,SMALL,MARKS]
        sub=subtitle().encode('utf8')
        assert len(sub)==r['assets'][2]['bytes'] and sha256(sub).hexdigest()==r['assets'][2]['sha256']
        for d in r['assets']:
            assert d['bytes']>0 and re.fullmatch('[0-9a-f]{64}',d['sha256'])
        if video:
            item=next(d for d in r['assets'] if d['file']==video.name)
            assert video.stat().st_size==item['bytes'] and stream(video)==item['sha256']
            if video.suffix=='.mp4':
                from fracture.finish import validate
                validate(video,item['width'],COUNT,True)
    print('Four assemblies and one camera path checked',COUNT,'frames')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--video',type=Path)
    args=p.parse_args()
    verify(args.video,args.write)
