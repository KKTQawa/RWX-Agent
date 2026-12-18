import sys, math
sys.path.insert(0, '.')
from train_hardupv4 import NormalizedCodec
c = NormalizedCodec('params_Hardupv4.json')
sigma = 0.06
rows = []
for i, k in enumerate(c.knobs):
    lo, hi, init = k.grid()
    n = hi - lo + 1
    if n <= 1:
        rows.append((0.0, i, n, k.label)); continue
    w = 1.0 / (n - 1)                      # cell width in normalized units
    p = 2 * (1 - 0.5 * (1 + math.erf((w / 2) / (sigma * math.sqrt(2)))))   # P(cross a boundary)
    rows.append((p, i, n, k.label))
rows.sort()
dead = [r for r in rows if r[2] > 1 and r[0] * 18 < 1]
print('sigma=%.2f, 18 samples/generation' % sigma)
print('dims with <1 expected boundary crossing per generation: %d/77' % len(dead))
print('dims with <0.1: %d/77' % sum(1 for r in rows if r[2] > 1 and r[0] * 18 < 0.1))
print()
print('%-4s %6s %8s %10s  %s' % ('idx', 'cells', 'cell_w', 'P(step)', 'label'))
for p, i, n, lab in rows[:14]:
    print('%-4d %6d %8.3f %10.4f  %s' % (i, n, 1.0 / max(n - 1, 1), p, lab))
print()
ok = [r for r in rows if r[0] * 18 >= 1]
print('well-explored dims (>=1 crossing/gen): %d' % len(ok))
