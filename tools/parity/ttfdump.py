import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TDIR = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/ttfdump/tests')
TTFS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/truetype/public')


def rd(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    yield ('no_args', {}, [], {})
    yield ('help', {}, ['-h'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing', {}, ['no_such_font.ttf'], {})

    fonetika = rd(os.path.join(TDIR, 'FonetikaDaniaIwonaeRegular.ttf'))
    bad_otf = rd(os.path.join(TDIR, 'bad.otf'))
    texmf_otf = rd(os.path.join(TDIR, 'texmfhome.otf'))
    test_ttc = rd(os.path.join(TDIR, 'test.ttc'))

    # All 8 upstream ttfdump.test cases
    yield ('up_glyf1', {'FonetikaDaniaIwonaeRegular.ttf': fonetika}, ['-t', 'glyf', '-g', '1', '-o', 'out.glyf', 'FonetikaDaniaIwonaeRegular.ttf'], {})
    yield ('up_gpos', {'FonetikaDaniaIwonaeRegular.ttf': fonetika}, ['-t', 'GPOS', '-o', 'out.gpos', 'FonetikaDaniaIwonaeRegular.ttf'], {})
    yield ('up_gsub', {'FonetikaDaniaIwonaeRegular.ttf': fonetika}, ['-t', 'GSUB', '-o', 'out.gsub', 'FonetikaDaniaIwonaeRegular.ttf'], {})
    yield ('up_head', {'FonetikaDaniaIwonaeRegular.ttf': fonetika}, ['-t', 'head', 'FonetikaDaniaIwonaeRegular.ttf'], {})
    yield ('up_os2_otf', {'texmfhome.otf': texmf_otf}, ['-t', 'OS/2', 'texmfhome.otf'], {})
    yield ('up_os2_bad', {'bad.otf': bad_otf}, ['-t', 'OS/2', 'bad.otf'], {})
    yield ('up_ttc_gasp0', {'test.ttc': test_ttc}, ['-t', 'gasp', '-c', '0', 'test.ttc'], {})
    yield ('up_ttc_maxp1', {'test.ttc': test_ttc}, ['-t', 'maxp', '-c', '1', 'test.ttc'], {})

    # Full dumps and individual tables
    yield ('fonetika_full', {'f.ttf': fonetika}, ['f.ttf'], {})
    yield ('fonetika_eager_eof', {'f.ttf': fonetika[:3000]}, ['-t', 'head', 'f.ttf'], {})
    yield ('bad_otf_nonascii_tag', {'bad.otf': bad_otf[:12] + b'\xddqx ' + bad_otf[16:]}, ['-t', 'OS/2', 'bad.otf'], {})
    yield ('ttc_glyf_late_eof', {'test.ttc': test_ttc[:12000]}, ['-c', '0', 'test.ttc'], {})
    yield ('fonetika_no_glyf', {'f.ttf': fonetika}, ['-g', 'x', 'f.ttf'], {})
    yield ('ttc_full_0', {'test.ttc': test_ttc}, ['-c', '0', 'test.ttc'], {})
    yield ('ttc_oob', {'test.ttc': test_ttc}, ['-c', '5', 'test.ttc'], {})
    yield ('otf_full', {'texmfhome.otf': texmf_otf}, ['texmfhome.otf'], {})
    for tab in ['cmap', 'hhea', 'hmtx', 'loca', 'maxp', 'name', 'post', 'OS/2', 'cvt', 'gasp']:
        yield (f'fonetika_{tab.replace("/", "_")}', {'f.ttf': fonetika}, ['-t', tab, 'f.ttf'], {})

    marvosym = os.path.join(TTFS, 'marvosym/marvosym.ttf')
    if os.path.exists(marvosym):
        yield ('marvosym_full', {}, [marvosym], {})
        yield ('marvosym_kpse', {}, ['-t', 'head', 'marvosym.ttf'], {})

    # System font with kern, hdmx, LTSH, VDMX, GPOS, GSUB, composite glyphs
    tnr = '/System/Library/Fonts/Supplemental/Times New Roman.ttf'
    if os.path.exists(tnr):
        for tab in ['head', 'hhea', 'hmtx', 'maxp', 'name', 'post', 'OS/2', 'cvt', 'gasp', 'kern', 'LTSH', 'VDMX', 'GPOS', 'GSUB']:
            yield (f'tnr_{tab.replace("/", "_")}', {}, ['-t', tab, tnr], {})
        yield ('tnr_glyf_comp', {}, ['-t', 'glyf', '-g', '131', tnr], {})
