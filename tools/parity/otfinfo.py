import os

from otftotfm import damaged

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LTEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
OTFS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/opentype')
TTFS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/truetype')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_query', {}, ['x.otf'], {})
    yield ('two_queries', {}, ['-s', '-f', 'x.otf'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['-i', 'no_such.otf'], {})

    tmf = os.path.join(LTEST, 'texmfhome.otf')
    ant = os.path.join(LTEST, 'antpolt-regular.otf')
    fon = os.path.join(LTEST, 'FonetikaDaniaIwonaeBold.ttf')

    for flag, label in [
        ('-s', 'scripts'), ('-f', 'features'), ('-z', 'size'),
        ('-p', 'psname'), ('-a', 'family'), ('-v', 'fver'),
        ('-i', 'info'), ('-g', 'glyphs'), ('-t', 'tables'),
        ('-u', 'unicode'), ('--variable', 'var'),
    ]:
        yield (f'tmf_{label}', {}, [flag, tmf], {})
        yield (f'ant_{label}', {}, [flag, ant], {})
        yield (f'fon_{label}', {}, [flag, fon], {})

    yield ('tmf_dump_post', {}, ['-T', 'post', tmf], {})
    yield ('tmf_dump_missing', {}, ['-T', 'XXXX', tmf], {})
    yield ('ant_script_cyrl', {}, ['--script=cyrl', '-f', ant], {})
    yield ('ant_script_latn_plk', {}, ['--script=latn.PLK', '-f', ant], {})
    yield ('multi_file_info', {}, ['-i', tmf, ant], {})
    yield ('multi_file_tables', {}, ['-t', tmf, fon], {})
    yield ('quiet_missing', {}, ['-q', '-i', 'no_such.otf'], {})

    # System variable font if present
    sfns = '/System/Library/Fonts/SFNS.ttf'
    if os.path.exists(sfns):
        yield ('sfns_var', {}, ['--variable', sfns], {})
        yield ('sfns_info', {}, ['-i', sfns], {})
        yield ('sfns_tables', {}, ['-t', sfns], {})
        yield ('sfns_scripts', {}, ['-s', sfns], {})
        yield ('sfns_features', {}, ['-f', sfns], {})

    tnr = '/System/Library/Fonts/Supplemental/Times New Roman.ttf'
    if os.path.exists(tnr):
        yield ('tnr_glyphs', {}, ['-g', tnr], {})
        yield ('tnr_unicode', {}, ['-u', tnr], {})
        yield ('tnr_info', {}, ['-i', tnr], {})

    # Broken/corrupt inputs
    yield ('corrupt_small', {'bad.otf': b'1234'}, ['-i', 'bad.otf'], {})
    yield ('bad_magic', {'bad.otf': b'1234567890123456'}, ['-i', 'bad.otf'], {})
    for flag, font, table, at, data in (
        ('-s', ant, b'GSUB', 11, b'\x01'), ('-f', ant, b'GSUB', 12, b'\x40'),
        ('-u', ant, b'cmap', 4, b'\x00\x07'), ('-u', ant, b'cmap', 2, b'\xff'), ('-g', fon, b'post', 34, b'\xff\xff'),
        ('-i', fon, b'name', 4, b'\xff'), ('-i', fon, b'OS/2', 0, b'\x07'), ('-p', ant, b'name', 0, b'\x01'), ('-z', ant, b'OS/2', 0, b'\x00\x05'),
    ):
        yield (f'damaged{flag}_{table.decode()[:4].replace("/", "")}_{at}', {'bad.otf': damaged(font, table, at, data)}, [flag, 'bad.otf'], {})
