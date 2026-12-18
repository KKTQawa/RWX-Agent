import sys
sys.path.insert(0, '.')
from train_hardupv4 import NormalizedCodec
c = NormalizedCodec('params_Hardupv4.json')
single = [i for i, k in enumerate(c.knobs) if k.grid()[0] == k.grid()[1]]
cells = []
for i, k in enumerate(c.knobs):
    lo, hi, init = k.grid()
    cells.append((hi - lo + 1, i, k.label))
print('knobs', len(c.knobs), 'single-point dims', len(single))
import collections
buckets = collections.Counter()
for n, i, lab in cells:
    if n == 1: buckets['1 (dead)'] += 1
    elif n <= 4: buckets['2-4'] += 1
    elif n <= 10: buckets['5-10'] += 1
    elif n <= 30: buckets['11-30'] += 1
    elif n <= 100: buckets['31-100'] += 1
    else: buckets['>100'] += 1
print('grid cells histogram:', dict(buckets))
print('cell width >0.06 (sigma cannot cross a boundary):', sum(1 for n, i, l in cells if 1.0 / (n - 1) > 0.06 and n > 1))
print('cell width >0.03:', sum(1 for n, i, l in cells if n > 1 and 1.0 / (n - 1) > 0.03))
print()
print('fewest cells:')
for n, i, lab in sorted(cells)[:12]:
    print('  %3d  %2d cells  %s' % (i, n, lab))
