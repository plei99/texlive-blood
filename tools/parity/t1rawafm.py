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
    uhv_re = os.path.join(LTEST, 'uhv_re.pfa')
    uhv_dl = os.path.join(LTEST, 'uhv_dl.pfb')
    yield ('uhv_stdout', {}, [uhv], {})
    yield ('uhv_out', {}, [uhv, 'out.afm'], {})
    yield ('uhv_opt_o', {}, ['-o', 'out.afm', uhv], {})
    yield ('uhv_re_pfa', {}, [uhv_re], {})
    yield ('uhv_dl', {}, [uhv_dl], {})

    for rel, label in [
        ('public/amsfonts/cm/cmr10.pfb', 'cmr10'),
        ('public/amsfonts/cm/cmsy10.pfb', 'cmsy10'),
        ('public/lm/lmr10.pfb', 'lmr10'),
        ('urw/helvetic/uhvr8a.pfb', 'uhvr8a'),
        ('urw/times/utmr8a.pfb', 'utmr8a'),
    ]:
        p = os.path.join(T1S, rel)
        if os.path.exists(p):
            yield (label, {}, [p, f'{label}.afm'], {})

    # damaged fonts: charstrings without an end, blend and unknown commands, NULs and bytes that are not UTF-8 in names, a second glyph of a name
    with open(uhv, 'rb') as f:
        pfb = f.read()
    for at, byte in ((9158, 40), (300, 255), (5229, 0), (8370, 0)):
        yield (f'damaged_{at}_{byte}', {'bad.pfb': pfb[:at] + bytes([byte]) + pfb[at + 1:]}, ['bad.pfb'], {})
    yield ('cut', {'bad.pfb': pfb[:9000]}, ['bad.pfb'], {})
