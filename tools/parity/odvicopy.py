"""odvicopy: upstream odvicopy.test (straight copy, OVF/VF expansion, page-start, mag, errors, CLI)."""
import os
from run import ROOT

OTESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')
W2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    dvi0 = read(os.path.join(OTESTS, 'ofontd0.dvi'))
    env_no_vf = {'OFMFONTS': OTESTS, 'TFMFONTS': f'{OTESTS}:{W2C}', 'OVFFONTS': '.', 'VFFONTS': '.'}
    yield 'upstream-straight', {'ofontd0.dvi': dvi0}, ['ofontd0', 'out.dvi'], env_no_vf
    yield 'upstream-stdout', {'ofontd0.dvi': dvi0}, ['ofontd0'], env_no_vf

    # With ofontv[4-6] VF/OVF
    vf_v = {'ofontd0.dvi': dvi0}
    for fn in sorted(os.listdir(OTESTS)):
        if fn.startswith('ofontv') and fn.endswith('vf'):
            vf_v[fn] = read(os.path.join(OTESTS, fn))
    yield 'upstream-vf-v', vf_v, ['ofontd0', 'out.dvi'], env_no_vf

    # With all ofontr + ofontv VF/OVF
    vf_all = dict(vf_v)
    for fn in sorted(os.listdir(OTESTS)):
        if fn.startswith('ofontr') and fn.endswith('vf'):
            vf_all[fn] = read(os.path.join(OTESTS, fn))
    yield 'upstream-vf-all', vf_all, ['ofontd0', 'out.dvi'], env_no_vf
    yield 'upstream-mag', vf_all, ['-magnification=1200', 'ofontd0', 'out.dvi'], env_no_vf

    if os.path.exists(os.path.join(W2C, 'pagenum.dvi')):
        pn = read(os.path.join(W2C, 'pagenum.dvi'))
        yield 'pagenum-sel', {'pagenum.dvi': pn}, ['--p=*.*.2', '--max=1', 'pagenum.dvi', 'out.dvi'], env_no_vf

    yield 'err-bad-dvi', {'bad.dvi': b'\x00\x01\x02'}, ['bad.dvi', 'out.dvi'], env_no_vf
    yield 'err-bad-dvi-stdout', {'bad.dvi': b'\x00\x01\x02'}, ['bad.dvi'], env_no_vf
    for a in (['--help'], ['--version'], ['a', 'b', 'c'], ['-bogus'], ['nosuch', 'out.dvi']):
        yield 'args-' + '_'.join(a), {}, a, env_no_vf
