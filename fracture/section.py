"""Small-deformation section-scale cross-check; deliberately no fracture criterion."""
from bench import entry,OFFICIAL
from design import BUSH,CENTRE,STOCK
from .model import metals


def section(name):
    d=entry(name)
    arm,b,_,h,_,_=d['arm']
    diameter=d['output'][1]+2*BUSH
    lever=300-CENTRE['output']
    sy=STOCK[arm].sy
    # Rectangular section through the centre of the transverse output hole.
    # Zero eccentricity; ignore bearing pressure, shear and root stress raisers.
    elastic=b*(h**3-diameter**3)/(6*h)
    plastic=b*(h**2-diameter**2)/4
    return dict(arm=arm,t_mm=b,h_mm=h,bore_mm=diameter,lever_mm=lever,
                elastic_modulus_mm3=elastic,plastic_modulus_mm3=plastic,
                ideal_first_yield_N=elastic*sy/lever,
                ideal_fully_plastic_N=plastic*sy/lever)


def uniform_true_to_nominal(q):
    import math
    p=q[4]
    s=q[3]
    return float(s*math.exp(-p-s/210000.))


if __name__=='__main__':
    for name in OFFICIAL:print(name,section(name))
    for metal,law in zip('SQ',metals('base'),strict=True):
        print(metal,uniform_true_to_nominal(law))
