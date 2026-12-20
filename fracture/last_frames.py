"""Read the two prescribed loads on one clock, with three grids and no invented frames."""
import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np

from design import BUSH
from . import reach
from .cinema import array
from .clearance import bounds
from .evidence import load
from .payload import pack,skin
from .ramp_guide import LABEL,NAMES,STOPS,tear
from .topology import geometry

HERE=Path(__file__).parent
ROOT=reach.ROOT/'grids'
EPOCH=81.0
UNITS=.01
SOURCES={2:(reach.ROOT,('beyondRise','beyond15')),
         3:(reach.ROOT/'fine',('throughG3','waitG3')),
         4:(reach.ROOT/'fourth',('throughG4','waitG4'))}
MARK='<script id="roll" type="application/json">'


def clock_tick(t):
    # An integer tick is 1e-6 ms, matching the time column in the evidence.
    return int(round((t-EPOCH)*1.e6))


def serialize(a,dtype,before=None):
    a=a.astype(dtype)
    if before is None:return pack(a)
    np.testing.assert_array_equal(array(before,dtype).reshape(a.shape),a)
    return before


def valid_source(case,folder):
    event=case['events']
    if not case['eligible']:
        return None
    assert case['check']['matched_to_last_batch'] and not event['numerically_censored']
    assert event['hold_ms'] in (12,60) and event['rate_N_ms']==200 and event['offset_mm']==0
    d=load(folder/'cases'/(case['case']+'.json'))
    assert d['case']==event['case']==case['case'] and d['inputs']
    assert d['status']==event['status'] and d['guard']['statistics']['failure_mask']==0
    assert d['delta_unit_mm']==UNITS
    return d


def clock_samples(case,d,m,part):
    event=case['events']
    side=tear(event)
    split=event['paths']['arm_span']
    witness=case['first_sustained']
    assert witness==reach.sustained(case['frames'])
    when=np.zeros(len(part),dtype=np.int32)
    for eid,k,*_ in d['losses']:when[eid-1]=k
    u=reach.coordinates(d)
    index={s:i for i,s in enumerate(d['snapshot_steps'])}
    displays=[]
    wall=(np.isclose(np.hypot(m.xyz[:,0]-75,m.xyz[:,2]),m.design['output'][1]/2+BUSH,
                     rtol=0,atol=1.e-6))
    moments=[]
    for f in case['frames']:
        step=f['step']
        stamp=clock_tick(f['time_ms'])
        assert stamp>=0 and (not moments or stamp>moments[-1]['clock'])
        assert step<=event['last_complete']['step'] and abs(step*d['dt_ms']-f['time_ms'])<=1.e-6
        q=index[step]
        displays.append(q)
        xyz=m.xyz+u[q]*UNITS
        active=(when==0)|(when>step)
        arm=np.unique(m.cells[active&(part<=1)])
        rod=np.unique(m.cells[active&(part==5)])
        bore=arm[wall[arm]]
        assert len(bore)>0 and len(rod)>0
        points=xyz[np.r_[bore,rod]]
        lo,hi=points.min(0),points.max(0)
        focus=((lo+hi)*.5).round(5).tolist()
        span=round(float(np.linalg.norm(hi-lo)),5)
        confirmed=bool(witness and step>=witness['step'])
        proof=f['plane'] if confirmed else None
        if confirmed:
            assert proof and proof['lower_mm']>0
            a,b=bounds(xyz[arm][:,[0,2]],xyz[rod][:,[0,2]],proof['unit_xz'])
            assert a+.0071<proof['plane_mm']<b-.0071 and b-a-.0142>=proof['lower_mm']
        dead=~active
        counts=np.bincount(part[dead],minlength=6).tolist()
        assert counts[5]==f['lost_pin_cells']
        moments.append(dict(clock=stamp,step=step,shoe_mm=f['shoe_mm'],force_N=f['force_N'],
                            fork_N=f['fork_four_batches_N'],lost=counts,focus=focus,span=span,
                            torn=bool(side and step>=side['step']),
                            split=bool(split and step>=split['step']),plane=proof))
    assert len(moments)>0
    return moments,when,u[displays]


def model(name,grid,rows,folder,prior=None):
    m,p,_=geometry(name,grid)
    table=[];raw=[];dead=set()
    for law,case in enumerate(rows):
        ev=case['events']
        assert name==case['name'] and ev['grid']==grid and ev['hold_ms']==(12,60)[law]
        d=valid_source(case,folder)
        rec=dict(case=case['case'],status=STOPS[ev['status']],law=law,frames=[],usable=d is not None)
        if d:
            frames,when,u=clock_samples(case,d,m,p)
            last=frames[-1]['step']
            dead.update(np.flatnonzero((when>0)&(when<=last)))
            rec.update(frames=frames,inputs=d['inputs'])
            before=prior['runs'][law] if prior else {}
            rec['when']=serialize(when,'<i4',before.get('when'))
            raw.append(u)
        else:raw.append(None)
        table.append(rec)
    ids,faces=skin(m,p,dead,wide=True)
    faces=faces[faces[:,5]>=-1]
    assert faces[:,4].max()>=len(p)-1 and faces[:,4:].min()>=-1
    assert np.all(faces[:,:4]>=0) and faces[:,:4].max()<len(ids)
    for law,u in enumerate(raw):
        if u is None:continue
        x=u[:,ids]
        diff=np.diff(x,axis=0,prepend=np.zeros_like(x[:1]))
        dtype='<i2' if np.abs(diff).max()<32767 else '<i4'
        before=prior['runs'][law] if prior else {}
        blob=serialize(diff.transpose(2,0,1),dtype,before.get('delta'))
        table[law].update(dtype=dtype,delta=blob)
    prior=prior or {}
    return dict(name=name,grid=grid,nodes=len(ids),cells=len(p),runs=table,
                base=serialize(m.xyz[ids],'<f4',prior.get('base')),
                faces=serialize(faces,'<i4',prior.get('faces')),part=serialize(p,'u1',prior.get('part')))


