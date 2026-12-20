"""An offline video monitor. Bind every number to a published frame or event."""
import argparse
import csv
import json
from pathlib import Path

from .catalogue import data as bills
from .columns import make
from . import instruments
from .evidence import load
from .ramp_guide import LABEL
from .study import (FOLDER,INFO,OUT,ASSET,SMALL,SECTIONS,START,FPS,FILE,NAMES,
                    FRAMES,force_result,section_assets)

HERE=Path(__file__).parent
PAGE=FOLDER/'pedal-study.html'
SOURCE='https://github.com/tealigantal/ai-bracket-2000n/blob/main/results/fracture/'


def physical(assets=INFO):
    # A standalone cut must have the same frame offset as its chapter.
    files=[]
    def add(key,name,first,last,w,size,sha):
        assert 0<=first<last<=FRAMES and size>0 and len(sha)==64
        files.append(dict(id=key,file=name,first=first,last=last,width=w,bytes=size,sha256=sha))
    if assets.exists():
        for a in reversed(load(assets)['assets']):
            add('full' if a['width']==3840 else 'compact',a['file'],0,FRAMES,a['width'],a['bytes'],a['sha256'])
        assert [q['file'] for q in files]==[SMALL,ASSET]
    preview=load(FOLDER/'panels.json')
    add('preview','panels.mp4',START['design']*FPS,START['compare']*FPS,1920,preview['bytes'],preview['sha256'])
    for key,src in [('force','prescribed'),('compare','synchronized'),('transfer','transfer')]:
        path=FOLDER/(src+'.json')
        if not path.exists():continue
        q=load(path)
        assert q['asset']==section_assets()[key] and q['fps']==FPS
        assert q['frames']==next(d for k,_,d,_ in SECTIONS if k==key)*FPS
        add(key,q['asset'],START[key]*FPS,START[key]*FPS+q['frames'],q['width'],q['bytes'],q['sha256'])
    return files


def rows(path):
    return list(csv.DictReader(path.read_text(encoding='utf8').splitlines()))


def frames():
    index=rows(FILE)
    items=bills()
    result=force_result()
    basis=make(('stroke',))
    mesh=basis['runs']['stroke']['deepseek']
    pin=[{eid for part,_,layers in grid['columns'] if part==5 for eid,*_ in layers}
         for grid in basis['mesh']['deepseek']]
    force=rows(FOLDER/'prescribed.csv')
    common=rows(FOLDER/'synchronized.csv')
    strips=instruments.ligament(basis,NAMES)
    transfer=rows(FOLDER/'transfer.csv')
    parts=[]
    for j,r in enumerate(index):
        key=r['section']
        i=int(r['section_frame'])
        assert int(r['frame_zero_based'])==j==START[key]*FPS+i
        if key=='force':
            v=force[i]
            d=[float(v['sim_ms']),int(v['frozen_comparison']),v['focus'],
               [[float(v[n+'_applied_N'])/1.e3,float(v[n+'_shoe_mm']),v[n+'_state'],int(v[n+'_finished']),
                 float(v[n+'_ms'])] for n in NAMES]]
        elif key=='design':
            d=[[b['points'],b['grams']/1000,b['readings'][2]['shoe_mm'],b['design']['pivot'],
                b['design']['output'],b['design']['cheeks'][1]] for b in items]
        elif key=='hold':
            d=[int(r['force_N'])/1000,float(r['hold_ms']),
               [[float(r[n+'_kN']),float(r[n+'_mm']),r[n+'_state'],int(r[n+'_finished']),
                 float(r[n+'_sample']),float(r[n+'_ms'])] for n in NAMES]]
        elif key=='compare':
            v=common[i]
            assert r['head_mm']==v['head_mm']
            d=[float(v['head_mm']),[instruments.section(v,n,strips[n]) for n in NAMES]]
        elif key=='transfer':
            v=transfer[i]
            assert r['head_mm']==v['head_mm']
            d=[float(v['head_mm']),float(v['foot_N'])/1.e3,float(v['fork_N'])/1.e3,
               int(v['removed']),v['state'],float(v['simulation_ms']),
               int(v['certificate_step']) if v['certificate_step'] else None,
               float(v['gap_lower_mm_at_certificate']) if v['gap_lower_mm_at_certificate'] else None]
        elif key=='mesh':
            h=float(r['head_mm'])
            rec=[]
            for g,item in enumerate(mesh,1):
                size=sum(e[1]<=h for e in item['events'])
                assert size==int(r['G'+str(g)+'_removed'])
                state='no_loss'
                if size:
                    gone={e[0] for e in item['events'] if e[1]<=h}
                    state='pin_loss' if gone<=pin[g-1] else 'local_loss'
                if item['cut'] is not None and h>=item['cut']:state='one_side_open'
                rec.append([size,state])
            d=[h,rec]
        else:
            assert key=='limits'
            d=[x/1000 for x in result]
        parts.append(d)
    assert len(parts)==FRAMES
    assert parts[408][1]==1 and parts[408][2]=='kimi'
    assert parts[75*FPS][1]==7.1 and parts[75*FPS][2][2][2]=='loss'
    assert [parts[i][1][1][3].bit_count() for i in (2141,2142,2143)]==[8,10,12]
    assert 4095^parts[2142][1][1][3]==(1<<2)+(1<<11)
    assert parts[96*FPS+495][4]=='separation_certified'
    return parts


def payload(preview=False):
    sources=dict(mesh='hull/columns.html',hold='ramp/hold_windows.csv',limits='ramp/events.csv')
    chapters=[dict(id=k,title=label,first=START[k]*FPS,last=(START[k]+d)*FPS,
                   link=SOURCE+(sources[k] if k in sources else 'film/'+link))
              for k,label,d,link in SECTIONS]
    files=physical()
    if INFO.exists():assert len(files)==6
    assert len({f['bytes'] for f in files})==len(files)
    return dict(fps=FPS,frames=frames(),chapters=chapters,files=files,channels=instruments.extract()[0],
                names=[LABEL[n] for n in NAMES],keys=list(NAMES))


def page(preview=False):
    blob=json.dumps(payload(preview),ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert '<' not in blob
    text=(HERE/'watch.html').read_text(encoding='utf8')
    script='\n'.join((HERE/name).read_text(encoding='utf8') for name in ['watch_charts.js','watch.js'])
    return text.replace('__JSON__',blob).replace('__MONITOR__',script)


def verify():
    assert PAGE.read_text(encoding='utf8')==page()
    assert instruments.FILE.read_text(encoding='utf8')==instruments.extract()[1]
    print('Checked data monitor and source references on all',FRAMES,'frames')


def write(preview=False):
    target=OUT/'monitor-preview.html' if preview else PAGE
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(page(preview),encoding='utf8',newline='\n')
    if not preview:
        instruments.FILE.write_text(instruments.extract()[1],encoding='utf8',newline='\n')
        (OUT/PAGE.name).write_bytes(PAGE.read_bytes())
    print('Wrote',target.name,target.stat().st_size)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    options=cli.add_mutually_exclusive_group()
    options.add_argument('--write',action='store_true')
    options.add_argument('--preview',action='store_true')
    args=cli.parse_args()
    if args.preview:write(True)
    else:
        if args.write:write()
        verify()
