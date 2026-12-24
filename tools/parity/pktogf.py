"""PKtoGF: real PK fonts, synthetic packet variants, verbose mode, and CLI options."""
import os
from fonts import read, WEB
from pktype import synthetic_pks, INPUTS


def cases():
    cmr = read(os.path.join(WEB, 'tests/cmr10.pk'))
    yield 'upstream-cmr10', {'cmr10.pk': cmr}, ['cmr10.pk'], {}
    yield 'upstream-cmr10-v', {'cmr10.pk': cmr}, ['-verbose', 'cmr10.pk', 'out.600gf'], {}
    if os.path.isdir(INPUTS):
        for fn in sorted(os.listdir(INPUTS)):
            if fn.endswith('pk') and not fn.endswith('8000pk'):
                data = read(os.path.join(INPUTS, fn))
                yield 'real-' + fn, {fn: data}, [fn], {}
                yield 'real-v-' + fn, {fn: data}, ['-verbose', fn, 'out.gf'], {}
    for name, data in synthetic_pks():
        if name in ('syn-more-bits', 'syn-dup-repeat'):
            continue
        yield name, {'t.pk': data}, ['-verbose', 't.pk', 't.gf'], {}
    for a in ([], ['a', 'b', 'c'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch.pk'], ['-verbose', 'nosuch.pk']):
        yield 'args-' + '_'.join(a), {}, a, {}