def build(levels,existing=None):
    result=[]
    for g in levels:
        folder,programs=SOURCES[g]
        all_cases=load(folder/'summary.json')
        active={(r['name'],r['law']):r for r in all_cases}
        assert len(active)==len(all_cases)
        for name in NAMES:
            entries=[active[name,law] for law in programs]
            prev=None if existing is None else existing['models'][len(result)]
            result.append(model(name,g,entries,folder,prev))
    return dict(levels=levels,spot=12050000,names=list(NAMES),labels=[LABEL[n] for n in NAMES],unit=UNITS,models=result)


def csv_data(doc):
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['case','grid','mode','step','ms_after_15kN','shoe_mm','foot_N','fork_mean_N',
                'lost_arm','lost_pad','lost_left','lost_right','lost_pivot','lost_output',
                'one_side_torn','arm_disconnected','certified_lower_mm','stop'])
    for x in doc['models']:
        for run in x['runs']:
            label=[run['case'],x['grid'],['rise','hold'][run['law']]]
            if not run['usable']:w.writerow([*label,*(['']*14),run['status']])
            for f in run['frames']:
                w.writerow([*label,f['step'],f"{f['clock']/1.e6:.6f}",f['shoe_mm'],f['force_N'],
                            f['fork_N'],*f['lost'],int(f['torn']),int(f['split']),
                            f['plane']['lower_mm'] if f['plane'] else '',run['status']])
    return out.getvalue()


def hold_snapshot(doc):
    """After-the-fact illustration. Select only data on or before the common 12.05 ms mark."""
    target=doc['spot']/1.e6
    report=[]
    for group in doc['models']:
        run=group['runs'][1]
        row=dict(case=run['case'],query_ms=target,grid=group['grid'],stop=run['status'],
                 status='no_valid_frame',step='',after_ms='',shoe_mm='',foot_N='',lost='',
                 certified_mm='',eight_batch_start_ms='',fork_1_N='',fork_2_N='',fork_4_N='',fork_8_N='')
        previous=[r for r in run['frames'] if r['clock']<=doc['spot']]
        if previous:
            f=previous[-1]
            root=SOURCES[group['grid']][0]
            csv_rows=np.loadtxt(root/'cases'/(run['case']+'.csv'),skiprows=1,delimiter=',')
            hit=int(np.searchsorted(csv_rows[:,0],f['step']))
            assert 8<=hit<len(csv_rows) and csv_rows[hit,0]==f['step']
            assert csv_rows[hit,-1]<=EPOCH+target and f['force_N']==15000
            assert abs(csv_rows[hit,-1]-EPOCH-f['clock']/1.e6)<=.00000051
            assert abs(csv_rows[hit,1]-f['shoe_mm'])<.0000051
            assert csv_rows[hit,7]==sum(f['lost'])
            last=f==run['frames'][-1]
            if not last:assert csv_rows[hit+1,-1]>EPOCH+target
            mean={f'fork_{n}_N':round(float(-np.mean(csv_rows[hit+1-n:hit+1,22])),4) for n in (1,2,4,8)}
            assert mean['fork_4_N']==f['fork_N']
            row.update(status='last_record' if last else 'in_range',step=f['step'],
                       after_ms=round(float(csv_rows[hit,-1]-EPOCH),9),shoe_mm=f['shoe_mm'],
                       foot_N=f['force_N'],lost=sum(f['lost']),
                       certified_mm=f['plane']['lower_mm'] if f['plane'] else '',
                       eight_batch_start_ms=round(float(csv_rows[hit-8,-1]-EPOCH),9),**mean)
        report.append(row)
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(report[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(report)
    return out.getvalue()


def content(doc):
    page=(HERE/'last_frames.html').read_text(encoding='utf8')
    code='\n'.join((HERE/path).read_text(encoding='utf8') for path in ('project.js','last_frames.js'))
    payload=json.dumps(doc,separators=(',',':'),allow_nan=False,ensure_ascii=False)
    assert '</script' not in code and '</script' not in payload
    assert MARK+'@@DATA@@</script>' in page
    return page.replace('@@DATA@@',payload).replace('@@CODE@@',code)


def verify(write=False):
    path=ROOT/'bench.html'
    if write:
        ROOT.mkdir(parents=True,exist_ok=True)
        old=None
    else:
        old=json.loads(path.read_text(encoding='utf8').split(MARK)[1].split('</script>',1)[0])
    levels=[g for g in SOURCES if (SOURCES[g][0]/'summary.json').is_file()]
    assert levels in ([2,3],[2,3,4])
    data=build(levels,old)
    for p,s in [(ROOT/'frames.csv',csv_data(data)),(ROOT/'hold.csv',hold_snapshot(data)),(path,content(data))]:
        if write:p.write_text(s,encoding='utf8',newline='\n')
        assert p.read_text(encoding='utf8')==s
    print('Matched meshes',levels,sum(len(r['frames']) for m in data['models'] for r in m['runs']),
          'whole-pin samples from files, offline viewer + CSV verified')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    verify(cli.parse_args().write)
