"""Match the continuous force tour to actual simulation times and observed events."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

import numpy as np

from .evidence import dump,load
from .film import FOLDER,TAG,stream
from .force_path import FPS,TOTAL,SECONDS,PAUSE,RESUME,camera,time_at,law,check,FOCUS
from .force_ramp import ROOT,PROFILES
from .ramp_guide import tear
from .ramp_motion import CACHE,NAMES

INFO=FOLDER/'prescribed.json'
TABLE=FOLDER/'prescribed.csv'
NAME='pedal-force-4k.mp4'


def cases():
    items={r['name']:r for r in load(ROOT/'summary.json') if r['profile']=='rise'}
    assert set(items)==set(NAMES) and not any(r['numerically_censored'] for r in items.values())
    return {k:items[k] for k in NAMES}


def source(name):
    path=ROOT/'cases'/(name+'-rise.json')
    d=load(path)
    a=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1)
    dt=d['dt_ms']
    end=min(a[-1,0]*dt,PROFILES['rise'].end())
    if d['first_160_step']>0:end=min(end,d['first_160_step']*dt)
    death=np.sort(np.array([k-1 for _,k,*_ in d['losses']],np.int64))
    return dict(dt=dt,steps=np.r_[0,a[:,0]],t=np.r_[0,a[:,25]],z=np.r_[0,a[:,1]],
                dead=death,end=float(end))


def exposure():
    data=cases()
    end={name:source(name)['end'] for name in NAMES}
    # Pre-declared editing rule. Hold half way between the second and third
    # one-sided tears, clipped to the common admissible time interval.
    moments=sorted(tear(q)['time_ms'] for q in data.values() if tear(q))
    aim=.5*(moments[1]+moments[2]) if len(moments)>=3 else min(end.values())
    common=min(aim,min(end.values())-.01)
    final=max(end.values())
    check(common,final)
    return dict(common_ms=common,ends_ms=end,last_ms=final)


def ledger():
    settings=exposure()
    common=settings['common_ms']
    final=settings['last_ms']
    data=cases()
    signals={k:source(k) for k in NAMES}
    fields=['frame_zero_based','film_s','sim_ms','frozen_comparison','camera_x','camera_y','camera_z',
            'aim_x','aim_y','aim_z','lens_mm','roll_deg','f_stop','focus']
    for k in NAMES:
        fields.extend(k+'_'+v for v in ('ms','applied_N','shoe_mm','removed','state','finished'))
    table=io.StringIO()
    writer=csv.writer(table,lineterminator='\n')
    writer.writerow(fields)
    for i in range(TOTAL):
        t=i/FPS
        test=time_at(t,common,final)
        a,b,c,d,e=camera(t)
        attention=next((NAMES[j] for start,stop,j in FOCUS if start<=t<=stop),'')
        line=[i,round(t,6),round(test,8),int(PAUSE<=t<=RESUME),
              *[round(x,6) for x in (*a,*b,c,d,e)],attention]
        for name,h in signals.items():
            until=h['end']
            ms=min(test,until)
            z=float(np.interp(ms,h['t'],h['z']))
            step=np.interp(ms,h['t'],h['steps'])
            count=int(np.searchsorted(h['dead'],step,side='right'))
            load_N=law(ms)
            assert abs(load_N-PROFILES['rise'].target(ms))<1.e-6
            r=data[name]
            code='loading'
            for key,action in [('damage_onset',r['first_damage']),('local_loss',r['first_loss']),('one_side_open',tear(r)),
                               ('arm_span',r['paths']['arm_span']),('shoe_free',r['paths']['shoe_free'])]:
                if action and step>=action['step']-1:code=key
            assert (count>0)==(code not in ('loading','damage_onset'))
            line.extend([round(ms,8),round(load_N,3),round(z,5),count,code,int(test>=until-1.e-8)])
        writer.writerow(line)
    return table.getvalue()


def check_rows(text):
    rows=list(csv.DictReader(io.StringIO(text)))
    assert len(rows)==TOTAL
    settings=exposure()
    for i,row in enumerate(rows):
        assert i==int(row['frame_zero_based']) and abs(i/FPS-float(row['film_s']))<.000001
        if int(row['frozen_comparison']):
            assert all(not int(row[k+'_finished']) for k in NAMES)
            assert len({row[k+'_applied_N'] for k in NAMES})==1
            assert abs(float(row['sim_ms'])-settings['common_ms'])<1.e-7
    assert {s['focus'] for s in rows}=={'',*NAMES}
    for key in NAMES:
        for field in ('_ms','_applied_N','_removed','_finished'):
            assert np.min(np.diff([float(row[key+field]) for row in rows]))>=-1.e-9
        assert rows[-1][key+'_finished']=='1'
    return rows


def code_hash():
    h=sha256()
    for path in ('force_render.py','force_dial.py','force_path.py','ramp_motion.py'):
        h.update(Path(__file__).with_name(path).read_bytes().replace(b'\r\n',b'\n'))
    content=json.dumps(exposure(),ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    h.update(content.encode())
    return h.hexdigest()


def prepare():
    CACHE.mkdir(exist_ok=True,parents=True)
    dump(CACHE/'exposure.json',exposure())
    table=ledger()
    check_rows(table)
    TABLE.write_text(table,encoding='utf8',newline='\n')
    print(exposure())


def sign():
    from .finish import validate
    base=CACHE/'master'
    assert (base/'path.txt').read_text(encoding='ascii').strip()==code_hash()
    assert [p.name for p in sorted(base.glob('*.png'))]==[f'{i:04}.png' for i in range(TOTAL)]
    stamp=(base/'signature.txt').read_text(encoding='ascii').strip()
    assert re.fullmatch('[0-9a-f]{64}',stamp)
    path=CACHE/NAME
    validate(path,frames=TOTAL)
    dump(INFO,dict(asset=NAME,release=TAG,bytes=path.stat().st_size,sha256=stream(path),
        width=3840,height=2160,fps=FPS,frames=TOTAL,seconds=SECONDS,video='H.264 BT.709',
        audio='AAC stereo 48 kHz, synthesized',solver='prescribed force, hull, rise',grid=2,
        renderer='Blender 4.5.17 Cycles',camera='continuous, common-time pause',
        frame_cache_signature=stamp,flight_and_plan=code_hash(),plan=exposure(),
        timeline_sha256=sha256(ledger().encode('utf8')).hexdigest()))


def verify(video=None):
    table=ledger()
    check_rows(table)
    assert table==TABLE.read_text(encoding='utf8')
    if INFO.exists() or video:
        d=load(INFO)
        assert d['asset']==NAME and d['release']==TAG and d['plan']==exposure()
        assert d['flight_and_plan']==code_hash()
        assert (d['width'],d['height'],d['fps'],d['frames'])==(3840,2160,FPS,TOTAL)
        assert d['timeline_sha256']==sha256(table.encode('utf8')).hexdigest()
        if video:
            from .finish import validate
            assert video.stat().st_size==d['bytes'] and stream(video)==d['sha256']
            validate(video,frames=TOTAL)
    print('Verified force camera ledger',TOTAL,'frames')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--video',type=Path)
    ap.add_argument('--prepare',action='store_true')
    ap.add_argument('--sign',action='store_true')
    a=ap.parse_args()
    if a.prepare:prepare()
    if a.sign:sign()
    verify(a.video)
