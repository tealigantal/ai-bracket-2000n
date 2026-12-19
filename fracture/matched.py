"""Equal travel and matched cameras for the separate, four-way comparison."""
from math import isfinite
from .tracking import interpolate, PITCH, FPS

DURATION=16
TOTAL=DURATION*FPS
DRIVE=[(0,0),(.5,0),(2.45,46),(4.5,59),(7.8,78),(9.8,91),(11.6,160),
       (13.1,235.5),(14.7,300.2),(16,300.2)]
VIEW=[
    (0, 139,-21,-67, -1,-76,42,0,6.8),
    (2.45, 111,-13,-71,-1,-76,42,0,7.1),
    (5.2, 104,-7,-73,-2,-76,42,0,7.2),
    (7.8, 103,-3,-74,-2,-76,42,0,7.2),
    (9.8, 105,2,-74,0,-76,42,0,7.2),
    (11.6,125,10,-77,6,-79,42,0,7.2),
    (13.1,159,27,-67,17,-78,42,0,7.2),
    (14.7,205,28,-56,27,-68,42,0,7.2),
    (16,218,27,-56,27,-68,42,0,7.2)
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
    assert abs(prev-300.2)<.001
