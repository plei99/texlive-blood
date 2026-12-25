"""GFtoPK: real GF fonts, proof-mode GF, verbose mode, error cases, and CLI options."""
import os
from fonts import read, WEB
from pktype import INPUTS


def cases():
    cmr = read(os.path.join(WEB, 'tests/cmr10.600gf'))
    yield 'upstream-cmr10', {'cmr10.600gf': cmr}, ['cmr10.600gf'], {}
    yield 'upstream-cmr10-v', {'cmr10.600gf': cmr}, ['-verbose', 'cmr10.600gf', 'out.pk'], {}
    if os.path.isdir(INPUTS):
        for fn in sorted(os.listdir(INPUTS)):
            if fn.endswith('gf') and not fn.endswith('8000gf'):
                data = read(os.path.join(INPUTS, fn))
                yield 'real-' + fn, {fn: data}, [fn], {}
                yield 'real-v-' + fn, {fn: data}, ['-verbose', fn, 'out.pk'], {}
    # Error cases
    yield 'bad-pre', {'b.gf': b'\x00\x83\x00'}, ['b.gf'], {}
    yield 'bad-id', {'b.gf': b'\xf7\x82\x00'}, ['b.gf'], {}
    yield 'bad-short', {'b.gf': b'\xf7\x83\x00\xdf\xdf'}, ['b.gf'], {}
    yield 'bad-223', {'b.gf': b'\xf7\x83' + b'\xdf' * 20}, ['b.gf'], {}
    yield 'bad-sig-id', {'b.gf': cmr[:-10] + b'\x00' * 6 + b'\xdf\xdf\xdf\xdf'}, ['b.gf'], {}
    # Regression: xxx4 with negative signed 32-bit length (MSB >= 0x80) skips 0 bytes
    yield 'neg-xxx4', {'b.gf': cmr[:20] + b'\xf2\xdf\x20\x00\x00' + cmr[20:]}, ['b.gf'], {}
    for a in ([], ['a', 'b', 'c'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch.gf'], ['-verbose', 'nosuch.gf']):
        yield 'args-' + '_'.join(a), {}, a, {}
