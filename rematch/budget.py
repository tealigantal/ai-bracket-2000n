"""Count every catalogue combination exactly; no solver or AI calls."""
from collections import Counter
from itertools import product, accumulate
from bisect import bisect_right

from design import BASE, LIMIT, OPTIONS, COMMON, quote, presets
import json


def prices(d,key,grade=None):
    hist = Counter()
    for part in product(*OPTIONS[key]):
        if grade and part[0]!=grade:
            continue
        v = quote({**d,key:list(part)})['items'][key]['points']
        hist[round(v*100)] += 1
    return hist


def combine(a,b):
    c = Counter()
    for i,x in a.items():
        for j,y in b.items():
            c[i+j] += x*y
    return c


def census():
    # Shoe gauge changes the depth at the end of the arm.
    independent = Counter({100*COMMON:1})
    for k in ('pivot','output','cheeks'):
        independent = combine(independent,prices(BASE,k))
    arms = {a:Counter() for a in OPTIONS['arm'][0]}
    for p in OPTIONS['pad'][1]:
        d = {**BASE,'pad':['S',p]}
        pads = Counter(round(quote({**d,'pad':[grade,p]})['items']['pad']['points']*100)
                       for grade in OPTIONS['pad'][0])
        for grade in arms:
            allowed = Counter()
            for part in product(*OPTIONS['arm']):
                if part[0]==grade and part[-1]<=60-2*p:
                    allowed[round(quote({**d,'arm':list(part)})['items']['arm']['points']*100)]+=1
            arms[grade].update(combine(pads,allowed))
    costs = sorted(independent)
    prefix = [0]+list(accumulate(independent[k] for k in costs))
    def count(h,budget):
        return sum(n*prefix[bisect_right(costs,budget*100-price)] for price,n in h.items())
    by_arm = {grade:count(h,LIMIT) for grade,h in arms.items()}
    design_count = 1
    for row in OPTIONS.values():
        for f in row:
            design_count *= len(f)
    hist = sum(arms.values(),Counter())
    fit_count=sum(hist.values())*prefix[-1]
    return dict(count=design_count, compatible=fit_count, feasible=sum(by_arm.values()), by_arm=by_arm,
                minimum=(min(hist)+min(costs))/100, maximum=(max(hist)+max(costs))/100,
                thresholds={str(t):count(hist,t)
                            for t in (80,90,95,100,105,110,120)},
                examples={name:dict(design=d,bill=quote(d)) for name,d in presets().items()})


if __name__=='__main__':
    print(json.dumps(census(),indent=2,ensure_ascii=False))
