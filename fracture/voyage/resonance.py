"""Synthesize stereo music and foley. All cues are illustration, never an acoustic measurement."""
import numpy as np
from scipy.signal import butter,sosfilt
from scipy.io.wavfile import write

from fracture.transfer_audio import Chamber
from fracture.force_audio import SR,TAU
if __package__:
    from .readings import OUT,SECONDS,FPS,NAMES,TABLE,read
else:
    from readings import OUT,SECONDS,FPS,NAMES,TABLE,read

TRACK=OUT/'passage.wav'


class Stage(Chamber):
    def __init__(self):
        self.bus=np.zeros((SECONDS*SR,2),np.float32)
        self.rng=np.random.default_rng(60841272)

    def key(self,at,hz,level,pan,length):
        idx,t=self.span(at,length*5)
        v=TAU*hz*t
        env=(-np.expm1(-t/.014))*np.exp(-t/length)
        tone=np.sin(v+.37*np.sin(v*2)*np.exp(-t/.12))+.21*np.sin(2.002*v)+.036*np.sin(3.003*v)
        self.add(idx,env*tone*level,pan)

    def rail(self,start,end,level,pan):
        idx,t=self.span(start,end-start)
        q=t/(end-start)
        env=np.sin(np.pi*q)**1.05
        hum=.26*self.band(len(t),70,124)+.16*self.band(len(t),200,1280)
        shift=(np.log1p(np.exp(12*(q-.5)))/12)
        pitch=TAU*120*(t-.28*(end-start)*shift)
        hum+=.31*np.sin(pitch)+.076*np.cos(3.02*pitch)
        self.add(idx,hum*level*env,pan*np.tanh((q-.5)*4))

    def snap(self,at,pan,level):
        # Very short noise bursts precede a decaying, irregular steel-like tail.
        for delay,gain,life in [(0.,1.,.008),(.009,.71,.013),(.022,.42,.018),(.061,.27,.012),(.105,.12,.014)]:
            idx,t=self.span(at+delay,.175)
            click=self.band(len(t),840,7900)*.41+self.band(len(t),256,1540)*.44
            impact=np.sin(TAU*(217*t-260*t*t+.36*(-np.expm1(-t/.0015))))
            env=(-np.expm1(-t/.00028))*np.exp(-t/life)
            self.add(idx,(click+.5*impact)*env*gain*level,pan*(1.-delay*8.))
        sl,u=self.span(at,.23)
        thump=np.sin(TAU*(59*u+.88*(-np.expm1(-u/.006))))
        self.add(sl,.78*thump*np.exp(-u/.066)*(-np.expm1(-u/.0018))*level,-.22*pan)

    def hall(self):
        for start in range(-6,SECONDS,9):
            idx,u=self.span(start,18)
            for pan in (-.92,.92):
                y=.014*self.band(len(u),62,193)+.005*self.band(len(u),320,710)
                y+=.0019*self.band(len(u),1100,4100)
                self.add(idx,y*np.sin(np.pi*u/18),pan)


