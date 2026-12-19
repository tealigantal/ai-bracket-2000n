"""Original stereo sound for the force tour. No recordings or acoustic predictions."""
from pathlib import Path
import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter,sosfilt

from .force_path import SECONDS

SR=48000
TAU=np.pi*2
TRACK=Path('work/cinema/force/pulse.wav')


class Room:
    def __init__(self):
        self.bus=np.zeros((SR*SECONDS,2))
        self.rng=np.random.default_rng(37451)

    def span(self,t,span):
        i=max(0,round(SR*t))
        j=min(len(self.bus),round(SR*(t+span)))
        return slice(i,j),np.arange(i,j)/SR-t

    def add(self,sl,y,pan=0.):
        self.bus[sl,0]+=y*np.sqrt(.5-.49*pan)
        self.bus[sl,1]+=y*np.sqrt(.5+.49*pan)

    def band(self,n,lo,hi):
        f=butter(3,[lo,hi],fs=SR,btype='bandpass',output='sos')
        y=sosfilt(f,self.rng.standard_normal(n))
        return y/max(.00001,y.std())

    def bell(self,at,f,level,pan,duration=1.1):
        sl,u=self.span(at,4*duration)
        attack=-np.expm1(-u/.004)
        for harmonic,amp,d in [(1,1,1),(2.001,.36,.81),(3.014,.08,.62),(4.96,.108,.25)]:
            y=amp*np.exp(-u/(duration*d))*np.sin(TAU*f*harmonic*u)
            self.add(sl,attack*y*level,pan)

    def relay(self,at,level,pan):
        sl,u=self.span(at,.13)
        y=.4*self.band(len(u),420,3650)+.45*np.sin(TAU*630*u)+.1*np.sin(TAU*1450*u)
        self.add(sl,y*level*(-np.expm1(-u/.0006))*np.exp(-u/.011),pan)

    def sweep(self,start,end,amp,pan):
        sl,u=self.span(start,end-start)
        a=u/(end-start)
        w=np.sin(np.pi*a)**2
        wind=.41*self.band(len(a),40,130)+.22*self.band(len(a),175,645)+.055*self.band(len(a),720,3100)
        self.add(sl,amp*w*wind,np.sin(np.pi*(a-.5))*pan)

    def low(self,at,amp):
        sl,u=self.span(at,2.8)
        y=np.sin(TAU*(43.65*u+.64*(-np.expm1(-u/.046))))
        self.add(sl,amp*(-np.expm1(-u/.012))*np.exp(-u/.59)*y)

    def chord(self,start,end,notes,level):
        sl,u=self.span(start,end-start)
        env=np.maximum(0.,np.sin(np.pi*u/(end-start)))**1.5
        for i,(f,a) in enumerate(zip(notes,(1.,.61,.37,.28,.13),strict=True)):
            for q in (-1,1):
                tone=TAU*f*(1+q*(.0005+i*.00023))*u
                y=np.sin(tone+.19*np.sin(u*.8))+.063*np.sin(2.007*tone)
                self.add(sl,a*level*env*y*.5,.17*i*q)


def mix():
    d=Room()
    for pan in [-.88,.88]:
        idx,t=d.span(0,SECONDS)
        clock=1-.76*np.clip(np.minimum(t-16.5,31.5-t)/1.35,0,1)
        air=.016*d.band(len(t),66,188)+.007*d.band(len(t),276,617)+.0034*d.band(len(t),800,2300)
        d.add(idx,air*clock,pan)
    for a,b,notes,level in [
        (-2.,8.,(43.65,87.31,130.81,174.61,261.63),.113),
        (4.4,13.4,(36.71,73.42,110,164.81,220),.13),
        (9.,18.6,(38.89,77.78,116.54,174.61,233.08),.133),
        (15.9,23.5,(43.65,87.31,146.83,196,261.63),.061),
        (20.,27.7,(36.71,73.42,146.83,220,293.66),.081),
        (24.1,32.6,(38.89,77.78,155.56,196,261.63),.077),
        (29.9,37.4,(32.70,65.41,98,130.82,220),.14),
        (34.,43.,(43.65,87.31,130.81,174.61,261.63),.143)]:
        d.chord(a,b,notes,level)
    # The four voices correspond to bays. The score hangs in the middle as
    # the camera moves between four states evaluated at one simulation time.
    for at,tone,pan in [(17.,523.25,.68),(20.87,392.,.27),(25.41,329.63,-.29),(30.,261.63,-.7)]:
        d.relay(at-.01,.064,pan)
        d.bell(at,tone,.092,pan,.94)
        d.bell(at+.055,tone*.5,.046,-pan,.67)
    for at in [.12,.69,1.94,2.47,2.92,3.18,4.06,4.52,5.05,5.68,6.19,6.57,7.24]:
        d.relay(at,.059,.07)
    for a,b,l,p in [(-.1,1.8,.038,-.6),(1.28,4.61,.10,.78),(3.78,7.96,.183,.88),
                     (6.31,10.29,.087,.88),(9.6,12.92,.135,-.71),(11.4,16.3,.073,-.69),
                     (15.3,17.24,.095,.62),(18.01,20.97,.15,-.97),(22.45,25.59,.155,-.97),
                     (27.15,30.13,.157,-.97),(30.05,31.93,.086,.51),
                     (32.25,36.15,.061,-.38),(34.69,39.69,.188,.94),(38.1,41.9,.064,-.4)]:
        d.sweep(a,b,l,p)
    for at,l in [(.11,.13),(3.2,.14),(4.09,.13),(7.33,.133),(8.91,.23),(11.68,.153),
                 (14.31,.18),(17.,.268),(20.86,.137),(25.4,.137),(29.99,.157),(31.05,.184),
                 (35.37,.21),(37.93,.26)]:
        d.low(at,l)
    for i,frequency in enumerate([174.61,220.,261.63,392.]):
        d.bell(37.97+i*.19,frequency,.087-.009*i,-.75+.5*i,1.15)
    for a,b,f,g,l in [(4.,10.3,87.31,130.81,.035),(10.,16.98,130.81,196,.045),
                      (31.,35.46,174.61,195.99,.046)]:
        sl,t=d.span(a,b-a)
        x=t/(b-a)
        ph=TAU*t*(f+.5*x*(g-f))
        y=np.sin(ph)+.36*np.sin(2.001*ph)+.138*np.sin(3.983*ph)
        d.add(sl,l*y*np.sin(np.pi*x)**2,np.cos(np.pi*x)*.36)
    for dt,r in [(.029,.115),(.069,.097),(.133,.085),(.227,.066)]:
        q=round(dt*SR)
        d.bus[q:]+=r*d.bus[:-q,::-1]
    audio=sosfilt(butter(2,24,fs=SR,btype='highpass',output='sos'),d.bus,axis=0)
    u=np.arange(len(audio))/SR
    audio*=np.minimum(1,u/.11)[:,None]*np.minimum(1,(SECONDS-u)/1.82)[:,None]
    audio=np.tanh(audio*2.04)
    return audio*(.818/np.max(abs(audio)))


if __name__=='__main__':
    TRACK.parent.mkdir(parents=True,exist_ok=True)
    a=mix()
    assert np.isfinite(a).all() and a.shape==(SECONDS*SR,2)
    write(TRACK,SR,np.rint(a*32767).astype(np.int16))
    print(TRACK,'stereo',a.shape,SR)
