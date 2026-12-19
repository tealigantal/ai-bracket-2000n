"""One continuous camera path. Space is expressed in millimetres about bay 1."""
import bisect

FPS=24
SECONDS=36
COUNT=FPS*SECONDS
NAMES=('doubao','qwen','deepseek','kimi')
PITCH=580.
# time, camera xyz, look-at xyz, focal length, roll (deg), f-number.
TRACK=[
 (0, 2210,-746, 124, 1010, 75,-117, 31, -5.2, 2.8),
 (2.1,1375,-718, 15, 583, 24,-139, 32, -3.8, 2.8),
 (4.1, 455,-535,-191, 56,  6,-188, 36,  0.5, 2.5),
 (5.5,  55,-333,-292,  0,-24,-282, 40,  3.7, 2.5),
 (6.6, -72,-163,-320,  0,-29,-302, 39,  4.2, 3.6),
 (7.5,  -7,-133,-298,  0,-27,-295, 35,  2.0, 4.0),
 (8.6, 113,-100,-270,  0,-10,-258, 35, -3.5, 3.9),
 (10,  207, -58,-200,  0,  8,-177, 36, -5.0, 3.4),
 (11.6,190, -44,-116,  0,  6,-104, 39, -2.8, 3.5),
 (13.8,108, -26, -74,  0,  3, -77, 40,  1.3, 4.8),
 (16.5, 93, -18, -69,  0,  2, -77, 41,  2.3, 5.6),
 (18.6, 86, -13, -72,  0, -2, -78, 40,  2.6, 6.3),
 (20.5, 87,  -5, -77,  0, -3, -79, 38,  1.2, 6.3),
 (22,  109,   7, -82,  0,  0, -80, 39, -1.1, 5.6),
 (23.5,142,  15, -87,  0,  4, -84, 42, -1.0, 4.5),
 (25.7,189,   5,-101,  0, 15, -84, 41,  2.5, 4.5),
 (27.4,260, -24,-115,  0, 25, -79, 41,  4.1, 4.1),
 (28.6,321,-175, -88,  0, 50, -80, 41,  4.0, 3.4),
 (30.2,457,-614, 112,119, 80, -91, 39,  2.6, 3.2),
 (32.5,1016,-1474,444,655,99, -96, 37, -1.3, 3.0),
 (34.3,1350,-2300,704,897,95,-106, 36, -1.4, 3.6),
 (36, 1470,-2500,790,925,98,-107, 36, -0.55, 3.5),
]
# Monotonic time remap. The solver itself is never retimed.
DRIVE=[(0,0),(6.5,0),(7.5,2),(10,16),(13.8,42),
       (16.5,62.2),(18.6,68.1),(20.5,77.5),(22,96),
       (23.5,160),(25.7,235.5),(27.6,300.2),(36,300.2)]


def interpolate(keys,t,monotonic=False):
    times=[q[0] for q in keys]
    i=max(0,min(len(keys)-2,bisect.bisect_right(times,t)-1))
    dt=times[i+1]-times[i]
    u=max(0.,min((t-times[i])/dt,1.))
    def slope(j,k):
        a=max(j-1,0)
        b=min(j+1,len(keys)-1)
        if j==a or j==b:
            return (keys[b][k]-keys[a][k])/(times[b]-times[a])
        left=(keys[j][k]-keys[a][k])/(times[j]-times[a])
        right=(keys[b][k]-keys[j][k])/(times[b]-times[j])
        if monotonic:
            return 2*left*right/(left+right) if left*right>0 else 0.
        return (left*(times[b]-times[j])+right*(times[j]-times[a]))/(times[b]-times[a])
    return tuple(keys[i][k]*(2*u+1)*(1-u)**2+keys[i+1][k]*u**2*(3-2*u)
                 +dt*(u*(1-u)**2*slope(i,k)-u*u*(1-u)*slope(i+1,k))
                 for k in range(1,len(keys[0])))


def stroke(t):
    return interpolate(DRIVE,t,True)[0]


def camera(t):
    row=interpolate(TRACK,t)
    return row[:3],row[3:6],*row[6:]
