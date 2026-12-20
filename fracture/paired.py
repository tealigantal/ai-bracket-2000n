"""Compare two independently integrated force programs on the exact same post-15 kN clock."""
import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np

from .clearance import panels,bounds
from .evidence import load
from .force_ramp import RAMP
from .payload import pack
from .reach import ROOT,FOLDER,PROFILES,NAMES,LABEL,coordinates,tear,certificate
from .topology import geometry

HERE=Path(__file__).parent
PROGRAMS=('beyondRise','beyond15')
FORCE=15000
START=RAMP/2+FORCE/PROFILES['beyondRise'].rate
PAGE=ROOT/'pair.html'
TABLE=ROOT/'pair.csv'
TALLY=ROOT/'matched.csv'


def timed(rows):
    return rows[rows[:,25]<=START]


def compare(a,b):
    first,second=timed(a),timed(b)
    assert len(first)==len(second)>0
    assert len(a)>len(first) and len(b)>len(first)
    static=np.r_[0:21,23:26]
    np.testing.assert_array_equal(first[:,static],second[:,static])
    change=abs(first[:,21:23]-second[:,21:23]).max(axis=0)
    i=len(first)
    assert a[i,19]>FORCE and b[i,19]==FORCE and a[i,25]==b[i,25]
    return dict(same_batches=i,columns=len(static),to_ms=float(first[-1,25]),
                max_body_diff_N=round(float(change[0]),9),max_fork_diff_N=round(float(change[1]),9))


def shape(m,part):
    f=panels(m,part)
    ids,ix=np.unique(f[:,2:],return_inverse=True)
    assert not np.any(m.xyz[ids,1])
    faces=np.column_stack([f[:,:2],ix.reshape(-1,4)]).astype('<u2')
    assert np.array_equal(ids[faces[:,2:]],f[:,2:])
    return ids,dict(count=len(ids),faces=pack(faces),
        base=pack(m.xyz[ids][:,[0,2]].astype('<f4')))


def station(m,part,ids,record,source):
    path=source/(record['case']+'.json')
    d=load(path)
    law=PROFILES[d['profile']]
    assert law.grid==2 and law.rate==200 and law.offset==0 and law.travel_mm==300
    assert law.target(START)==FORCE and d['name']==record['name']
    assert record['eligible'] and record['check']['matched_to_last_batch']
    e=record['events']
    assert e['status']=='stroke' and not e['paths']['arm_span'] and not e['numerically_censored']
    first=record['first_sustained']
    assert first and first['time_ms']>tear(e)['time_ms']>START
    rows=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1)
    snapshots=dict(zip(d['snapshot_steps'],coordinates(d),strict=True))
    dead=np.zeros(len(part),'<i4')
    for cell,k,*_ in d['losses']:dead[cell-1]=k
    dt=d['dt_ms']
    batch=int(rows[0,0])
    moments=[]
    coords=[]
    for frame in record['frames']:
        step=frame['step']
        j=step//batch-1
        sim=step*dt
        assert rows[j,0]==step and j>=3 and sim>START
        assert abs(sim-rows[j,25])<1.e-8 and abs(frame['time_ms']-sim)<1.e-6
        assert abs(rows[j,1]-frame['shoe_mm'])<.00001
        assert abs(law.target(sim)-frame['force_N'])<.001
        fork=-float(rows[j-3:j+1,22].mean())
        assert abs(fork-frame['fork_four_batches_N'])<.0001
        u=snapshots[step]
        xyz=m.xyz+.01*u
        live=(dead==0)|(dead>step)
        sep=certificate(xyz,m.cells,part,live)
        assert sep==frame['plane']
        assert bool(sep)==(step>=first['step'])
        if sep:
            a,b=[xyz[m.cells[live&mask].ravel()][:,[0,2]] for mask in (part<=1,part==5)]
            lo,hi=bounds(a,b,sep['unit_xz'])
            assert lo+.0071<sep['plane_mm']<hi-.0071 and hi-lo-.0142>=sep['lower_mm']>0
        moments.append(dict(step=step,after_ms=round(sim-START,6),shoe_mm=frame['shoe_mm'],
                    foot_N=frame['force_N'],fork_N=frame['fork_four_batches_N'],
                    removed=int((~live).sum()),plane=sep))
        coords.append(u[ids][:,[0,2]])
    assert moments[-1]['step']==e['last_complete']['step']
    assert np.max(np.abs(coords))<2**31
    return rows,dict(key=d['case'],dt=dt,batch=batch,tear_ms=round(tear(e)['time_ms']-START,6),
                 release=first['step'],events=moments,death=pack(dead),
                 motion=pack(np.array(coords,dtype='<i4')))


def write_table(rows):
    s=io.StringIO()
    wr=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    wr.writeheader()
    wr.writerows(rows)
    return s.getvalue()


def build(folder=FOLDER):
    results={v['case']:v for v in load(folder.parent/'summary.json')}
    mesh=[]
    stations=[]
    proof=[]
    for name in NAMES:
        m,p,_=geometry(name,2)
        ids,view=shape(m,p)
        mesh.append(view)
        trials=[station(m,p,ids,results[name+'-'+k],folder) for k in PROGRAMS]
        proof.append(dict(name=name,**compare(trials[0][0],trials[1][0])))
        stations.extend(v for _,v in trials)
    stations=stations[::2]+stations[1::2]
    assert len(set((v['batch'],v['dt']) for v in stations))==1
    dt=stations[0]['dt']
    batch=stations[0]['batch']
    start=max(v['events'][0]['step'] for v in stations)
    stop=max(v['events'][-1]['step'] for v in stations)
    last_all=min(v['events'][-1]['step'] for v in stations)
    timeline=list(range(start,stop+1,batch))
    assert start<=min(v['release'] for v in stations)<=last_all
    assert all(start*dt-START>r['tear_ms'] for r in stations)
    assert max(v['release'] for v in stations)<=stop
    records=[]
    for v in stations:
        frames=[a for a in v['events'] if a['step']>=start]
        offset=len(v['events'])-len(frames)
        v['offset']=offset
        assert [r['step'] for r in frames]==timeline[:len(frames)]
        for i,t in enumerate(timeline):
            x=frames[min(i,len(frames)-1)]
            records.append(dict(case=v['key'],clock_step=t,clock_ms=round(t*dt-START,6),
                stopped=int(t>x['step']),shown_step=x['step'],shown_ms=x['after_ms'],
                foot_N=x['foot_N'],fork_N=x['fork_N'],shoe_mm=x['shoe_mm'],removed=x['removed'],
                separation_confirmed=int(bool(x['plane'])),lower_mm=x['plane']['lower_mm'] if x['plane'] else ''))
    obj=dict(names=[LABEL[n] for n in NAMES],timeline=timeline,allThrough=last_all,
             times=[round(t*dt-START,6) for t in timeline],proof=proof,shapes=mesh,runs=stations)
    return obj,write_table(records),write_table(proof)


def content(obj):
    page=(HERE/'paired.html').read_text(encoding='utf8')
    script=(HERE/'paired.js').read_text(encoding='utf8')
    packed=json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False)
    assert '</script' not in packed and '</script' not in script
    return page.replace('@@DATA@@',packed).replace('@@JS@@',script)


def verify(write=False):
    data,records,proof=build()
    for path,s in [(TABLE,records),(TALLY,proof),(PAGE,content(data))]:
        if write:path.write_text(s,encoding='utf8',newline='\n')
        assert path.read_text(encoding='utf8')==s
    print('Verified',len(data['timeline']),'post-15 kN observations in',len(data['runs']),'histories')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    verify(cli.parse_args().write)
