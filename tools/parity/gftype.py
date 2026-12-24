"""GFtype: real GF fonts, proof-mode GF, mnemonics & images flags, damaged files, CLI options."""
import os
from fonts import read, WEB
from pktype import INPUTS


def cases():
    cmr = read(os.path.join(WEB, 'tests/cmr10.600gf'))
    yield 'upstream-cmr10', {'cmr10.600gf': cmr}, ['cmr10.600gf'], {}
    yield 'upstream-cmr10-m', {'cmr10.600gf': cmr}, ['-m', 'cmr10.600gf'], {}
    yield 'upstream-cmr10-i', {'cmr10.600gf': cmr}, ['-i', 'cmr10.600gf'], {}
    yield 'upstream-cmr10-mi', {'cmr10.600gf': cmr}, ['-m', '-i', 'cmr10.600gf'], {}
    if os.path.isdir(INPUTS):
        for fn in sorted(os.listdir(INPUTS)):
            if fn.endswith('gf') and not fn.endswith('8000gf') and not fn.endswith('2602gf'):
                data = read(os.path.join(INPUTS, fn))
                yield 'real-' + fn, {fn: data}, [fn], {}
                yield 'real-mi-' + fn, {fn: data}, ['-mnemonics', '-images', fn], {}
        for fn in ('logo10.2602gf', 'cmr10.2602gf'):
            p = os.path.join(INPUTS, fn)
            if os.path.exists(p):
                data = read(p)
                yield 'proof-' + fn, {fn: data}, ['-m', fn], {}
                if fn.startswith('logo'):
                    yield 'proof-i-' + fn, {fn: data}, ['-m', '-i', fn], {}
    # Error cases
    yield 'bad-pre', {'b.gf': b'\x00\x83\x00'}, ['b.gf'], {}
    yield 'bad-id', {'b.gf': b'\xf7\x82\x00'}, ['b.gf'], {}
    yield 'bad-trunc', {'b.gf': cmr[:40]}, ['b.gf'], {}
    yield 'bad-sig', {'b.gf': cmr[:-1] + b'\x01'}, ['b.gf'], {}
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch.gf']):
        yield 'args-' + '_'.join(a), {}, a, {}
