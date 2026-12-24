"""odvitype: upstream omegaware tests (OFM level 0 & 1, TFM), output levels, page-start, options, errors."""
import os
from run import ROOT

OTESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')
W2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    env = {'OFMFONTS': OTESTS, 'TFMFONTS': f'{OTESTS}:{W2C}'}
    dvi0 = read(os.path.join(OTESTS, 'ofontd0.dvi'))
    yield 'upstream-ofontd0', {'ofontd0.dvi': dvi0}, ['ofontd0'], env
    for lvl in ('0', '1', '2', '3', '4'):
        yield f'ofontd0-lvl{lvl}', {'ofontd0.dvi': dvi0}, [f'-output-level={lvl}', 'ofontd0'], env
    yield 'ofontd0-opcodes', {'ofontd0.dvi': dvi0}, ['-show-opcodes', 'ofontd0'], env
    yield 'ofontd0-dpi-mag', {'ofontd0.dvi': dvi0}, ['-dpi=600', '-magnification=1200', 'ofontd0'], env
    yield 'ofontd0-max-pages', {'ofontd0.dvi': dvi0}, ['-max-pages=1', 'ofontd0'], env
    if os.path.exists(os.path.join(W2C, 'pagenum.dvi')):
        pn = read(os.path.join(W2C, 'pagenum.dvi'))
        yield 'pagenum-all', {'pagenum.dvi': pn}, ['pagenum'], env
        yield 'pagenum-start', {'pagenum.dvi': pn}, ['-page-start=*.*.2', '-max-pages=1', 'pagenum'], env
    yield 'err-short', {'bad.dvi': b'\xf7\x02'}, ['bad'], env
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-output-level=9', 'a'], ['-page-start=abc', 'a'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
