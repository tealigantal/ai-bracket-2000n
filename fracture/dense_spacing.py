"""Resolve ambiguous clearances using additional digits from the same solver saves."""
import argparse
import numpy as np

from . import dense,hull
from .cinema import array
from .evidence import dump,load
from .payload import pack
from .spacing import separation,UNCERTAINTY
from .topology import geometry
from .tracking import NAMES

ROOT=dense.RELEASE
OUT=ROOT/'spacing.json'
FINE=.0001
ROUNDING=.00018


def residual(raw,coarse):
    # raw is the original single-precision solver displacement, in mm.
    u=np.asarray(raw,dtype=np.float64)
    assert u.shape==coarse.shape and np.isfinite(u).all()
    assert np.array_equal(np.rint(100*u),coarse)
    extra=np.rint(u*10000).astype(np.int64)-100*coarse
    assert np.abs(extra).max()<=50
    assert np.abs(u-FINE*(100*coarse+extra)).max()<FINE/2+1.e-10
    return extra.astype('i1')


def trial(name,prior):
    key=name+'-centre-main'
    file=key+'.json'
    data=load(ROOT/'snapshots'/file)
    case=load(ROOT/'cases'/file)
    ref=load(hull.RELEASE/'cases'/file)
    assert data['case']==case['case']==ref['case']==key
    assert case['config']['sliding']==5 and ref['config']['sliding']==6
    assert dict(case['config'],sliding=6)==ref['config']
    assert case['status']=='travel_limit' and not data['extension'] and data['unit_mm']==.01
    steps=data['steps']
    assert steps[0]==0 and np.all(np.diff(steps)>0)
    m,part,_=geometry(name,2)
    rough=array(data['delta_xyz_gzip'],data['dtype']).reshape(len(steps)-1,len(m.xyz),3).cumsum(0,dtype=np.int64)
    if prior is None:
        with np.load(dense.WORK/(key+'-frames.npz'),allow_pickle=False) as source:
            assert source['digest'].item()==case['inputs'] and source['steps'].tolist()==steps[1:]
            raw=source['u']
            assert raw.shape==rough.shape and np.array_equal(np.rint(raw.astype(float)*100),rough)
    dead=np.zeros(len(m.cells),int)
    for lab,t,*_ in case['deleted']:dead[lab-1]=t
    diag={int(r[0]):r for r in case['diagnostics']}
    corrections={}
    rows=[]
    weights=m.weights(0)
    patch=np.array(list(weights))-1
    anchored=np.r_[m.bounds['left'],m.bounds['right']]-1
    fork=np.array(m.bounds['fork'])-1
    for i,t in enumerate(steps):
        active=(dead==0)|(dead>t)
        def bounds(pos,margin):
            a=pos[m.cells[active&(part<=1)]]
            return [separation(a,pos[m.cells[active&(part==p)]],margin) for p in (4,5)]
        pair=bounds(m.xyz+.01*rough[i-1] if i else m.xyz,UNCERTAINTY)
        final=pair
        if min(pair)<=0:
            assert i>0
            block=rough[i-1]
            if prior is None:
                delta=residual(raw[i-1],block)
                packed=pack(delta)
            else:
                packed=prior['residual_i8_gzip'][str(t)]
                delta=array(packed,'i1').reshape(block.shape)
                assert np.abs(delta.astype(int)).max()<=50
            corrections[str(t)]=packed
            u=FINE*(100*block+delta)
            assert not u[anchored].any() and not u[fork,2].any()
            at_patch=u[patch].T@np.array(list(weights.values()))
            np.testing.assert_allclose(at_patch,np.array(diag[t])[[17,18,1]],atol=.000061,rtol=0)
            final=bounds(m.xyz+u,ROUNDING)
        rows.append([t,*pair,*final])
    limits=np.asarray(rows)[:,3:]
    return dict(case=key,samples=rows,residual_i8_gzip=corrections,
                refined=len(corrections),positive=int(np.sum((limits>0).all(1))),
                minimum_pivot_mm=float(limits[:,0].min()),minimum_output_mm=float(limits[:,1].min()))


def evidence(doc=None):
    assert ROUNDING>np.sqrt(3)*FINE
    cases=[trial(n,None if doc is None else doc['cases'][i]) for i,n in enumerate(NAMES)]
    return dict(unit_mm=FINE,subtracted_rounding_mm=ROUNDING,
                coarse_unit_mm=.01,coarse_rounding_mm=UNCERTAINTY,
                columns=['step','pivot_lower_mm','output_lower_mm','final_pivot_lower_mm','final_output_lower_mm'],
                cases=cases)


def save():
    dump(OUT,evidence())


def verify():
    expected=load(OUT)
    assert evidence(expected)==expected
    n=sum(len(r['samples']) for r in expected['cases'])
    print('Dense contact snapshots',n,'refined',sum(r['refined'] for r in expected['cases']),
          'certified on both pins',sum(r['positive'] for r in expected['cases']))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    if args.write:save()
    verify()
