"""upDVItype (and pdvitype): standard, pTeX, upTeX, OFM/JFM DVIs, all options, errors."""
import os
from fonts import read, WEB

UPTESTS = os.path.join(WEB, 'uptexdir/tests')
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
    yield 'pagenum-max1', {'pagenum.dvi': pagenum}, ['-max-pages=1', 'pagenum'], {}
    yield 'pagenum-miss', {'pagenum.dvi': pagenum}, ['-page-start=99', 'pagenum'], {}
    yield 'pplr', {'pplr.dvi': pplr}, ['pplr.dvi'], {'TFMFONTS': TESTS + ':'}
    yield 'ptmr', {'ptmr.dvi': ptmr}, ['ptmr.dvi'], {'TFMFONTS': TESTS + ':'}

    env_up = {'TFMFONTS': UPTESTS + ':' + TESTS + ':'}
    for enc in ('utf8', 'jis', 'euc', 'sjis'):
        for doc in ('ptex3', 'ptex4'):
            p = os.path.join(UPTESTS, doc + '.dvi')
            if os.path.exists(p):
                yield f'{doc}-{enc}', {doc + '.dvi': read(p)}, [f'-kanji={enc}', doc + '.dvi'], env_up
    for doc in ('uptex3', 'uptex4', 'uptex5'):
        p = os.path.join(UPTESTS, doc + '.dvi')
        if os.path.exists(p):
            yield f'{doc}-default', {doc + '.dvi': read(p)}, [doc + '.dvi'], env_up
            yield f'{doc}-lvl1', {doc + '.dvi': read(p)}, ['-output-level=1', doc + '.dvi'], env_up
            yield f'{doc}-opcodes', {doc + '.dvi': read(p)}, ['-show-opcodes', doc + '.dvi'], env_up

    # Error cases
    yield 'bad-pre', {'b.dvi': b'\x00' * 60}, ['b.dvi'], {}
    yield 'bad-short', {'b.dvi': story[:30]}, ['b.dvi'], {}
    yield 'bad-sig', {'b.dvi': story[:-1] + b'\x01'}, ['b.dvi'], {}
    # High-byte preamble comment testing putc2 UTF-8 handling in upDVItype.
    yield 'pre-high-bytes', {'b.dvi': story[:15] + b'\xdf\xdf\xdf' + story[18:]}, ['b.dvi'], {}
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch'],
              ['-output-level=5', 'nosuch'], ['-page-start=abc', 'nosuch'],
              ['-page-start=1.2.3.4.5.6.7.8.9.10.11', 'nosuch'], ['-kanji=bad', 'nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
