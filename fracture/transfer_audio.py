"""Original stereo underscore. Events cue the picture and are not recorded sounds."""
import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter,sosfilt

from .force_audio import Room,SR,TAU
from .transfer import CACHE,SECONDS
from .transfer_titles import captions,rows

TRACK=CACHE/'gauges.wav'


class Chamber(Room):
    def __init__(self):
        self.bus=np.zeros((SR*SECONDS,2))
        self.rng=np.random.default_rng(80413)

    def gear(self,a,b,lo,hi,level,pan):
        sl,t=self.span(a,b-a)
        x=t/(b-a)
        phase=TAU*t*(lo+.5*x*(hi-lo))
        air=self.band(len(t),155,655)*.08
        v=np.sin(phase+.021*np.sin(phase*7.))+.27*np.sin(phase*2.001)+.15*np.sin(phase*4.995)
        self.add(sl,(v+air)*np.sin(np.pi*x)**1.7*level,pan*np.cos(np.pi*x))

    def metal(self,at,level,pan):
        sl,u=self.span(at,1.55)
        y=.39*self.band(len(u),185,1267)*np.exp(-u/.027)
        for hz,amp,d in [(115.5,.28,.20),(348,.42,.12),(641,.33,.32),(989,.27,.16),
                         (1753,.123,.21),(2238,.095,.076),(3781,.11,.044)]:
            y+=amp*np.sin(TAU*hz*u)*np.exp(-u/d)
        self.add(sl,y*level*(-np.expm1(-u/.001)),pan)


def mix():
    scene=Chamber()
    cue=[c[0] for c in captions(rows())]
    peak,damage,tear,beyond,confirmed=cue[3:8]
    for pan in [-.78,.78]:
        sl,t=scene.span(0.,SECONDS)
        bed=.018*scene.band(len(t),48,152)+.0064*scene.band(len(t),260,710)+.002*scene.band(len(t),920,3230)
        scene.add(sl,bed*(1-.73*np.clip(np.minimum(t-19.3,24.1-t)/1.18,0,1)),pan)
    for a,b,notes,level in [
            (-2.,6.,(49.,98.,146.83,196.,293.66),.121),
            (1.3,10.43,(41.2,82.41,123.47,185.,293.66),.134),
            (6.9,12.42,(46.25,92.5,138.59,185.,277.18),.14),
            (10.78,16.04,(36.71,73.42,110.,146.83,220.),.126),
            (14.0,20.74,(41.2,82.41,130.81,185.,246.94),.138),
            (17.1,24.63,(36.71,73.42,110.,185.,220.),.059),
            (20.9,29.,(49.,98.,146.83,196.,246.94),.17)]:
        scene.chord(a,b,notes,level)
    for a,b,l,p in [(-.47,1.9,.076,.47),(1.12,4.52,.147,-.83),(3.36,5.72,.108,.78),
                    (5.,8.62,.18,-.9),(7.41,10.,.073,.43),(11.,13.1,.05,-.64),
                    (13.37,15.49,.063,-.37),(15.46,18.,.14,.85),(18.4,20.53,.084,-.57),
                    (21.0,22.61,.059,.67),(22.34,26.9,.191,-.93)]:
        scene.sweep(a,b,l,p)
    for a,b,lo,hi,l,p in [(1.1,5.66,98.,123.47,.043,.52),(4.4,10.,110.,185.,.067,.81),
                           (10.9,15.4,146.83,185.,.043,-.36),(15.5,18.,159.,110.,.037,.46),
                           (18.45,20.6,98.,65.41,.026,-.68),(21.15,22.84,98.,73.42,.052,.71)]:
        scene.gear(a,b,lo,hi,l,p)
    for at,p in [(.17,.7),(.81,.68),(1.26,-.66),(2.37,-.62),(3.14,.56),(4.88,-.18),
                 (5.26,.22),(5.61,.41),(7.21,.09),(10.99,-.3),(beyond,.31),(22.75,-.75)]:
        scene.relay(at,.071,p)
    for at,amp in [(.13,.133),(2.61,.199),(5.65,.164),(8.58,.113),(peak,.232),
                   (damage,.158),(tear,.303),(beyond,.164),(confirmed,.163),(22.75,.197),(25.48,.163)]:
        scene.low(at,amp)
    for at,f,l,pan in [(.2,493.88,.05,.55),(1.26,293.66,.064,-.67),
                       (peak,370.,.077,.27),(confirmed,246.94,.091,.14),
                       (23.94,146.83,.083,-.57),(24.26,196.,.059,.18),(24.65,293.66,.05,.57)]:
        scene.bell(at,f,l,pan,1.31)
    for at,l,p in [(damage,.117,-.12),(damage+.081,.068,.28),
                   (tear,.201,-.22),(tear+.034,.141,.26),(tear+.159,.076,.63),
                   (19.45,.055,.39),(22.76,.061,-.66)]:
        scene.metal(at,l,p)
    for dt,k in [(.023,.146),(.061,.101),(.107,.076),(.197,.068),(.297,.048)]:
        n=round(dt*SR)
        scene.bus[n:]+=k*scene.bus[:-n,::-1]
    audio=sosfilt(butter(2,25,fs=SR,btype='highpass',output='sos'),scene.bus,axis=0)
    t=np.arange(len(audio))/SR
    audio*=np.minimum(1,t/.08)[:,None]*np.minimum(1,(SECONDS-t)/1.65)[:,None]
    audio=np.tanh(audio*2.2)
    return audio*(.701/np.max(abs(audio)))


if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    a=mix()
    assert np.isfinite(a).all() and a.shape==(SECONDS*SR,2)
    write(TRACK,SR,np.rint(a*32767).astype(np.int16))
    print(TRACK,'stereo',a.shape,SR)
