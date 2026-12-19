"""A single camera move for the guarded DeepSeek run. Units in mm, seconds and degrees."""
from math import atan2, degrees, dist, isfinite, radians
from .tracking import NAMES,FPS,PITCH,interpolate

SECONDS=28
COUNT=SECONDS*FPS
HERO='deepseek'
BAY=NAMES.index(HERO)

# Lens and focus are independent of the load evolution. Positions are local
# to the selected bay. Travel keys below control playback only.
VIEW=[
 (0,  226,-211,  68, 132,-95, 46,50, -9,4.6),
 (1.55,88,-358, 36,   98,-93, 43,40, -4,3.6),
 (2.65,-30,-660, 12,   3,-50, 40,34,  2,3.0),
 (3.72,-117,-525,-188,-22,-4,-137,34, 6,2.8),
 (4.85,-41,-247,-352,  -9,-1,-288,34,6.7,3.4),
 (5.8, 42,-123,-314,   4,-14,-297,37, 3,4.0),
 (6.63,134,-74,-228,   1, 13,-207,37,-3,4.1),
 (7.4,188,-26,-141,    0, 21,-103,36,-5,4.2),
 (8.5,169, 46,-74,     0, 23,-78,37,-4,4.1),
 (9.93,126, 37,-72,    0,  3,-77,41,-1,5.1),
 (11.4,93, 15,-75,     0,  0,-77,41, 2,5.9),
 (12.8,77, -4,-72,     0, -1,-78,41, 3,6.4),
 (14.6,77,-14,-70,     0, -2,-78,39, 2,6.8),
 (15.35,80,-14,-76,    0, -4,-78,37, 1,6.7),
 (16.4,106,-8,-79,     0, -1,-79,40,-1,6.1),
 (18,142,14,-84,       0,  4,-84,41,-3,5.2),
 (19.5,168,38,-102,    0, 16,-89,39,-4,4.8),
 (20.65,155,36,-104,   0, 14,-87,39,-1,4.8),
 (21.8,169,19,-92,     0, 19,-82,39, 2,4.7),
 (23,206,-37,-91,      0, 30,-78,40, 3,4.7),
 (24.3,229,-267,-106,  0, 33,-67,36, 3,3.8),
 (25.7,118,-648,-67, -10, 24,-72,34, 1,3.3),
 (26.9, -5,-960,-33,   0, 24,-75,35,-1,3.3),
 (28, -54,-1052,-32,   0, 23,-77,36, 0,3.2)
]
DRIVE=[(0.,0.),(1.15,0.),(2.65,1.8),(4.7,7.),(5.8,15.),(7.4,42.),
       (9.,76.),(10.,85.5),(11.,85.5),(12.75,88.86),(14.,91.8),
       (15.25,93.8),(15.45,94.15),(16.35,103.),(18.,160.),(18.55,160.),
       (20.625,247.93),(21.2,247.93),(22.75,300.),(28.,300.)]


def stroke(t):
    return round(interpolate(DRIVE,t,True)[0],10)


def camera(t):
    x,y,z,u,v,w,*rest=interpolate(VIEW,t)
    return (x+BAY*PITCH,y,z),(u+BAY*PITCH,v,w),*rest


def angle(n):
    """Pushrod scale is -10 to +70 kN with separate zero and negative ticks."""
    if not -10000<=n<=70000:raise ValueError('Outside the physical dial')
    return radians(135+270*(n+10000)/80000)


def check():
    prev=-1.
    for i in range(COUNT*4):
        t=i/(4*FPS)
        p,q,lens,bank,ap=camera(t)
        h=stroke(t)
        assert all(isfinite(x) for x in (*p,*q,lens,bank,ap,h))
        assert 0<=h<=300.000001 and h>=prev-1.e-8
        assert dist(p,q)>55 and 30<lens<56 and 2<ap<8
        assert abs(degrees(atan2(q[2]-p[2],dist(p[:2],q[:2]))))<75.
        prev=h
    for x in (-10000,0,23000,70000):
        assert abs((degrees(angle(x))-135)*80000/270-10000-x)<1.e-8
    assert abs(prev-300.)<1.e-9 and BAY==2


if __name__=='__main__':check()
