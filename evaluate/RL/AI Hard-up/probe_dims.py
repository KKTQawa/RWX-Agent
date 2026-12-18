import json, sys
sys.path.insert(0, '.')
from rlkit.params import ParamCodec
from train_hardupv4 import NormalizedCodec
c = NormalizedCodec('params_Hardupv4.json')
print('dim', c.dim, 'knobs', len(c.knobs), 'groups', [(g.name, g.dim, round(g.total,2), g.theta) for g in c.groups])
reads = {}
for i, k in enumerate(c.knobs):
    reads.setdefault(k.path[0] if len(k.path) > 1 else k.path[0], []).append(i)
print('sections:', [(s, len(v), v[0], v[-1]) for s, v in reads.items()])
print()
for i, k in enumerate(c.knobs):
    lo, hi, init = k.grid()
    print('%3d %-52s %-5s step=%-6g grid=[%g,%g] init=%g' % (i, k.label, k.kind, k.step, lo, hi, init))
print()
print('weights 77..122 ->')
for j, n in enumerate(c.active):
    print('%3d %s  max=10 floor=0.01' % (77 + j, n))
