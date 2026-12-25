import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T1TEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/t1utils/tests')
T1FONTS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/type1')


def rd(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.pfb'], {})

    sym_pfb = rd(os.path.join(T1TEST, 'Symbol.pfb'))
    sym_pfa = rd(os.path.join(T1TEST, 'Symbol.pfa'))
    yield ('symbol_pfb', {'Symbol.pfb': sym_pfb}, ['Symbol.pfb'], {})
    yield ('symbol_pfa', {'Symbol.pfa': sym_pfa}, ['Symbol.pfa'], {})
    yield ('symbol_pfb_out', {'Symbol.pfb': sym_pfb}, ['-o', 'out.raw', 'Symbol.pfb'], {})

    for rel, label in [
        ('public/tex-gyre/qplr.pfb', 'qplr'),
        ('public/amsfonts/cm/cmr10.pfb', 'cmr10'),
        ('public/cm-super/sffb0800.pfb', 'sffb0800'),
        ('public/fontawesome5/FontAwesome5Free-Solid.pfb', 'fa5'),
    ]:
        p = os.path.join(T1FONTS, rel)
        if os.path.exists(p):
            yield (label, {}, [p, f'{label}.raw'], {})

    # Broken inputs
    yield ('bad_magic', {'bad.pfb': b'not a font'}, ['bad.pfb'], {})
    yield ('truncated', {'bad.pfb': sym_pfb[:200]}, ['bad.pfb'], {})
    # another byte in the encrypted part makes NULs, "\r\n" and charstrings that end in the middle of a number
    for at in 9000, 9001, 12345, 15002, 20011:
        yield ('damaged_%d' % at, {'bad.pfb': sym_pfb[:at] + b'\xff' + sym_pfb[at + 1:]}, ['bad.pfb'], {})
