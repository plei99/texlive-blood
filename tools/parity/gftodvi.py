"""GFtoDVI: proof-mode and normal GF fonts, labels/rules/titles, overflow offset, CLI options."""
import os
from fonts import read, WEB
from pktype import INPUTS


def cases():
    cmr = read(os.path.join(WEB, 'tests/cmr10.600gf'))
    env_gray = {'TFMFONTS': os.path.join(WEB, 'tests') + ':'}
    yield 'upstream-cmr10', {'cmr10.600gf': cmr}, ['cmr10.600gf'], env_gray
    yield 'upstream-cmr10-v', {'cmr10.600gf': cmr}, ['-verbose', 'cmr10.600gf'], env_gray
    yield 'upstream-cmr10-off', {'cmr10.600gf': cmr}, ['-overflow-label-offset=100.5', 'cmr10.600gf'], env_gray
    yield 'missing-gray-tfm', {'cmr10.600gf': cmr}, ['cmr10.600gf'], {}
    if os.path.isdir(INPUTS):
        for fn in ('logo10.2602gf', 'cmr10.2602gf', 'cmex10.2602gf', 'logo10.600gf', 'cmbx10.600gf', 'cmtt10.600gf'):
            p = os.path.join(INPUTS, fn)
            if os.path.exists(p):
                data = read(p)
                yield 'real-' + fn, {fn: data}, ['-verbose', fn], env_gray
        # Test default .2602gf extension resolution
        p = os.path.join(INPUTS, 'logo10.2602gf')
        if os.path.exists(p):
            yield 'default-ext-logo10', {'logo10.2602gf': read(p)}, ['logo10'], env_gray
            yield 'overflow-zero', {'logo10.2602gf': read(p)}, ['-overflow-label-offset=0', 'logo10.2602gf'], env_gray
    # Error cases
    yield 'bad-pre', {'b.gf': b'\x00\x83\x00'}, ['b.gf'], env_gray
    yield 'bad-id', {'b.gf': b'\xf7\x82\x00'}, ['b.gf'], env_gray
    p_logo = os.path.join(INPUTS, 'logo10.2602gf')
    if os.path.exists(p_logo):
        d_logo = read(p_logo)
        yield 'bad-mid-flush', {'logo10.2602gf': d_logo[:2489] + b'\xf3' + d_logo[2489:]}, ['logo10'], env_gray
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch.gf'], ['-verbose', 'nosuch.gf']):
        yield 'args-' + '_'.join(a), {}, a, env_gray
