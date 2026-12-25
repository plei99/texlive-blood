"""DVIcopy: plain and virtual-font DVIs, page selection, magnification, stdout/file modes, errors."""
import os
from fonts import read, WEB

TESTS = os.path.join(WEB, 'tests')


def cases():
    story = read(os.path.join(TESTS, 'story.dvi'))
    pagenum = read(os.path.join(TESTS, 'pagenum.dvi'))
    pplr = read(os.path.join(TESTS, 'pplr.dvi'))
    ptmr = read(os.path.join(TESTS, 'ptmr.dvi'))
    env_vf = {'TFMFONTS': TESTS + ':', 'VFFONTS': TESTS + ':'}

    yield 'story-file', {'story.dvi': story}, ['story', 'out'], {}
    yield 'story-stdout', {'story.dvi': story}, ['story.dvi'], {}
    yield 'story-mag', {'story.dvi': story}, ['-magnification=1200', 'story', 'out.dvi'], {}
    yield 'pplr-vf-file', {'pplr.dvi': pplr}, ['pplr.dvi', 'out.dvi'], env_vf
    yield 'pplr-vf-stdout', {'pplr.dvi': pplr}, ['pplr.dvi'], env_vf
    yield 'ptmr-vf-file', {'ptmr.dvi': ptmr}, ['ptmr.dvi', 'out.dvi'], env_vf
    yield 'ptmr-vf-mag', {'ptmr.dvi': ptmr}, ['-magnification=800', 'ptmr', 'out'], env_vf
    yield 'pagenum-all', {'pagenum.dvi': pagenum}, ['pagenum', 'out'], {'TFMFONTS': TESTS + ':'}
    yield 'pagenum-start', {'pagenum.dvi': pagenum}, ['-page-start=*.*.2', 'pagenum', 'out'], {'TFMFONTS': TESTS + ':'}
    yield 'pagenum-max1', {'pagenum.dvi': pagenum}, ['-max-pages=1', 'pagenum', 'out'], {'TFMFONTS': TESTS + ':'}
    yield 'pagenum-start-max', {'pagenum.dvi': pagenum}, ['-page-start=1', '-max-pages=2', 'pagenum', 'out'], {'TFMFONTS': TESTS + ':'}
    yield 'pagenum-miss', {'pagenum.dvi': pagenum}, ['-page-start=99', 'pagenum', 'out'], {'TFMFONTS': TESTS + ':'}
    # Error cases
    yield 'bad-pre', {'b.dvi': b'\x00' * 60}, ['b.dvi', 'out.dvi'], {}
    yield 'bad-trunc', {'b.dvi': story[:30]}, ['b.dvi', 'out.dvi'], {}
    yield 'bad-trunc-stdout', {'b.dvi': story[:30]}, ['b.dvi'], {}
    yield 'bad-trunc-quad', {'b.dvi': story[:13]}, ['b.dvi', 'out.dvi'], {}
    yield 'bad-trunc-50', {'b.dvi': story[:50]}, ['b.dvi', 'out.dvi'], {}
    for a in (['a', 'b', 'c'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch'],
              ['-page-start=abc', 'nosuch'], ['-page-start=1.2.3.4.5.6.7.8.9.10.11', 'nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
