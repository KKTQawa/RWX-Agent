import json, sys
sys.path.insert(0, '.')
from train_hardupv4 import NormalizedCodec
c = NormalizedCodec('params_Hardupv4.json')
lines = []
lines.append('dim=%d knobs=%d group=%s' % (c.dim, len(c.knobs), [(g.name, g.dim, g.total, g.theta) for g in c.groups]))
for i, k in enumerate(c.knobs):
    lo, hi, init = k.grid()
    lines.append('%3d  %-46s %-5s step=%-5g grid=[%g,%g] init=%g' % (i, k.label, k.kind, k.step, lo, hi, init))
lines.append('--- weights 77..122 ---')
for j, n in enumerate(c.active):
    lines.append('%3d  %s' % (77 + j, n))
open('dims_dump.txt', 'w', encoding='utf-8').write('\n'.join(lines))
print('ok', len(lines))
