"""Original stereo underscore made from oscillators and filtered noise.

It illustrates the edited duration. It contains no recording of a pedal,
no estimated fracture acoustics, no vocal track and no external samples.
"""
from pathlib import Path

import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter, sosfilt

from .tracking import SECONDS

FS=48000
TAU=2*np.pi


def score(length=SECONDS):
    rng=np.random.default_rng(19683)
    mix=np.zeros((length*FS,2))
    def window(start,duration):
        a=max(0,round(FS*start))
        b=min(len(mix),round(FS*(start+duration)))
        return slice(a,b),np.arange(a,b)/FS-start
    def add(span,y,pan=0.):
        mix[span,0]+=y*np.sqrt(.5-.49*pan)
        mix[span,1]+=y*np.sqrt(.5+.49*pan)
    def band(n,lo,hi):
        signal=rng.normal(0,1,n)
        sos=butter(3,[lo,hi],fs=FS,btype='bandpass',output='sos')
        out=sosfilt(sos,signal)
        return out/max(.00001,out.std())
    def mist(start,duration,amp,pan):
        span,t=window(start,duration)
        x=t/duration
        w=np.sin(np.pi*x)**2
        y=.72*band(len(t),47,175)+.21*band(len(t),212,650)+.035*band(len(t),1200,4500)
        add(span,amp*w*y,pan*(x*2-1))
    def ping(start,tone,amp,decay,pan=0):
        span,t=window(start,decay*8)
        attack=-np.expm1(-t/.0025)
        for mult,vol,tau in [(1,.8,1.),(2.002,.32,.56),(2.879,.17,.47),(5.443,.07,.28)]:
            a=TAU*tone*mult*t
            add(span,amp*vol*attack*np.exp(-t/(tau*decay))*np.sin(a),pan)
    def low(start,amp):
        span,t=window(start,2.75)
        add(span,amp*np.exp(-t/.56)*(-np.expm1(-t/.012))*np.sin(TAU*(41.2*t+
                                   .58*(1-np.exp(-t/.04)))))
        add(span,.12*amp*np.exp(-t/.074)*band(len(t),81,370))
    # Distant room and fan noise. Small differences prevent a centred mono image.
    for pan in (-.78,.78):
        span,t=window(0,length)
        add(span,.013*band(len(t),92,283)+.0038*band(len(t),720,2180),pan)
    for start,end,notes in [
        (-.75,9.7,[41.203,82.407,123.471,164.814,246.942]),
        (6.8,16.8,[36.708,73.416,110.,164.814,220.]),
        (12.6,21.5,[38.891,77.782,103.826,155.563,246.942]),
        (18.55,26.85,[32.703,65.406,97.999,146.832,195.998]),
        (23.6,32.2,[36.708,73.416,110.,164.814,220.]),
        (29.,37.6,[41.203,82.407,123.471,185.,246.942])]:
        span,t=window(start,end-start)
        env=np.sin(np.pi*t/(end-start))**1.4
        for j,freq in enumerate(notes):
            amp=[.124,.08,.05,.033,.016][j]
            for sign in (-1,1):
                phase=TAU*freq*(1+sign*(.0003+.0005*j))*t
                y=np.sin(phase+.18*np.sin(.92*t))+.084*np.sin(phase*2.001)
                add(span,.55*amp*env*y,sign*j*.18)
    for x,d,a,pan in [(-.28,1.8,.09,.89),(1.32,2.65,.054,.8),(4.5,2.62,.058,-.89),
                      (7.22,3.72,.067,-.94),(10.6,3.72,.041,.68),(14.4,4.3,.06,.32),
                      (19.,2.25,.087,.7),(22.63,3.18,.045,.8),(25.48,2.37,.053,-.68),
                      (27.8,4.92,.089,.74),(31.55,3.69,.047,-.89)]:
        mist(x,d,a,pan)
    # Harmonic movement follows the camera, not the solver sampling rate.
    for start,duration,low_f,high_f,amp in [(5.95,8.9,96.,158.,.036),
                                           (13.,5.7,144.,197.,.043),
                                           (21.1,5.4,136.,82.,.034)]:
        span,t=window(start,duration)
        x=t/duration
        phase=TAU*(low_f*t+.5*t*x*(high_f-low_f))
        y=np.sin(phase)+.33*np.sin(1.998*phase)+.19*np.sin(4.001*phase)
        add(span,amp*np.sin(np.pi*x)**2*y,.32*np.cos(x*np.pi))
    for t,a in [(.23,.18),(4.26,.09),(6.7,.12),(9.25,.085),(12.95,.093),(16.51,.16),
                (18.6,.135),(20.51,.254),(23.5,.102),(25.78,.115),(30.79,.218)]:
        low(t,a)
    for k,note in enumerate([329.628,493.883,440.,293.665]):
        ping(.48+k*.58,note,.042,.45,-.63+.34*k)
    for t in [6.68,8.37,9.05,10.89,12.64,14.37,15.7,16.5]:
        ping(t,329.628,.025,.27,-.32)
        ping(t+.065,493.883,.013,.22,.45)
    for t,a,pitch in [(18.6,.056,392.),(20.54,.091,196.),(25.8,.044,293.66)]:
        ping(t,pitch,a,.34,.15)
        ping(t+.032,pitch*2.994,a*.39,.52,-.52)
        span,time=window(t,.32)
        add(span,.45*a*band(len(time),440,2950)*np.exp(-time/.035))
    for k,note in enumerate([164.814,246.942,369.994,493.883]):
        ping(30.87+.21*k,note,.072-k*.007,.88,-.49+.32*k)
    for delay,amount in [(.037,.14),(.073,.1),(.179,.065),(.274,.04)]:
        mix[round(delay*FS):]+=amount*mix[:-round(delay*FS),::-1]
    mix=sosfilt(butter(2,26,fs=FS,btype='highpass',output='sos'),mix,axis=0)
    tm=np.arange(len(mix))/FS
    mix*=np.minimum(1,tm/.22)[:,None]*np.minimum(1,(length-tm)/1.82)[:,None]
    mix=np.tanh(mix*2.16)
    mix*=.80/np.max(abs(mix))
    return mix


if __name__=='__main__':
    target=Path('work/cinema/score.wav')
    target.parent.mkdir(exist_ok=True,parents=True)
    tune=score()
    assert np.isfinite(tune).all() and tune.shape==(SECONDS*FS,2)
    write(target,FS,np.rint(tune*32767).astype(np.int16))
    print(target,round(len(tune)/FS,2),'s')
