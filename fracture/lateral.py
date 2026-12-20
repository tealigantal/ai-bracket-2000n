"""Two synchronized copies of one assembly, central load versus y = +35 mm."""
import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np

from . import hull,spacing
from .cinema import array
from .clearance import history
from .evidence import dump,load
from .guarded import ROOT
from .payload import pack,skin
from .series import Config,travel
from .surface_screen import compact
from .topology import geometry
from .tracking import NAMES

HERE=Path(__file__).parent
DIR=ROOT/'lateral'
FILE=DIR/'paired.html'
ROWS=DIR/'measurements.csv'
PROOF=DIR/'spacing.json'


def trace(document):
    cfg=Config(**document['config'])
    diag=np.asarray(document['diagnostics'])
    assert document['diagnostic_columns'][15:]==['min_face_cos','axial_mm','x_mm','y_mm']
    time=diag[:,0]*document['dt_ms']
    distance=travel(time,cfg)
    angle=np.degrees(np.arccos(np.clip(diag[:,15],-1,1)))
    assert np.all(np.diff(distance)>0) and distance[-1]>=160
    # Only include complete diagnostics within the original travel limit.
    good=distance<=160.
    a=np.column_stack((distance,time,diag[:,17],diag[:,18],diag[:,1],angle,diag[:,6],diag[:,7],diag[:,0]))
    assert good.sum()>300 and a[good][-1,0]>159
    return a[good]


def make_model(n,offset,report,measure,proof):
    key=n+('-right-main' if offset else '-centre-main')
    src=ROOT/'cases'/(key+'.json')
    document=load(src)
    cfg=Config(**document['config'])
    assert cfg==Config(name=n,grid=2,offset=offset,sliding=6)
    assert not document['guard']['statistics']['failure_mask']
    ref=report[key]
    assert ref['status']=='travel_limit' and ref['end_head_mm']==160.
    assert ref['onset'] and ref['paths']['arm_span'] is None and ref['paths']['shoe_free'] is None
    packet=load((DIR if offset else ROOT/'snapshots')/(key+'.json'))
    assert packet['case']==key and packet['unit_mm']==.01
    m,parts,_=geometry(n,2)
    steps=np.asarray(packet['steps'],dtype=int)
    assert int(steps[0])==0 and np.min(np.diff(steps))>0
    pos=array(packet['delta_xyz_gzip'],packet['dtype']).reshape(len(steps)-1,len(m.xyz),3)
    # The central packet can include a 300 mm extension. Never show it here.
    ends=np.flatnonzero(steps==document['diagnostics'][-1][0])
    assert ends.size==1
    k=int(ends[0])
    pos=pos[:k]
    steps=steps[:k+1]
    delta=np.cumsum(pos,axis=0)
    assert np.max(np.abs(pos.astype('i8')))<32767
    if offset:
        assert not ref['cut_count'] and not packet['extension']
        proof.append(spacing.prove(packet,document,offset=offset))
        assert proof[-1]['positive_both']==len(steps)
    else:
        assert ref['paths']['negative_z'] is not None
    assert not delta[:,np.r_[m.bounds['left'],m.bounds['right']]-1].any()
    assert not delta[:,np.array(m.bounds['fork'])-1,2].any()
    known={int(a[0]):a for a in document['diagnostics']}
    diag=np.asarray([known[k] for k in steps[1:]])
    patch=m.weights(offset)
    point=np.array(list(patch))-1
    values=delta[:,point].transpose(0,2,1)@np.array(list(patch.values()))*.01
    np.testing.assert_allclose(values,diag[:,[17,18,1]],atol=.00501,rtol=0)
    patchfaces=np.asarray([np.array(face)-1 for face in m.face if all(i in patch for i in face)])
    x=m.xyz[patchfaces]+delta[:,patchfaces]*.01
    normals=np.cross(x[:,:,2]-x[:,:,0],x[:,:,3]-x[:,:,1])
    cosines=np.min(normals[:,:,2]/np.linalg.norm(normals,axis=2),axis=1)
    # Recompute the most tilted patch face from rounded nodes, independently
    # of the angles used in the display. No angle estimates for missing steps.
    tilt=np.degrees(np.arccos(np.clip(cosines,-1,1)))
    truth=np.degrees(np.arccos(np.clip(diag[:,15],-1,1)))
    print(key,len(steps),'snapshots, angular discrepancy',np.max(np.abs(tilt-truth)))
    np.testing.assert_allclose(tilt,truth,rtol=0,atol=.60)
    de=np.zeros(len(parts),dtype='<i4')
    for eid,s,*_ in document['deleted']:de[eid-1]=s
    nodes,faces=skin(m,parts,set(np.flatnonzero(de)))
    faces=faces[faces[:,5]>=-1]
    assert len(nodes)<32767 and len(parts)==8424
    top=np.flatnonzero(np.isin(nodes[faces[:,:4]],point).all(1))
    assert len(top)==len(patchfaces)
    assert not de[faces[top,4]].any() and np.all(faces[top,5]==-1)
    # Gold is a surface label. It has no fictitious solver elements.
    assert {tuple(sorted(x))for x in nodes[faces[top,:4]]}=={tuple(sorted(x))for x in patchfaces}
    fs=history(np.loadtxt(src.with_suffix('.csv'),delimiter=',',skiprows=1))
    assert all(len(u)==1600 for u in fs)
    path=trace(document)
    samples=np.round(path[:,:6],6).tolist()
    for h,t,dx,dy,dz,angle,w,d,step in path:
        measure.writerow([key,int(step),*[f'{a:.7f}' for a in (t,h,dx,dy,dz,angle)],int(w),int(d)])
    h=travel(steps*document['dt_ms'],cfg)
    assert h[-1]>=160>h[-2]
    dead=np.sort(de[de>0])
    lost=np.searchsorted(dead,steps,side='right')
    np.testing.assert_array_equal(lost[1:],diag[:,7])
    frames=[[int(s),round(float(v),8),int(z)]for s,v,z in zip(steps,h,lost,strict=True)]
    return dict(x=pack(m.xyz[nodes].astype('<f4')),parts=pack(parts.astype('u1')),faces=pack(faces.astype('<i2')),
                dead=pack(de),dx=pack(pos[:,nodes].astype('<i2')),frames=frames,patch=top.tolist(),samples=samples,
                foot=np.rint(fs[0]).astype(int).tolist(),fork=np.rint(fs[1]).astype(int).tolist(),
                onset=ref['onset']['trigger_head_mm'],origin=ref['onset']['part'],
                cut=ref['paths']['negative_z']['trigger_head_mm'] if not offset else None,
                loss=ref['first_loss']['trigger_head_mm'] if not offset else None,
                vertices=len(nodes),cells=len(parts),name=n,offset=offset)


