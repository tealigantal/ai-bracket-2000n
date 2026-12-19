"""Whole-output separation on guarded central extensions, independent of individual gaps."""
import numpy as np

from .cinema import array
from .clearance import summarize,bounds
from .evidence import load,dump,RESULT
from .topology import geometry

ROOT=RESULT/'hull'
EXTRA=ROOT/'extended'


def one(name,root=ROOT):
    extra=root/'extended'
    key=name+'-centre-main'
    q=load(root/'snapshots'/(key+'.json'))
    assert q['extension'] and q['case']==key and q['unit_mm']==.01
    d=load(extra/'cases'/(key+'.json'))
    assert d['config']['sliding']==6 and d['config']['grid']==2 and d['config']['offset']==0
    m,p,_=geometry(name,2)
    t=np.array(q['steps'])
    diff=array(q['delta_xyz_gzip'],q['dtype']).reshape(-1,len(m.xyz),3)
    u=np.zeros((len(t),len(m.xyz),2),np.int32)
    u[1:]=np.cumsum(diff[:,:,[0,2]],axis=0)
    report,data=summarize(name,t,u,target=extra)
    dead=array(data['dead'],'<i4')
    for i,(step,_,_,_,_,sep) in enumerate(data['frames']):
        if not sep:continue
        good=(dead==0)|(dead>step)
        xyz=m.xyz[:,[0,2]]+u[i]*.01
        arm=xyz[m.cells[good&(p<=1)].ravel()]
        output=xyz[m.cells[good&(p==5)].ravel()]
        a,b=bounds(arm,output,sep['unit_xz'])
        assert a+.0071<sep['plane_mm']<b-.0071
        assert b-a-.0142>=sep['lower_mm']>0
    return report


def records(root=ROOT):
    extra=root/'extended'
    last={r['case']:r for r in load(extra/'terminal.json')}
    rows=[]
    for entry in load(extra/'summary.json'):
        if not entry['case'].endswith('-centre-main'):continue
        row=one(entry['name'],root)
        final=last[entry['case']]
        cert=row['certificates']
        if final['certificate'] is not None:
            assert cert[-1]==dict(step=final['step'],head_mm=final['snapshot_mm'],**final['certificate'])
        else:assert not cert or cert[-1]['step']<final['step']
        rows.append(row)
    return rows


def save():
    dump(EXTRA/'separation.json',records())


def verify():
    rows=records()
    assert load(EXTRA/'separation.json')==rows
    print('Verified whole-pin separation against',sum(1+r['n_frames'] for r in rows),'guarded snapshots')


if __name__=='__main__':
    save()
    verify()
