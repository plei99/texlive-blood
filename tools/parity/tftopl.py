"""TFtoPL: metric files of all kinds, whole and damaged."""
import os
from fonts import *


def cases(japanese=False):
    for p in pick('tfm/**/*.tfm', 250):
        n = os.path.basename(p)
        yield 'font-' + n, {'f.tfm': read(p)}, ['f.tfm'], {}
        yield 'octal-' + n, {'f.tfm': read(p)}, ['-charcode-format=octal', 'f', 'out'], {}
    for n in ('cmr10', 'cmex10', 'cmsy10', 'cmtt10', 'ptmr8t', 'min10', 'tmin10'):
        yield 'found-' + n, {}, ['-verbose', '--charcode-format=ascii', n], {}
    for n, seed in (('cmr10', 1), ('cmex10', 2), ('cmsy10', 3), ('ecrm1000', 4)) + ((('min10', 5), ('upjisr-h', 6), ('tmin10', 7)) if japanese else ()):
        data = read(pick('tfm/**/%s.tfm' % n, 1)[0])
        for i, b in enumerate(damaged(data, seed, 150)):
            yield 'bad-%s-%d' % (n, i), {'f.tfm': b}, ['f'] + (['-verbose'] if i % 4 == 0 else []), {}
    for i in range(8):
        yield 'tiny-%d' % i, {'f.tfm': bytes([0, 11, 0, 1, 0, 9, 9, 9][:i])}, ['f', 'o'], {}
    yield 'zero', {'f.tfm': bytes(40)}, ['f'], {}
    # TFM with nl=1 and bchar_label word [255, 0, 0, 5] (>= nl) to test boundarychar warning line format.
    import struct
    tfm_bchar = struct.pack('>12H', 14, 2, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0) + struct.pack('>2I', 0, 10 << 20) + bytes(20) + bytes([255, 0, 0, 5])
    yield 'bad-bchar-label', {'f.tfm': tfm_bchar}, ['f'], {}
    for a in ([], ['a', 'b', 'c'], ['--help'], ['--version'], ['-foo', 'x'], ['-verb', 'nosuch'], ['-charcode-format=x', 'cmr10'], ['-charcode-format']):
        yield 'args-' + '_'.join(a), {}, a, {}
