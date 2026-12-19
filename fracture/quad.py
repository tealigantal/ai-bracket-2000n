"""Trace every state of the four-view synchronized movie to released snapshots."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import re

from .evidence import dump, load
from .film import FOLDER, CACHE, TAG, stream, timeline
from .matched import TOTAL, FPS, DURATION, stroke, lane, check
from .tracking import NAMES, PITCH

CSV=FOLDER/'synchronized.csv'
INFO=FOLDER/'synchronized.json'
NAME='pedal-sync-4k.mp4'
DIRECTORY=CACHE/'guarded'/'synchronized'
STATES=('loading','peak_reached','local_loss','one_side_open')


def ledger():
    check()
    from .guarded import data
    return timeline(TOTAL,stroke,lambda t:lane(0,t),guarded_data=data())


def steps(table):
    rows=list(csv.DictReader(io.StringIO(table)))
    assert len(rows)==TOTAL
    for i,row in enumerate(rows):
        assert int(row['frame_zero_based'])==i
        assert abs(float(row['head_mm'])-stroke(i/FPS))<.000006
        for j,key in enumerate(NAMES):
            eye,target,*_=lane(j,i/FPS)
            assert abs(eye[0]-float(row['camera_x'])-PITCH*j)<.000006
            assert abs(target[0]-float(row['aim_x'])-PITCH*j)<.000006
            assert 0<=float(row[key+'_foot_kN'])<100
    for key in NAMES:
        states=[r[key+'_state'] for r in rows]
        assert list(dict.fromkeys(states))==list(STATES)
        assert states==sorted(states,key=STATES.index)
    return rows


def camera_digest():
    code=sha256()
    for src in ('matched.py','quad_render.py','guarded.py'):
        code.update(Path(__file__).with_name(src).read_bytes().replace(b'\r\n',b'\n'))
    return code.hexdigest()


def check_inputs(frames):
    assert (frames/'path.txt').read_text(encoding='ascii').strip()==camera_digest()
    sig={(frames/k/'signature.txt').read_text(encoding='ascii').strip() for k in NAMES}
    assert len(sig)==1 and re.fullmatch('[0-9a-f]{64}',next(iter(sig)))
    for k in NAMES:
        assert [p.name for p in sorted((frames/k).glob('*.png'))]==[f'{i:04}.png' for i in range(TOTAL)]
    return next(iter(sig))


def sign(video,frames):
    from .finish import validate
    signature=check_inputs(frames)
    validate(video,frames=TOTAL,sound=False)
    table=ledger()
    steps(table)
    CSV.write_text(table,encoding='utf8',newline='\n')
    dump(INFO,dict(asset=NAME,release=TAG,bytes=video.stat().st_size,sha256=stream(video),
                   width=3840,height=2160,fps=FPS,frames=TOTAL,seconds=DURATION,video='H.264 BT.709',
                   audio=None,solver='hull',grid=2,limit_mm=160,renderer='Blender 4.5.17 Cycles',camera='four matched 1920x1080 views',
                   frame_cache_signature=signature,matched_signature=camera_digest(),
                   timeline_sha256=sha256(table.encode('utf8')).hexdigest()))


def verify(video=None):
    table=ledger()
    steps(table)
    assert CSV.read_text(encoding='utf8')==table
    if INFO.exists() or video is not None:
        meta=load(INFO)
        assert (meta['width'],meta['height'],meta['frames'],meta['fps'])==(3840,2160,TOTAL,FPS)
        assert meta['solver']=='hull' and meta['limit_mm']==160 and meta['grid']==2
        assert TOTAL==FPS*meta['seconds'] and meta['matched_signature']==camera_digest()
        assert meta['asset']==NAME and meta['release']==TAG and meta['audio'] is None
        assert meta['timeline_sha256']==sha256(table.encode('utf8')).hexdigest()
        assert re.fullmatch('[0-9a-f]{64}',meta['sha256'])
        if video is not None:
            from .finish import validate
            assert video.stat().st_size==meta['bytes'] and stream(video)==meta['sha256']
            validate(video,frames=TOTAL,sound=False)
    print('Verified the synchronized timeline for',TOTAL,'frames',
          ('and the viewing copy' if video else 'without video'))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--video',type=Path)
    ap.add_argument('--timeline',action='store_true')
    ap.add_argument('--sign',action='store_true')
    opt=ap.parse_args()
    if opt.timeline:
        FOLDER.mkdir(parents=True,exist_ok=True)
        CSV.write_text(ledger(),encoding='utf8',newline='\n')
    if opt.sign:sign(CACHE/NAME,DIRECTORY)
    verify(opt.video)
