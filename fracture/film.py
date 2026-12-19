"""Frame ledger and optional SHA-256 check of the full-resolution release."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

import numpy as np

from .clearance import TARGET
from .evidence import RESULT,dump,load
from .cinema import array
from .tracking import COUNT,FPS,SECONDS,stroke,camera,NAMES

FOLDER=RESULT/'film'
LEDGER=FOLDER/'timeline.csv'
INFO=FOLDER/'release.json'
CACHE=Path('work/cinema')
TAG='fracture-1'
NAME='pedal-film-4k.mp4'


def stream(path):
    h=sha256()
    with path.open('rb') as f:
        while data:=f.read(1024**2):h.update(data)
    return h.hexdigest()


def timeline(count=COUNT,travel=stroke,point_of_view=camera,guarded_data=None):
    if guarded_data is None:
        page=(TARGET/'extension.html').read_text(encoding='utf8')
        table=json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>',page).group(1))
        evidence={q['case']:q for q in load(TARGET/'clearance.json')}
    else:
        table=guarded_data
        evidence=None
    keys=['frame_zero_based','second','head_mm','camera_x','camera_y','camera_z',
          'aim_x','aim_y','aim_z','lens_mm','roll_deg','f_stop']
    phases={}
    for name in NAMES:
        data=table[name]
        keys.extend([name+'_'+suffix for suffix in ('foot_kN','step_interpolated','removed','state')])
        marks=data['reference']
        gap=evidence[marks['case']]['certificates'][0]['head_mm'] if evidence is not None else np.inf
        threshold=[0.,marks['peak']['head_mm'],marks['first_loss']['trigger_head_mm'],
                   marks['paths']['negative_z']['trigger_head_mm'],gap]
        assert np.min(np.diff(threshold))>0
        phases[name]=(np.array([s[1] for s in data['frames']]),
                      np.array([s[0] for s in data['frames']]),
                      np.trim_zeros(np.sort(array(data['dead'],'<i4')),'f'),
                      np.r_[0,np.array(data['foot'],float)]/1000,
                      threshold)
    text=io.StringIO()
    out=csv.writer(text,lineterminator='\n')
    out.writerow(keys)
    prev=0
    for i in range(count):
        t=i/FPS
        head=travel(t)
        assert head>=prev-1.e-8
        prev=head
        loc,aim,lens,roll,ap=point_of_view(t)
        fields=[i,round(t,6),round(head,5),*[round(x,5) for x in (*loc,*aim,lens,roll,ap)]]
        for name in NAMES:
            height,steps,dead,f,threshold=phases[name]
            j=float(np.interp(head,height,steps))
            erased=int(np.searchsorted(dead,j,'right'))
            power=float(np.interp(head,np.arange(len(f))/10,f))
            state=['loading','peak_reached','local_loss','one_side_open',
                   'separation_certified'][np.searchsorted(threshold[1:],head,'right')]
            assert (erased>0)==(state not in ('loading','peak_reached'))
            fields.extend([f'{power:.2f}',round(j,3),erased,state])
        out.writerow(fields)
    return text.getvalue()


def write_timeline():
    FOLDER.mkdir(parents=True,exist_ok=True)
    LEDGER.write_text(timeline(),encoding='utf8',newline='\n')


def sign(path,frames):
    from .finish import validate
    from .titles import validate as check_titles,records
    check_titles(records())
    signature=(frames/'signature.txt').read_text(encoding='ascii').strip()
    assert re.fullmatch('[0-9a-f]{64}',signature)
    assert [p.name for p in sorted(frames.glob('*.png'))]==[f'{i:04}.png' for i in range(COUNT)]
    validate(path)
    write_timeline()
    meta=dict(asset=NAME,release=TAG,bytes=path.stat().st_size,sha256=stream(path),
              width=3840,height=2160,fps=FPS,frames=COUNT,seconds=SECONDS,video='H.264 BT.709',
              audio='AAC stereo 48 kHz, generated sound design',
              renderer='Blender 4.5.17 Cycles',camera='continuous',frame_cache_signature=signature,
              timeline_sha256=sha256(timeline().encode('utf8')).hexdigest())
    dump(INFO,meta)
    print(path,meta['bytes'],meta['sha256'])


def verify(video=None):
    assert LEDGER.read_text(encoding='utf8')==timeline()
    if INFO.is_file() or video is not None:
        meta=load(INFO)
        assert meta['asset']==NAME and meta['release']==TAG
        assert (meta['width'],meta['height'],meta['frames'],meta['fps'])==(3840,2160,COUNT,FPS)
        assert COUNT==FPS*meta['seconds']
        assert re.fullmatch('[0-9a-f]{64}',meta['sha256'])
        assert meta['timeline_sha256']==sha256(timeline().encode('utf8')).hexdigest()
        if video is not None:
            assert video.stat().st_size==meta['bytes'] and stream(video)==meta['sha256']
            from .finish import validate
            validate(video)
    print('Verified the timeline for',COUNT,'frames',('and the viewing copy' if video else 'without video'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video',type=Path)
    parser.add_argument('--sign',type=Path,help='Directory of original rendered frames')
    parser.add_argument('--timeline',action='store_true')
    flags=parser.parse_args()
    if flags.timeline:write_timeline()
    if flags.sign:sign(CACHE/NAME,flags.sign)
    verify(flags.video)
