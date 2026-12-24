"""DVItype: standard DVI verification and human-readable dump."""
import os
from fonts import read, WEB

TESTS = os.path.join(WEB, 'tests')


def cases():
    story = read(os.path.join(TESTS, 'story.dvi'))
    pagenum = read(os.path.join(TESTS, 'pagenum.dvi'))
    pplr = read(os.path.join(TESTS, 'pplr.dvi'))
    ptmr = read(os.path.join(TESTS, 'ptmr.dvi'))

    for lvl in range(5):
        yield f'story-lvl{lvl}', {'story.dvi': story}, [f'-output-level={lvl}', 'story'], {}
    yield 'story-opcodes', {'story.dvi': story}, ['-show-opcodes', 'story.dvi'], {}
    yield 'story-dpi-mag', {'story.dvi': story}, ['-dpi=600.5', '-magnification=1200', 'story'], {}
    yield 'pagenum-spec', {'pagenum.dvi': pagenum}, ['--page-start=*.*.2', 'pagenum.dvi'], {}
    yield 'pagenum-p-short', {'pagenum.dvi': pagenum}, ['--p=*.*.2', 'pagenum.dvi'], {}
    yield 'pagenum-max1', {'pagenum.dvi': pagenum}, ['-max-pages=1', 'pagenum'], {}
    yield 'pagenum-miss', {'pagenum.dvi': pagenum}, ['-page-start=99', 'pagenum'], {}
    yield 'pplr', {'pplr.dvi': pplr}, ['pplr.dvi'], {'TFMFONTS': TESTS + ':'}
    yield 'ptmr', {'ptmr.dvi': ptmr}, ['ptmr.dvi'], {'TFMFONTS': TESTS + ':'}

    # Error cases
    yield 'bad-pre', {'b.dvi': b'\x00' * 60}, ['b.dvi'], {}
    yield 'bad-short', {'b.dvi': story[:30]}, ['b.dvi'], {}
    yield 'bad-sig', {'b.dvi': story[:-1] + b'\x01'}, ['b.dvi'], {}
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch'],
              ['-output-level=5', 'nosuch'], ['-page-start=abc', 'nosuch'],
              ['-page-start=1.2.3.4.5.6.7.8.9.10.11', 'nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
