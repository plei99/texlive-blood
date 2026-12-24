"""VFtoVP: virtual fonts of the distribution, whole and damaged."""
from fonts import *


def pair(p):
    t = p.replace('/vf/', '/tfm/')[:-3] + '.tfm'
    return {'f.vf': read(p), 'f.tfm': read(t)} if os.path.exists(t) else None


def cases():
    fonts = [p for p in pick('vf/**/*.vf', 250) if pair(p)]
    for i, p in enumerate(fonts):
        yield 'font-' + os.path.basename(p), pair(p), [['f'], ['-verbose', 'f.vf', 'f.tfm', 'o'], ['-charcode-format=octal', 'f', 'f']][i % 3], {}
    for i, p in enumerate(fonts[::12]):
        f = pair(p)
        for j, b in enumerate(damaged(f['f.vf'], i, 30)):
            yield 'bad-%s-%d' % (os.path.basename(p), j), dict(f, **{'f.vf': b}), ['f', 'f', 'o'], {}
    for i in range(5):
        yield 'tiny-%d' % i, {'f.vf': bytes([247, 202, 9, 0, 0][:i]), 'f.tfm': read(pick('tfm/**/cmr10.tfm', 1)[0])}, ['f'], {}
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['nosuch'], ['-verbose', 'ptmr7t'], ['ptmr7t', 'nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
