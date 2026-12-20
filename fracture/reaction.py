"""Causal pushrod reaction, from completed batches of the force-hold traces."""
import numpy as np

from .force_ramp import RAMP,ROOT

COUNT=4
CHECKPOINTS=(1.5,5.5,7.1)


def mean_response(records,count=COUNT):
    """Return end time and compressive support reaction in kN.

    CSV forces are already averages over an integration batch. Weight by
    its duration, leaving the final incomplete batch out at the caller.
    """
    assert count>=1 and len(records)>=count
    steps=records[:,0]
    t=records[:,25]
    delta=np.diff(steps,prepend=0.)
    assert np.all(delta>0.) and np.all(np.diff(t,prepend=0.)>0.)
    np.testing.assert_allclose(t,steps*(t[-1]/steps[-1]),rtol=1.e-8,atol=2.e-9)
    force=-records[:,22]*.001
    weights=np.lib.stride_tricks.sliding_window_view(delta,count)
    windows=np.lib.stride_tricks.sliding_window_view(force,count)
    values=(weights*windows).sum(axis=1)/weights.sum(axis=1)
    # Compare a prefix integral to the local sums without clipping signs.
    impulse=np.r_[0.,np.cumsum(force*delta)]
    denominator=steps[count-1:]-np.r_[0.,steps[:-count]]
    np.testing.assert_allclose(values,(impulse[count:]-impulse[:-count])/denominator,
                               atol=1.e-9,rtol=1.e-10)
    return t[count-1:],values


def read(r,records=None,count=COUNT):
    assert (r['profile'].startswith('hold') or r['profile']=='pauseG1') and r['hold_ms']==60
    if r['numerically_censored']:return []
    start=r['cap_N']/r['rate_N_ms']+RAMP/2
    if start>r['accepted_until_ms']:return []
    if records is None:
        records=np.loadtxt(ROOT/'cases'/(r['case']+'.csv'),delimiter=',',skiprows=1)
    use=records[records[:,25]<=r['accepted_until_ms']+1.e-8]
    ends,values=mean_response(use,count)
    last=int(np.searchsorted(ends,start,side='right'))-1
    assert last>=0
    return [[round(float(t-start),8),round(float(v),7)]
            for t,v in zip(ends[last:],values[last:],strict=True)]


def display(r):
    samples=read(r)
    if not samples:return ['—']*(len(CHECKPOINTS)+2)
    def show(t):
        if t>r['accepted_until_ms']-r['cap_N']/r['rate_N_ms']-RAMP/2:return '—'
        return f'{next(z for u,z in reversed(samples) if u<=t):.2f}'
    return [show(t) for t in CHECKPOINTS]+[f'{samples[-1][0]:.3f}',f'{samples[-1][1]:.2f}']
