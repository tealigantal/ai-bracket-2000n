"""One public parts library for the virtual mechanical pedal. mm, N, MPa, g."""
import json
import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class Material:
    E: int
    nu: float
    rho: float  # g/cm³
    sy: int
    points: float  # delivered blank, points per cm³


STOCK = {
    'S': Material(210000, .30, 7.85, 355, .22),
    'H': Material(210000, .30, 7.85, 680, .299042),
    'A': Material(70000, .33, 2.71, 250, .577349),
    'Q': Material(210000, .30, 7.80, 750, .305646),
    'P': Material(9228, .35, 1.36, 60, .205408),
}
LIMIT = 100
SHOE = (60, 110)
# Name, material and dimensions. Holes and the pad interface are derived.
OPTIONS = {
    'arm': [('S','H','A','P'), (6,8,10,12,14,16,18), (32,38,44,52), (32,40,48,52,60,68),
            (22,30,38,46,54,62), (18,26,34,42,50)],
    'cheeks': [('S','H','A','P'), (3,4,5,6,8,10,11), (32,44,56,68), (28,34,38,48,58,66), (32,38,44,52,60)],
    'pad': [('S','H','A','P'), (3,4,5,6,8,10,12,14,16)],
    'pivot': [('S','Q'), (12,14,16,18)],
    'output': [('S','Q'), (10,12,14)],
}
BASE = dict(arm=['S',10,38,48,38,26], cheeks=['S',5,56,48,38],
            pad=['S',5], pivot=['Q',16], output=['Q',12])
# Verified against the FE geometry in test_bench.py.
LENGTH = dict(pivot=48, output=30)
CENTRE = dict(pivot=0, output=75)
BUSH = .10   # radial envelope, idealized by a radial coupling
PROCESS = dict(arm=4, cheeks=4, pad=2, pivot=2, output=2)
COMMON = 6   # bought-in hardware, assembly and inspection
YIELD = .85


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError('duplicate key')
    return dict(pairs)


def parse(text):
    decoder = json.JSONDecoder(object_pairs_hook=unique)
    i, choices = 0, []
    while (i := text.find('{', i)) != -1:
        try:
            d, i = decoder.raw_decode(text, i)
        except json.JSONDecodeError:
            i += 1
            continue
        if isinstance(d, dict) and d.keys() >= OPTIONS.keys():
            choices.append(d)
    if len(choices) != 1:
        raise ValueError('expected one complete design')
    obj = choices[0]
    if obj.keys() - OPTIONS.keys() - {'title', 'note'}:
        raise ValueError('unexpected fields')
    for key, fields in OPTIONS.items():
        row = obj[key]
        if (type(row) is not list or len(row) != len(fields) or type(row[0]) is not str
            or any(type(x) is not int for x in row[1:])):
            raise ValueError(key)
    return {k:obj[k] for k in OPTIONS}


def validate(d):
    for k, fields in OPTIONS.items():
        if len(d[k]) != len(fields) or any(type(x) is not type(v[0]) or x not in v
                                          for x, v in zip(d[k], fields)):
            raise ValueError('outside catalogue: '+k)


def profile(d, which):
    """Stations (x, z_min, z_max). Eyes are 36 mm long."""
    if which == 'arm':
        _, _, a,b,c,e = d['arm']
        z0 = -30 + d['pad'][1]
        return [(x,-h/2,h/2) for x,h in [(-18,a),(18,a),(57,b),(93,b),(160,c),(240,e)]] + [
                (280,z0,0), (320,z0,0)]
    _, _, u,v,w = d['cheeks']
    return [(x,-h/2,h/2) for x,h in [(-100,u),(-55,v),(-18,w),(18,w)]]


def section(d, which):
    q = profile(d, which)
    return sum((xb-xa)*(h-l+b-a)/2 for (xa,l,h),(xb,a,b) in zip(q,q[1:]))


def amounts(d):
    """Quote on gross developed stock; net mass subtracts drilled bores."""
    b,t,p = d['arm'][1],d['cheeks'][1],d['pad'][1]
    holes = {k:math.pi*(d[k][1]/2+BUSH)**2 for k in LENGTH}
    vol = dict(arm=section(d,'arm')*b, cheeks=2*section(d,'cheeks')*t,
               pad=math.prod(SHOE)*p)
    vol.update({k:math.pi*(d[k][1]/2)**2*L for k,L in LENGTH.items()})
    net = dict(vol)
    net['arm'] -= sum(holes.values())*b
    net['cheeks'] -= 2*holes['pivot']*t
    return vol,net


def quote(d):
    validate(d)
    vol,net = amounts(d)
    bill, cents, mass = {}, COMMON*100, 0.
    for part in OPTIONS:
        grade = d[part][0]
        m = STOCK[grade]
        v = vol[part]/1000
        stock = Decimal(str(v*m.points/YIELD)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        line = stock+PROCESS[part]
        cents += int(line*100)
        g = net[part]/1000*m.rho
        mass += g
        bill[part] = dict(material=grade, gross_cm3=v, net_g=g, stock=float(stock),
                          processing=PROCESS[part], points=float(line))
    return dict(items=bill, common=COMMON, points=cents/100, limit=LIMIT,
                margin=(100*LIMIT-cents)/100, within_budget=cents<=100*LIMIT, net_g=mass)


def presets():
    return {'reference':BASE,
            'poly_pad':{**BASE, 'pad':['P',10]},
            'poly_cheeks':{**BASE,'cheeks':['P',10,68,66,60]},
            'poly_arm':{**BASE,'arm':['P',16,52,60,54,42]},
            'poly_combo':{**BASE,'arm':['P',16,52,60,54,34],'cheeks':['P',10,68,66,60],'pad':['P',12]},
            'reinforced':{**BASE,'arm':['H',8,38,48,38,26]},
            'pliant':{**BASE,'cheeks':['A',3,32,38,32]},
            'weak':{**BASE,'cheeks':['A',3,32,34,32]},
            'light':{**BASE,'arm':['A',6,32,32,22,18], 'cheeks':['A',3,32,28,32],
                     'pad':['A',3], 'pivot':['S',12], 'output':['S',10]},
            'max_steel':{k:['S',*(8 if k=='pad' else 42 if k=='arm' and s==v[-1] else s[-1] for s in v[1:])] for k,v in OPTIONS.items()},
            'max_premium':{k:[('Q' if k in LENGTH else 'H'),*(8 if k=='pad' else 42 if k=='arm' and s==v[-1] else s[-1] for s in v[1:])]
                           for k,v in OPTIONS.items()}}


if __name__ == '__main__':
    for name, d in presets().items():
        q = quote(d)
        print(name, q['points'], round(q['net_g'],2),
              {k:v['points'] for k,v in q['items'].items()})
