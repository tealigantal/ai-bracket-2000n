"""Offline, read-only audit. Run in the rematch directory with Python 3.10+."""
from bisect import bisect_right
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from itertools import accumulate, product
import json
from math import prod
from pathlib import Path

from design import OPTIONS, STOCK


PI = Decimal('3.141592653589793238462643383')
PRICES = {'S': (3340, '7.85'), 'H': (4540, '7.85'), 'A': (25390, '2.71'),
          'Q': (4670, '7.80'), 'P': (18000, '1.36')}


def rates():
    result = {}
    for key, (tonne, rho) in PRICES.items():
        raw = Decimal('.22') * tonne * Decimal(rho) / (3340 * Decimal('7.85'))
        result[key] = raw.quantize(Decimal('.000001'), rounding=ROUND_HALF_UP)
        if result[key] != Decimal(str(STOCK[key].points)) or Decimal(rho) != Decimal(str(STOCK[key].rho)):
            raise ValueError(f'Price or density mismatch for {key}')
    return result


def recount():
    """Build histograms from the written formula only. No call to the costing function."""
    rate = rates()

    def cost(material, cubic_mm):
        # Store integer hundredths of one game point. 85% utilization.
        amount = Decimal(cubic_mm) * rate[material] * 100 / 850
        return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))

    pivot = [cost(m, PI * 12 * d**2) for m, d in product(*OPTIONS['pivot'])]
    output = [cost(m, PI * Decimal('7.5') * d**2) for m, d in product(*OPTIONS['output'])]
    cheeks = [cost(m, s * (45*u + 82*v + 109*w))
              for m, s, u, v, w in product(*OPTIONS['cheeks'])]
    common = Counter(2000 + x + y + z for x, y, z in product(pivot, output, cheeks))
    points = sorted(common)
    prefix = [0, *accumulate(common[x] for x in points)]

    # The arm and pad share a geometric dimension and must be counted together.
    paired = {m: Counter() for m in OPTIONS['arm'][0]}
    for p in OPTIONS['pad'][1]:
        pad = [cost(m, 6600*p) for m in OPTIONS['pad'][0]]
        for m, t, a, b, c, d in product(*OPTIONS['arm']):
            if d + 2*p > 60:
                continue
            volume = Decimal(t * (111*a + 178*b + 147*c + 120*d + 120*(30-p))) / 2
            arm = cost(m, volume)
            for value in pad:
                paired[m][value + arm] += 1

    def under(hist, cap):
        return sum(n * prefix[bisect_right(points, cap*100 - value)] for value, n in hist.items())

    all_pairs = sum(paired.values(), Counter())
    return dict(count=prod(len(opts) for row in OPTIONS.values() for opts in row),
                compatible=sum(all_pairs.values())*prefix[-1], feasible=under(all_pairs, 100),
                by_arm={k: under(hist, 100) for k, hist in paired.items()},
                minimum=(min(all_pairs) + min(points))/100,
                maximum=(max(all_pairs) + max(points))/100,
                thresholds={str(t): under(all_pairs, t) for t in (80, 90, 95, 100, 105, 110, 120)})


if __name__ == '__main__':
    saved = json.loads(Path('results/catalogue.json').read_text(encoding='utf-8'))
    actual = recount()
    for key, value in actual.items():
        if saved[key] != value:
            raise ValueError(f'Catalogue mismatch for {key}: {saved[key]} != {value}')
    print(json.dumps(actual, indent=2))
