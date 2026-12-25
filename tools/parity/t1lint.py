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
    uhv_re = os.path.join(LTEST, 'uhv_re.pfa')
    yield ('uhv', {}, [uhv], {})
    yield ('uhv_quiet', {}, ['-q', uhv], {})
    yield ('uhv_dl', {}, [uhv_dl], {})
    yield ('uhv_re', {}, [uhv_re], {})
    yield ('multi', {}, [uhv, uhv_dl], {})

    for rel, label in [
        ('public/amsfonts/cm/cmr10.pfb', 'cmr10'),
        ('public/amsfonts/cm/cmsy10.pfb', 'cmsy10'),
        ('public/lm/lmr10.pfb', 'lmr10'),
        ('urw/helvetic/uhvr8a.pfb', 'uhvr8a'),
        ('urw/times/utmr8a.pfb', 'utmr8a'),
        ('urw/courier/ucrr8a.pfb', 'ucrr8a'),
        ('public/tex-gyre/qhvri.pfb', 'qhvri'),
        ('public/marvosym/marvosym.pfb', 'marvosym'),
    ]:
        p = os.path.join(T1S, rel)
        if os.path.exists(p):
            yield (label, {}, [p], {})

    # Synthetic Type 1 font with BlueValues/StdHW/charstring errors & warnings
    bad_pfa = (
        b"%!FontType1-1.0: BadFont 001.000\n"
        b"11 dict begin\n"
        b"/FontName /BadFont def\n"
        b"/FontType 1 def\n"
        b"/UniqueID 99999999 def\n"
        b"/XUID [] def\n"
        b"/Encoding StandardEncoding def\n"
        b"/FontMatrix [0.001 0 0 0.001 0 0] readonly def\n"
        b"currentdict end\n"
        b"currentfile eexec\n"
    )
    # Build unencrypted private dict + charstring via lenIV -1? eexec still encrypted.
    # Instead test on a real font with known warnings/errors from texmf-dist!
    for rel, label in [
        ('public/cbfonts/grmn1000.pfb', 'grmn1000'),
        ('public/cm-super/sfrm1000.pfb', 'sfrm1000'),
    ]:
        p = os.path.join(T1S, rel)
        if os.path.exists(p):
            yield (label, {}, [p], {})

    # damaged fonts: charstrings without an end, blend and unknown commands, NULs and bytes that are not UTF-8 in names, a second glyph of a name
    with open(uhv, 'rb') as f:
        pfb = f.read()
    for at, byte in ((8370, 0), (21365, 0), (11748, 255), (17368, 255), (8079, 255), (9158, 40), (300, 255), (5229, 0)):
        yield (f'damaged_{at}_{byte}', {'bad.pfb': pfb[:at] + bytes([byte]) + pfb[at + 1:]}, ['bad.pfb'], {})
    yield ('cut', {'bad.pfb': pfb[:9000]}, ['bad.pfb'], {})
