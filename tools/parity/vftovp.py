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
    cmr = read(pick('tfm/**/cmr10.tfm', 1)[0])
    hdr = cmr[24:32]
    # Two short packets: char 0 has truncated right1 (143) reading next packet's first byte (191 = -65); char 1 has 0-length packet at EOF.
    vf_prem = bytes([247, 202, 0]) + hdr + bytes([1, 0, 0, 0, 0, 143, 1, 1, 0, 0, 0, 191, 248, 248])
    vf_eof0 = bytes([247, 202, 0]) + hdr + bytes([0, 0, 0])
    yield 'premature-packet-next-byte', {'f.vf': vf_prem, 'f.tfm': cmr}, ['f', 'f', 'o'], {}
    yield 'empty-packet-eof', {'f.vf': vf_eof0, 'f.tfm': cmr}, ['f', 'f', 'o'], {}
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['nosuch'], ['-verbose', 'ptmr7t'], ['ptmr7t', 'nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