def generate():
    DIR.mkdir(exist_ok=True)
    for n in NAMES:
        key=n+'-right-main'
        packet=compact(key,hull)
        path=DIR/(key+'.json')
        if path.exists():
            existing=load(path)
            assert existing.keys()==packet.keys()
            for k,v in existing.items():
                if k=='delta_xyz_gzip':np.testing.assert_array_equal(array(v,'u1'),array(packet[k],'u1'))
                else:assert v==packet[k]
        else:dump(path,packet)


def build():
    report={r['case']:r for r in load(ROOT/'summary.json')}
    buffer=io.StringIO()
    measure=csv.writer(buffer,lineterminator='\n')
    measure.writerow(['case','step','sim_ms','head_mm','dx_mm','dy_mm','shoe_mm','max_patch_tilt_deg',
                      'damage_onset_count','removed'])
    proof=[]
    data={n:[make_model(n,offset,report,measure,proof) for offset in (0,35)] for n in NAMES}
    return data,buffer.getvalue(),proof


def template():
    doc=(HERE/'lateral.html').read_text(encoding='utf8')
    return doc.replace('/*PAINT*/',(HERE/'project.js').read_text(encoding='utf8')).replace(
        '/*UI*/',(HERE/'lateral.js').read_text(encoding='utf8'))


def check_camera(data):
    frames=list(csv.DictReader((DIR/'camera.csv').read_text(encoding='utf8').splitlines()))
    assert (DIR/'paired.mp4').is_file() and len(frames)==768

    def ease(v):
        t=min(1.,max(0.,v))
        return t*t*(3.-2.*t)

    removed={}
    for i,row in enumerate(frames):
        station,f=divmod(i,192)
        assert int(row['frame'])==i and row['name']==NAMES[station]
        h=float(row['head_mm'])
        assert 0<=h<=160 and abs(h-160*ease((f-12)/134))<.050001
        assert abs(float(row['yaw_deg'])-90-47*ease((f-6)/175))<.000001
        assert abs(float(row['pitch_deg'])-11*ease((f-6)/175))<.000001
        for key,q in zip(['centre','right'],data[row['name']],strict=True):
            idx=int(round(10*h))
            for label,field in [('_N','foot'),('_fork_N','fork')]:
                assert int(row[key+label])==(q[field][idx-1] if idx else 0)
            at=next((s for s in reversed(q['samples']) if float(s[0])<=h),[0.]*6)
            assert float(row['sample_head_mm'])==at[0]
            assert float(row[key+'_deg'])==at[5] and float(row[key+'_y_mm'])==at[3]
            # Loss on these central traces first occurs after constant speed.
            # In this range, travel and solver time have an affine relationship.
            raw=load(ROOT/'cases'/(row['name']+'-'+key+'-main.json')) if f==0 else None
            if raw is not None:
                settings=Config(**raw['config'])
                start=float(travel(settings.ramp,settings))
                removed[key]=[float(travel(step*raw['dt_ms'],settings)) for _,step,*_ in raw['deleted']]
                assert all(h0>start for h0 in removed[key])
            assert int(row[key+'_exits'])==sum(x<=h for x in removed[key])
    print('Verified 768 paired views against the two separate solver histories')


def verify():
    data,table,proof=build()
    assert table==ROWS.read_text(encoding='utf8') and proof==load(PROOF)
    text=FILE.read_text(encoding='utf8')
    first,end=template().split('/*DATA*/')
    assert text.startswith(first) and text.endswith(end)
    doc=json.loads(text[len(first):-len(end)])
    assert list(doc)==list(NAMES)
    for n in doc:
        for actual,expected in zip(doc[n],data[n],strict=True):
            for field in ['x','parts','faces','dead','dx']:
                np.testing.assert_array_equal(array(actual.pop(field),'u1'),array(expected.pop(field),'u1'))
            assert actual==expected
    if (DIR/'paired.mp4').exists() or (DIR/'camera.csv').exists():check_camera(doc)
    print('Checked both load patches, tilt and three-axis displacements for four guarded trials')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--snapshots',action='store_true')
    args=cli.parse_args()
    if args.snapshots or args.write:generate()
    if args.snapshots:
        _,_,proof=build()
        for row in proof:print(row['case'],row['positive_both'],row['snapshots'])
    else:
        if args.write:
            data,table,proof=build()
            ROWS.write_text(table,encoding='utf8',newline='\n')
            dump(PROOF,proof)
            blob=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))
            assert '<' not in blob
            FILE.write_text(template().replace('/*DATA*/',blob),encoding='utf8',newline='\n')
        verify()
