"""Equal travel and matched cameras for the separate, four-way comparison."""
from math import isfinite
from .tracking import interpolate, PITCH, FPS

DURATION=16
TOTAL=DURATION*FPS
DRIVE=[(0,0),(.5,0),(2.55,45),(5.2,59),(9.19,80),(11.3,92),(12.65,120),
       (14.35,160),(16,160)]
VIEW=[
    (0, 139,-21,-67, -1,-76,42,0,6.8),
    (2.55, 112,-14,-71,-1,-76,42,0,7.1),
    (5.2, 104,-7,-73,-2,-76,42,0,7.2),
    (9.2, 102,-3,-74,-2,-76,42,0,7.2),
    (11.3, 105,2,-74,0,-76,42,0,7.2),
    (12.65,115,7,-76,3,-79,42,0,7.2),
    (14.35,126,12,-77,6,-80,42,0,7.2),
    (16,135,16,-77,7,-80,42,0,7.2)
]


def stroke(t):
    return interpolate(DRIVE,t,True)[0]


def lane(i,t):
    x,y,z,ty,tz,lens,roll,fstop=interpolate(VIEW,t)
    return (x+PITCH*i,y,z),(PITCH*i,ty,tz),lens,roll,fstop


def check():
    prev=0
    for j in range(TOTAL):
        t=j/FPS
        h=stroke(t)
        assert isfinite(h) and h>=prev-1.e-8
        prev=h
        for i in range(4):
            cam,focus,*_=lane(i,t)
            assert abs(cam[0]-focus[0]-lane(0,t)[0][0])<1.e-7
    assert abs(prev-160.)<.001
