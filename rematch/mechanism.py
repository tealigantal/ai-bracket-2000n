"""Rigid kinematic pre-operation, continuous-clearance bounds and a common load emulator."""
import math
import numpy as np
from design import profile, BUSH

SWING = math.radians(9)
# Stroke (mm) and force (N), illustrative full-size cabin emulator, not vehicle data.
PUSH = [(0.,0.), (5.,190.), (12.,700.), (18.,1400.), (22.,2300.),
        (150*math.sin(SWING),2700.)]


def rotate(x,z,a):
    c,s = math.cos(a),math.sin(a)
    return x*c-z*s,x*s+z*c


def station(a):
    stroke = 75*(math.sin(a)+math.sin(SWING))
    force = float(np.interp(stroke,*zip(*PUSH)))
    torque = 1200+8000*(a+SWING) # return mechanism, N mm
    foot = (force*75*math.cos(a)+torque)/300.
    x,z = rotate(300,-30,a)
    return dict(degrees=math.degrees(a),pad_mm=[x,z],travel_mm=z-rotate(300,-30,-SWING)[1],
                rod_mm=stroke,output_N=force,return_Nmm=torque,foot_N=foot)


def at_force(F):
    a,b = -SWING,SWING
    if F<station(a)['foot_N'] or F>station(b)['foot_N']:
        raise ValueError('outside active stroke')
    for _ in range(64):
        mid = (a+b)/2
        if station(mid)['foot_N']<F:
            a = mid
        else:
            b = mid
    return station((a+b)/2)


def extremes(x,z):
    # Include interior stationary angles for both coordinates.
    angles = [-SWING,SWING]
    theta = math.atan2(z,x)
    for i in range(-3,4):
        a = i*math.pi/2-theta
        if -SWING<a<SWING:
            angles.append(a)
    return [rotate(x,z,a) for a in angles]


def clearances(d):
    b,t,p = d['arm'][1],d['cheeks'][1],d['pad'][1]
    R,r = d['pivot'][1]/2,d['output'][1]/2
    # Crossmember at x = -100. Moving bay x < 338, -94 < z < 75, |y| < 65.
    # Two pin sleeves occupy disjoint axial intervals. Fixed sockets are outside
    # the arm passage. The common clevis follows the output pin at x = 75.
    vertices = [(x,z) for x,l,h in profile(d,'arm') for z in (l,h)]
    shoe = [(x,z) for x in (270,330) for z in (-30,-30+p)]
    points = [q for x,z in vertices+shoe for q in extremes(x,z)]
    sx = min(xp for x,z in shoe for xp,_ in extremes(x,z))
    pin = 75*math.cos(SWING)-r
    # At x=270 the arm must stay behind the extended pad. Equality is tangency.
    return dict(shoe_overlap=(30-p-d["arm"][5]/2)*.25+1e-9, arm_side=12-b/2, fork_side=10-b/2, shaft_retainer=24-12-t,
                crossmember=min(x for x,z in points)+100,
                floor=338-max(x for x,z in points), face=94+min(z for x,z in points),
                firewall=75-max(z for x,z in points), pad_side=65-55,
                arm_pivot=min(18,d['arm'][2]/2)-R-BUSH,
                arm_output=min(18,d['arm'][3]/2)-r-BUSH,
                cheek_eye=min(18,d['cheeks'][-1]/2)-R-BUSH,
                output_eye=pin-18, shoe_eye=sx-18,
                pin_radial=BUSH, roof_socket=36-max(d['cheeks'][2:])/2)


def fit(d):
    gaps = clearances(d)
    return dict(clearance_mm=gaps,interference=[k for k,v in gaps.items() if v<=0])


def travel(d):
    checks = fit(d)
    pre = []
    angles = np.linspace(-SWING,SWING,181).tolist()
    path = [station(a) for a in angles]
    if not all(v['foot_N']<w['foot_N'] and v['output_N']<w['output_N']
               for v,w in zip(path,path[1:])):
        raise ArithmeticError('non-monotone input or output')
    # Kinematic sweeps have no memory. They do not fatigue or settle the metal.
    for i in range(5):
        moves = [station(a) for a in angles+angles[-2::-1]]
        pre.append(dict(number=i+1,peak_mm=max(a['travel_mm'] for a in moves),
                        returned_mm=moves[-1]['travel_mm']))
    return dict(**checks,pre=pre,curve=path[::10],
                operating_points=[at_force(f) for f in (65,250,500)])
