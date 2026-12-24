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
    yield ('dup_filename', {'a.pfb': b'%!PS'}, ['-n', 'A', '-n', 'B', 'a.pfb'], {})

    sym_pfb = rd(os.path.join(T1TEST, 'Symbol.pfb'))
    sym_pfa = rd(os.path.join(T1TEST, 'Symbol.pfa'))
    yield ('symbol_raw_pfb', {'Symbol.pfb': sym_pfb}, ['-r', 'Symbol.pfb', 'out.rsrc'], {})
    yield ('symbol_raw_pfa', {'Symbol.pfa': sym_pfa}, ['--raw', 'Symbol.pfa', 'out.rsrc'], {})
    yield ('symbol_binhex_pfb', {'Symbol.pfb': sym_pfb}, ['--binhex', 'Symbol.pfb', 'out.hqx'], {})
    yield ('symbol_binhex_name', {'Symbol.pfb': sym_pfb}, ['--binhex', '-n', 'SymbFont', 'Symbol.pfb', 'out.hqx'], {})
    yield ('symbol_binhex_badname', {'Symbol.pfb': sym_pfb}, ['--binhex', '-n', 'A' * 64, 'Symbol.pfb', 'out.hqx'], {})

    cmr = os.path.join(T1FONTS, 'public/amsfonts/cm/cmr10.pfb')
    if os.path.exists(cmr):
        yield ('cmr10_raw', {}, ['-r', cmr, 'cmr10.rsrc'], {})
        yield ('cmr10_binhex', {}, ['--binhex', cmr, 'cmr10.hqx'], {})

    # Broken inputs
    yield ('bad_magic', {'bad.pfb': b'nope'}, ['-r', 'bad.pfb'], {})
