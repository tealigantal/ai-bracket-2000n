"""Independent consistency review of literature-scale tension histories."""
from pathlib import Path

import numpy as np

from .evidence import load,RESULT
from .gauge import PAPER,sample


def review(path):
    data=load(path)
    assert [item['grade'] for item in data]==list(PAPER)
    out=[]
    for item in data:
        label=item['grade']
        W,T,L,L0,h,fy,uts,eu,ef,*_=PAPER[label]
        x,cells,law,face,z=sample(label,item['initial_width_reduction'])
        assert np.allclose(law,item['model_law']) and len(cells)==item['octant_cells']
        assert [uts,eu,ef]==[item[k] for k in ('source_UTS_MPa','source_peak_strain','source_break_strain')]
        a=np.asarray(item['history'])
        assert np.all(np.isfinite(a)) and a.shape[1]==4
        assert not a[:-1,3].any()
        if item['stop']=='first_loss':
            assert a[-1,3]>0 and abs(item['first_loss']-a[-1,0])<1.e-6
        else:
            assert item['first_loss'] is None
        p=item['peak_MPa']
        assert p<=max(a[:,2])+.01 and abs(max(a[:,2])-p)/p<.01
        k=np.argmin(abs(a[:,0]-item['peak_strain']))
        assert abs(a[k,2]-p)/p<.01 and abs(a[k,1]-p)/p<.01
        out.append((label,a[-2,0],a[-1,0],a[-2,2]))
    return out


if __name__=='__main__':
    print(review(RESULT/'gauges.json'))
