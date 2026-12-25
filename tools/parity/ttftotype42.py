import os

from otftotfm import damaged

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LTEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
TTFS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/truetype/public')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.ttf'], {})
    yield ('empty_file', {'empty.ttf': b''}, ['empty.ttf'], {})

    fon = os.path.join(LTEST, 'FonetikaDaniaIwonaeBold.ttf')
    yield ('fon_stdout', {}, [fon], {})
    yield ('fon_out', {}, [fon, 'out.t42'], {})
    yield ('fon_o', {}, ['-o', 'out.t42', fon], {})

    # Reject CFF OTF
    ant = os.path.join(LTEST, 'antpolt-regular.otf')
    yield ('reject_cff', {}, [ant], {})

    marvosym = os.path.join(TTFS, 'marvosym/marvosym.ttf')
    if os.path.exists(marvosym):
        yield ('marvosym', {}, [marvosym, 'marvosym.t42'], {})

    mpchess = os.path.join(TTFS, 'mpchess/mpchessfont.ttf')
    if os.path.exists(mpchess):
        yield ('mpchess', {}, [mpchess, 'mpchess.t42'], {})

    tnr = '/System/Library/Fonts/Supplemental/Times New Roman.ttf'
    if os.path.exists(tnr):
        yield ('sys_tnr', {}, [tnr, 'tnr.t42'], {})

    # Broken inputs
    yield ('bad_magic', {'bad.ttf': b'not a font at all'}, ['bad.ttf'], {})
    with open(fon, 'rb') as f:
        yield ('no_cmap', {'bad.ttf': f.read().replace(b'cmap', b'cmaq', 1)}, ['bad.ttf'], {})
    for table, at, data in ((b'cmap', 4, b'\x00\x07'), (b'post', 34, b'\xff\xff'), (b'loca', 80, b'\xff\xff\x00'), (b'maxp', 4, b'\x00\x05'), (b'name', 4, b'\xff')):
        yield (f'damaged_{table.decode()}', {'bad.ttf': damaged(fon, table, at, data)}, ['bad.ttf'], {})