def mix(rows):
    s=Stage()
    s.hall()
    # Four tones recur in the order in which the lens crosses the four arms.
    voice=[261.626,329.628,391.995,493.883]
    palette=[(41.203,82.407,123.471,164.814,246.942),(32.703,65.406,130.813,195.998,261.626),
             (48.999,97.999,146.832,195.998,293.665),(36.708,73.416,110.,146.832,220.),
             (27.5,55.,110.,164.814,246.942),(34.648,69.296,130.813,207.652,261.626)]
    for a,b,hz,level in [
        (-2.,9.,0,.096),(4.,16.,1,.119),(10.,23.,2,.124),(17.,31.,3,.106),(25.,37.,0,.133),
        (30.,42.,1,.085),(37.,49.,4,.113),(43.,55.,3,.128),(49.,62.,1,.118),(55.,68.,2,.094),
        (62.,75.,4,.106),(68.,80.,0,.124),(76.,87.,5,.136),(82.,94.,3,.133),(88.,99.,0,.105),
        (95.,108.,1,.119),(101.,114.,4,.067),(111.,122.,0,.063),(119.,130.,1,.091),
        (125.,138.,3,.093),(132.,145.,4,.093),(138.,151.4,2,.118),(143.,153.,1,.11)]:
        s.chord(a,b,palette[hz],level)
    for a,b,g,pan in [(1.7,7.4,.16,.61),(8.,17.,.14,-.89),(17.,23.,.085,-.44),
                       (24.8,32.,.083,.67),(43.3,49.8,.18,.87),(57.,62.8,.159,-.83),
                       (64.3,71.7,.198,.87),(79.3,85.7,.101,-.41),(86.3,94.3,.134,.65),
                       (96.7,103.8,.206,-.71),(105.,111.,.074,-.55),(114.,119.,.124,.87),
                       (125.,129.,.157,-.73),(132.8,136.8,.151,.73),(139.6,147.6,.184,-.92)]:
        s.rail(a,b,g,pan)
        s.sweep(a,b,g*.6,-pan)
    for t,f,p in [(1.02,1.,-.23),(3.16,.5,.13),(6.31,.75,.48),(9.12,1.25,-.45),
                  (14.82,1.,.55),(20.84,.5,.25),(23.9,.75,-.28),(30.59,1.5,.62)]:
        s.key(t,voice[0]*f,.053,p,.75)
    for i in range(46):
        t=9.1+i*.392
        if i%4==0:s.relay(t,.048,-.63+.1575*(i%9))
        s.key(t,voice[[0,2,0,1,3,1,2,3][i%8]]*.5,.034,.46*np.cos(i*1.1),.14)
    for j,(name,hz) in enumerate(zip(NAMES,voice)):
        def first(state):
            return next(i for i,r in enumerate(rows) if r[name+'_state']==state)/FPS
        peak=first('peak_reached')
        start=first('local_loss')
        tear=first('one_side_open')
        clear=first('separation_certified')
        cross=next(i for i,r in enumerate(rows) if r['crossing']==name)/FPS
        pan=[-.53,.46,-.23,.6][j]
        s.key(peak,hz/2,.074,pan,.73)
        s.gear(start-3.1,start,70.,145.,.021,pan)
        s.snap(start,pan,.104)
        s.metal(start,.063,pan)
        s.relay(start+.091,.052,-pan)
        s.low(tear,.122)
        s.snap(tear,pan,.235)
        s.metal(tear,.115,pan)
        s.metal(tear+.092,.071,-pan)
        s.bell(tear+.21,hz,.027,-pan,.66)
        s.metal(clear,.095,-pan)
        s.snap(clear,-pan,.097)
        s.key(clear,hz,.052,pan,.91)
        s.sweep(cross-.96,cross+.92,.18,pan)
        s.key(cross,hz*.5,.106,-pan,.62)
        s.bell(cross+.15,hz,.056,pan,1.14)
        s.relay(cross-.12,.082,pan)
    for t,f in [(8.83,261.626),(26.5,329.628),(49.3,391.995),(73.5,493.883),
                (85.25,392.),(102.07,196.),(145.83,130.813)]:
        s.low(t,.113)
        s.bell(t+.08,f,.041,-.39,1.)
    for j,hz in enumerate(voice):
        s.key(144.76+.331*j,hz*.5,.054,j*.39-.62,1.3)
    for lag,gain in [(.021,.124),(.047,.117),(.112,.076),(.184,.056),(.292,.047),(.447,.032)]:
        n=round(SR*lag)
        s.bus[n:]+=gain*s.bus[:-n,::-1]
    audio=sosfilt(butter(2,28,fs=SR,btype='highpass',output='sos'),s.bus,axis=0)
    k=np.arange(len(audio))/SR
    audio*=(np.minimum(1.,k/.13)*np.minimum(1.,(SECONDS-k)/2.56))[:,None]
    audio=np.tanh(2.84*audio)
    return audio*(.741/np.abs(audio).max())


def save(path=TABLE):
    OUT.mkdir(parents=True,exist_ok=True)
    y=mix(read(path))
    assert y.shape==(SECONDS*SR,2) and np.isfinite(y).all()
    assert np.max(abs(y))<.88
    write(TRACK,SR,np.rint(y*32767).astype(np.int16))
    print(TRACK,SR,y.shape)


if __name__=='__main__':save()
