import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LTEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
T1S = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/type1')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.pfb'], {})
    yield ('empty_file', {'empty.pfb': b''}, ['empty.pfb'], {})

    uhv = os.path.join(LTEST, 'uhvrrc8a.pfb')
    uhv_dl = os.path.join(LTEST, 'uhv_dl.pfb')
    yield ('uhv_dl_grid', {}, [uhv_dl, '-o', 'dl.ps'], {})
    yield ('uhv_grid', {}, [uhv, '-o', 'uhv.ps'], {})
    yield ('uhv_smoke', {}, ['-s', '-g', 'A a j uni*', uhv, '-o', 'smoke.ps'], {})
    yield ('uhv_glob', {}, ['-g', 'A* [a-c]', uhv], {})
    yield ('uhv_no_match', {}, ['-g', 'NoSuchGlyph*', uhv], {})
    yield ('multi_font', {}, ['-g', 'space .notdef j uni0237', uhv, uhv_dl], {})

    for rel, label in [
        ('public/amsfonts/cm/cmr10.pfb', 'cmr10'),
        ('urw/times/utmr8a.pfb', 'utmr8a'),
    ]:
        p = os.path.join(T1S, rel)
        if os.path.exists(p):
            yield (f'{label}_grid', {}, [p, '-o', f'{label}.ps'], {})
            yield (f'{label}_smoke', {}, ['-s', '-g', 'A g j zero', p, '-o', f'{label}_s.ps'], {})

    # damaged fonts: charstrings without an end, blend and unknown commands, NULs and bytes that are not UTF-8 in names, a second glyph of a name
    with open(uhv, 'rb') as f:
        pfb = f.read()
    for at, byte in ((8370, 0), (21365, 0), (11748, 255), (300, 255)):
        yield (f'damaged_{at}_{byte}', {'bad.pfb': pfb[:at] + bytes([byte]) + pfb[at + 1:]}, ['bad.pfb', '-o', 'out.ps'], {})
    yield ('cut', {'bad.pfb': pfb[:9000]}, ['bad.pfb', '-o', 'out.ps'], {})
    yield ('two_damaged', {'bad.pfb': pfb[:9000]}, ['-g', 'space A', 'bad.pfb', uhv, '-o', 'out.ps'], {})
