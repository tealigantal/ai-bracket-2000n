"""Extend the two original mechanical scores across the data and comparison chapters."""
import numpy as np
from scipy.io.wavfile import read,write
from scipy.signal import butter,sosfilt

from .force_audio import SR,TRACK as FIRST
from .transfer_audio import Chamber,TRACK as GAUGES
from .study import OUT,SECONDS,START,SECTIONS

TRACK=OUT/'study.wav'


class Score(Chamber):
    def __init__(self):
        self.bus=np.zeros((SECONDS*SR,2),np.float32)
        self.rng=np.random.default_rng(9458305)

    def input(self,key,path):
        hz,samples=read(path)
        n=SR*next(d for k,_,d,_ in SECTIONS if k==key)
        assert hz==SR and samples.shape==(n,2) and samples.dtype==np.int16
        j=START[key]*SR
        self.bus[j:j+n]+=samples.astype(np.float32)/32768.

    def air(self,a,b):
        sl,u=self.span(a,b-a)
        for side in [-.83,.83]:
            y=.023*self.band(len(u),75,222)+.0071*self.band(len(u),400,830)+.003*self.band(len(u),1250,3850)
            env=np.clip(np.minimum(u,b-a-u)/1.3,0.,1.)
            self.add(sl,y*env,side)


def mix():
    s=Score()
    s.input('force',FIRST)
    s.input('transfer',GAUGES)
    # Low continuous ambience and distinct cues at every change of experiment.
    s.air(40.,96.76)
    s.air(121.43,150.)
    scale=[(43.65,87.31,130.81,174.61,261.63),(36.71,73.42,110.,146.83,220.),
           (38.89,77.78,116.54,155.56,233.08),(49.,98.,146.83,196.,293.66),
           (41.2,82.41,123.47,164.81,246.94)]
    for a,b,j,vol in [(39.71,46.34,0,.16),(42.1,51.,1,.192),(46.95,55.32,2,.208),
                      (50.79,59.22,0,.211),(55.65,63.74,1,.202),(59.69,67.78,3,.203),
                      (63.27,71.93,4,.202),(68.46,76.62,1,.188),(72.27,82.21,2,.189),
                      (77.62,85.81,0,.236),(81.05,90.44,1,.232),(86.1,94.47,4,.212),
                      (90.26,97.27,3,.191),(121.39,129.67,3,.183),(125.3,133.4,4,.182),
                      (129.63,139.31,1,.198),(134.26,143.32,2,.199),(139.23,147.03,0,.199),
                      (143.21,151.41,3,.18)]:
        s.chord(a,b,scale[j],vol)
    for start,end,amp,pan in [(40.,43.5,.09,-.54),(43.9,46.32,.072,.69),(47.18,49.78,.086,.81),
           (50.28,52.52,.09,-.77),(53.31,56.6,.087,.68),(56.3,59.63,.174,-.81),
           (62.4,66.32,.145,.77),(65.,70.22,.089,-.62),(71.5,74.19,.097,.64),
           (76.2,81.5,.18,.92),(80.06,83.57,.108,-.59),(83.01,86.54,.152,-.8),
           (88.68,94.36,.2,.86),(93.77,96.3,.147,-.62),(122.13,125.15,.109,.63),
           (126.5,129.79,.13,.93),(131.34,134.91,.144,-.67),(136.43,140.72,.13,.74),
           (139.82,143.8,.139,-.77),(143.73,149.33,.086,.42)]:
        s.sweep(start,end,amp,pan)
    for a,b,f,g,l,p in [(42.,48.9,87.31,110.,.043,.46),(48.,58.,110.,146.83,.051,-.61),
                        (57.9,64.6,98.,123.47,.041,.54),(65.5,73.67,110.,174.61,.06,-.53),
                        (79.66,86.4,98.,146.83,.063,-.74),(85.93,95.82,146.83,98.,.067,.68),
                        (124.94,132.68,98.,123.47,.05,.66),(134.36,141.71,123.47,98.,.053,-.51)]:
        s.gear(a,b,f,g,l,p)
    for j,t in enumerate((42.,45.12,48.52,51.76,54.23,55.92,58.,63.7,65.5,71.25,73.75,78.,
                          80.,82.3,86.14,88.47,90.8,94.18,124.,128.85,132.69,134.55,140.05,142.)):
        pan=.55 if j%2 else -.55
        s.low(t,.27 if t in (42.,58.,65.5,80.,124.,142.) else .167)
        s.relay(t,.085,pan)
    for t,f,p in [(42.,261.63,-.57),(45.12,293.66,.24),(48.52,311.13,-.12),
                  (51.76,349.23,-.65),(54.23,392.,.0),(55.92,523.25,.63),
                  (58.,293.66,.54),(63.7,392.,-.48),(65.5,246.94,.44),
                  (71.25,293.66,.15),(73.75,349.23,-.59),(78.,392.,.09),
                  (80.,261.63,-.64),(124.,293.66,.42),(128.85,246.94,-.65),
                  (132.69,293.66,0.),(134.55,349.23,.29),(140.05,392.,.64)]:
        s.bell(t,f,.118,p,.89)
    # Marks on the four equal-travel views follow the tear in that camera's ledger.
    from .quad import CSV,STATES
    from .study import NAMES,FPS
    import csv
    q=list(csv.DictReader(CSV.read_text(encoding='utf8').splitlines()))
    for k,key in enumerate(NAMES):
        j=next(i for i,r in enumerate(q) if r[key+'_state']==STATES[-1])
        t=START['compare']+j/FPS
        s.metal(t,.117,-.47 if k%2==0 else .47)
        s.bell(t+.04,[261.63,329.63,392.,523.25][k],.052,k*.4-.6,.66)
    for j,f in enumerate((196.,246.94,293.66,392.)):
        s.bell(142.1+.12*j,f,.098,-.75+.5*j,1.48)
    for a,b in [(40.,96.76),(121.39,150.)]:
        sl,t=s.span(a,b-a)
        x=s.bus[sl]
        for delay,gain in ((.038,.097),(.079,.083),(.171,.044)):
            n=round(delay*SR)
            x[n:]+=gain*x[:-n,::-1]
        filtered=sosfilt(butter(2,22,fs=SR,btype='highpass',output='sos'),x,axis=0)
        blend=np.clip(np.minimum(t,b-a-t)/.86,0.,1.)[:,None]
        x[:]=x*(1-blend)+np.tanh(filtered*1.57)*blend
    tail=round(SR*2.18)
    s.bus[-tail:]*=np.linspace(1.,0.,tail)[:,None]
    assert np.isfinite(s.bus).all()
    return s.bus*min(1.,.797/np.max(np.abs(s.bus)))


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    signal=mix()
    assert signal.shape==(SR*SECONDS,2)
    write(TRACK,SR,np.rint(signal*32767).astype(np.int16))
    print(TRACK,SR,signal.shape,'original score')
