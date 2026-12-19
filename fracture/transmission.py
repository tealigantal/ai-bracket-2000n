"""Descriptive reduction of pushrod reaction, independent of crack detection."""
import csv
import io

import numpy as np

from .evidence import RESULT,load

FILE=RESULT/'transmission.csv'
WIDTH=100  # one row per 0.1 mm, exactly 10 mm
PERCENT=(20,10,5,1)


def summarize(fork,stop,window=WIDTH):
    """Last observed exit from each band. Require a further full window."""
    assert window<=stop<=len(fork)
    data=np.abs(np.asarray(fork,float))
    x=np.r_[0.,data.cumsum()]
    means=(x[window:]-x[:-window])/window
    reference=float(means[:stop-window+1].max())
    assert reference>0 and np.isfinite(means).all()
    result=[]
    for p in PERCENT:
        level=reference*p/100
        left=int(np.flatnonzero(means>=level)[-1])+1
        if left+window>=len(means):
            result.append(None)
        else:
            result.append(left+window)  # one-based endpoint index
    return reference,float(means[-1]),result


def crosscheck(fork,stop,record,window=WIDTH):
    """A separate average and backwards search, including signs and re-loading."""
    data=np.abs(fork)
    windows=np.lib.stride_tricks.sliding_window_view(data,window)
    avg=windows.mean(axis=1)
    ref,final,events=record
    np.testing.assert_allclose([ref,final],[max(avg[:stop-window+1]),avg[-1]],atol=1.e-7,rtol=1.e-9)
    suffix=np.maximum.accumulate(avg[::-1])[::-1]
    for percent,index in zip(PERCENT,events):
        values=np.flatnonzero(suffix[:-window]<ref*percent/100.)
        assert index==(int(values[0])+window if values.size else None)


def testing():
    # A temporary zero followed by renewed transmission must not be a terminal drop.
    x=np.array([8.,-8.]*4+[0.]*9+[-7.]*4+[0.]*11)
    z=summarize(x,8,4)
    assert z==(8.,0.,[25]*4)
    crosscheck(x,8,z,4)
    assert not any(summarize(x[:28],8,4)[2])  # only three more output samples
    assert not any(summarize(x[:-6],8,4)[2])
    # An exact boundary is still in the high band.
    y=np.r_[[10.]*6,[2.]*8,[0.]*9]
    assert summarize(y,6,2)[2][0]==15
    assert summarize(y,6,2)[2][-1]==16


def analyze(row,check=False):
    path=RESULT/row['evidence']
    name=row['case']
    assert path.stem==name
    res=dict(solver=row['solver'],case=name,travel_limit_mm=row['travel_limit_mm'],stop=row['stop'],
             end_head_mm=row['end_head_mm'],source=path.with_suffix('.csv').relative_to(RESULT).as_posix())
    for field in ['reference_10mm_N','end_10mm_N','end_percent',
                  *(f'stays_below_{p}pct_mm' for p in PERCENT)]:
        res[field]=''
    if row['stage']=='censored_numerics':return res
    h,_,_,_,fork=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1).T
    np.testing.assert_allclose(h,np.arange(1,len(h)+1)/10.,rtol=0,atol=1.e-6)
    end=len(h)
    assert h[-1]==float(row['end_head_mm'])
    if row['loss_head_mm']:
        src=load(path)
        from .series import Config,travel
        step=min(q[1] for q in src['deleted'])
        before=travel(max(0,step-65)*src['dt_ms'],Config(**src['config']))
        end=int(np.searchsorted(h,before,'right'))
    if end<WIDTH:return res
    ref,last,hits=summarize(fork,end)
    if check:crosscheck(fork,end,(ref,last,hits))
    res.update(reference_10mm_N=f'{ref:.2f}',end_10mm_N=f'{last:.2f}',end_percent=f'{100*last/ref:.4f}')
    for p,k in zip(PERCENT,hits):
        if k is not None:res[f'stays_below_{p}pct_mm']=f'{k/10:.1f}'
    return res


def table(check=False):
    with (RESULT/'comparison.csv').open(encoding='utf8',newline='') as f:
        rows=[analyze(r,check) for r in csv.DictReader(f)]
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()


def save():
    FILE.write_text(table(),encoding='utf8',newline='\n')


def verify():
    testing()
    assert FILE.read_text(encoding='utf8')==table(check=True)
    print('Verified pushrod reaction windows and all final crossings')


if __name__=='__main__':
    save()
    verify()
