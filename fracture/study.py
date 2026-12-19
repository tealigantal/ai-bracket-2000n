"""Frame and data ledger for the seven-part research replay.

Positions and applied loads are independent controls. Only synchronize displays
inside the same test. A section change never continues a different solution.
"""
import argparse
from bisect import bisect_right
import csv
from hashlib import sha256
import io
from pathlib import Path

import numpy as np

from .catalogue_render import OUT,NAMES
from .evidence import RESULT,load
from .film import TAG,stream
from .plateau import build
from .ramp_guide import tear

FOLDER=RESULT/'film'
FPS=24
FILE=FOLDER/'study.csv'
INFO=FOLDER/'study.json'
ASSET='pedal-study-4k.mp4'
SMALL='pedal-study-1080p.mp4'
SECTIONS=[
    ('force','同一脚力，不同破坏状态',42,'prescribed.csv'),
    ('design','四份原稿与三档位移',16,'designs.json'),
    ('hold','停在 14 和 15 kN，再看推杆反力',22,''),
    ('compare','相同压头行程下的四套踏板',16,'synchronized.csv'),
    ('transfer','踏板臂仍连着，力能传过去吗',28,'transfer.csv'),
    ('mesh','换网格，最先坏的零件变了',18,''),
    ('limits','哪里断了，哪里还连着',8,'')]
START=dict(zip([a[0] for a in SECTIONS],np.cumsum([0]+[a[2] for a in SECTIONS[:-1]]).tolist()))
SECONDS=sum(a[2] for a in SECTIONS)
FRAMES=SECONDS*FPS
assert list(START.values())==[0,42,58,80,96,124,142] and FRAMES==3600


def force_result():
    r={v['name']:v for v in load(RESULT/'ramp'/'summary.json') if v['profile']=='rise'}
    assert all(not r[n]['numerically_censored'] and r[n]['grid']==2 and
               r[n]['offset_mm']==0 and r[n]['rate_N_ms']==200 for n in NAMES)
    assert all(tear(r[n]) and not (r[n]['paths']['arm_span'] or r[n]['paths']['shoe_free'])
               for n in NAMES)
    return [tear(r[n])['force_N'] for n in NAMES]


def smooth(t):
    z=min(1.,max(0.,t))
    return z*z*(3-2*z)


def row_at(trace,t):
    at=min(t,trace['stop'])
    x,z=zip(*trace['samples'])
    mm=float(np.interp(at,x,z))
    k=bisect_right(trace['fork'],[at,float('inf')])-1
    assert k>=0
    sample,f=trace['fork'][k]
    assert sample<=at
    stage='no_onset'
    for key in ['damage','loss','tear','split']:
        if trace[key] is not None and trace[key]<=at:stage=key
    return dict(ms=round(at,7),mm=round(mm,5),sample=round(sample,8),kN=round(f,5),
                state=stage,finished=int(trace['stop']<=t))


def holds():
    a=build()['levels']
    out=[]
    for i in range(22*FPS):
        t=i/FPS
        # Different independent replicas. No interpolation between the load levels.
        if t<7.5:
            n=14000
            x=60.*smooth((t-.66)/5.04)
        else:
            n=15000
            x=float(np.interp(t,[7.5,8.25,10.50,13.25,14.60,15.75,18.55,20.,22.],
                                 [0,0,3.3,5.5,5.5,7.1,7.1,10.05,10.05]))
        row=dict(force_N=n,hold_ms=round(x,7))
        for key in NAMES:
            trace=a[n][key]
            assert not trace['cut'] and not trace['split']
            state=row_at(trace,x)
            row.update({key+'_'+k:v for k,v in state.items()})
        out.append(row)
    assert all(out[7*FPS][n+'_state']=='damage' for n in NAMES)
    assert [out[17*FPS][n+'_state'] for n in NAMES]==['tear','tear','loss','tear']
    assert all(out[-1][n+'_state']=='tear' and out[-1][n+'_finished'] for n in NAMES)
    return out


def mesh_mm(i):
    # Compared against every value displayed by columns_capture.cjs.
    knots=[(0,0),(1,0),(4.85,74.79),(7.35,82),(8.69,88.9),(10.55,94),(13.44,94),(16.05,160),(18,160)]
    t=i/FPS
    j=next(j for j,(k,_) in enumerate(knots) if k>t)
    a,p=knots[j-1];b,q=knots[j]
    val=p+(q-p)*(t-a)/(b-a)
    return float(f'{val:.3f}')


def ledger():
    from .columns import make
    grid=make(('stroke',))['runs']['stroke']['deepseek']
    traces=holds()
    out=io.StringIO()
    header=['frame_zero_based','seconds','section','section_frame','source','head_mm',
            'G1_removed','G2_removed','G3_removed',*traces[0].keys()]
    writer=csv.DictWriter(out,fieldnames=header,lineterminator='\n')
    writer.writeheader()
    count=0
    for slug,title,seconds,link in SECTIONS:
        if link.endswith('.csv'):
            refs=list(csv.DictReader((FOLDER/link).read_text(encoding='utf8').splitlines()))
            assert len(refs)==seconds*FPS
        for i in range(seconds*FPS):
            assert count==START[slug]*FPS+i
            d=dict(frame_zero_based=count,seconds=round(count/FPS,6),section=slug,section_frame=i,source=link)
            if link.endswith('.csv'):
                assert int(refs[i]['frame_zero_based'])==i
                if 'head_mm' in refs[i]:d['head_mm']=refs[i]['head_mm']
            if slug=='hold':
                d.update(traces[i]);d['source']='ramp/hold.html'
            if slug=='mesh':
                h=mesh_mm(i);d['head_mm']=h;d['source']='hull/columns.html'
                nums=[sum(1 for e in r['events'] if e[1]<=h) for r in grid]
                d.update({'G'+str(k+1)+'_removed':v for k,v in enumerate(nums)})
                if h==94:assert nums==[8,12,0]
                if h==160:assert nums==[16,16,0]
            if slug=='limits':d['source']='ramp/events.csv'
            writer.writerow(d)
            count+=1
    assert count==FRAMES
    return out.getvalue()


def chapter_file():
    lines=[';FFMETADATA1','title=四家 AI 的刹车踏板能踩断吗？']
    for key,label,seconds,_ in SECTIONS:
        offset=START[key]
        lines.extend(['[CHAPTER]','TIMEBASE=1/1000','START='+str(1000*offset),
                      'END='+str(1000*(offset+seconds)),'title='+label])
    return '\n'.join(lines)+'\n'


def check_ledgers():
    text=ledger()
    assert FILE.read_text(encoding='utf8')==text
    force_result()
    return sha256(text.encode()).hexdigest()


def section_assets():
    return dict(force='pedal-force-4k.mp4',design='design-4k.mp4',hold='hold-4k.mp4',
                compare='pedal-sync-4k.mp4',transfer='pedal-transfer-4k.mp4',
                mesh='mesh-4k.mp4',limits='limits-4k.mp4')


def verify(video=None):
    text_hash=check_ledgers()
    preview=FOLDER/'panels.mp4'
    if preview.is_file() or preview.with_suffix('.json').is_file():
        d=load(preview.with_suffix('.json'))
        assert d['file']==preview.name and d['bytes']==preview.stat().st_size
        assert d['timeline_sha256']==text_hash and d['sha256']==stream(preview)
        assert (d['first'],d['stop'],d['frames'])==(START['design']*FPS,START['compare']*FPS,38*FPS)
        assert (d['width'],d['height'],d['fps'])==(1920,1080,FPS)
    if INFO.exists() or video:
        item=load(INFO)
        assert item['release']==TAG and item['frames']==FRAMES and item['fps']==FPS and item['seconds']==SECONDS
        assert item['timeline_sha256']==text_hash
        assert len(item['chapters'])==len(SECTIONS)
        for j,(key,title,seconds,_) in enumerate(SECTIONS):
            d=item['chapters'][j]
            assert (d['name'],d['first'],d['frames'],d['title'])==(key,START[key]*FPS,seconds*FPS,title)
            assert d['source']==section_assets()[key] and len(d['source_sha256'])==64
            assert len(d['decoded_frames_sha256'])==64
            if key in ('force','compare','transfer'):
                ref={'force':'prescribed','compare':'synchronized','transfer':'transfer'}[key]
                q=load(FOLDER/(ref+'.json'))
                assert q['sha256']==d['source_sha256'] and q['asset']==d['source']
        assert item['assets'][0]['file']==ASSET and item['assets'][1]['file']==SMALL
        assert [(q['width'],q['height']) for q in item['assets']]==[(3840,2160),(1920,1080)]
        assert item['chapters_text_sha256']==sha256(chapter_file().encode()).hexdigest()
        if video is not None:
            from .study_finish import probe
            file=next(r for r in item['assets'] if r['file']==video.name)
            assert file['bytes']==video.stat().st_size and stream(video)==file['sha256']
            probe(video,file['width'])
    print('Recomputed seven sections,',FRAMES,'frame references and all hold readings')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--video',type=Path)
    opt=ap.parse_args()
    if opt.write:FILE.write_text(ledger(),encoding='utf8',newline='\n')
    verify(opt.video)
