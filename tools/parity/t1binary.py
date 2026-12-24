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
    yield ('missing_file', {}, ['no_such.pfa'], {})

    sym_pfa = rd(os.path.join(T1TEST, 'Symbol.pfa'))
    sym_pfb = rd(os.path.join(T1TEST, 'Symbol.pfb'))
    yield ('symbol_pfa_stdout', {'Symbol.pfa': sym_pfa}, ['Symbol.pfa'], {})
    yield ('symbol_pfa_out', {'Symbol.pfa': sym_pfa}, ['Symbol.pfa', 'out.pfb'], {})
    yield ('symbol_pfa_blocklen', {'Symbol.pfa': sym_pfa}, ['-l', '1024', 'Symbol.pfa', 'out.pfb'], {})
    yield ('symbol_pfa_length_opt', {'Symbol.pfa': sym_pfa}, ['--length=2048', 'Symbol.pfa', 'out.pfb'], {})
    yield ('symbol_pfa_bl_zero', {'Symbol.pfa': sym_pfa}, ['-l', '0', 'Symbol.pfa', 'out.pfb'], {})
    yield ('symbol_pfb_passthrough', {'Symbol.pfb': sym_pfb}, ['Symbol.pfb', 'out.pfb'], {})

    qplr = os.path.join(T1FONTS, 'public/tex-gyre/qplr.pfb')
    if os.path.exists(qplr):
        yield ('qplr_repack', {}, ['-l', '8192', qplr, 'out.pfb'], {})

    # Broken inputs
    yield ('bad_magic', {'bad.pfa': b'hello'}, ['bad.pfa'], {})
    yield ('no_binary', {'nobin.pfa': b'%!PS-AdobeFont-1.0\n/Test 1 def\n'}, ['nobin.pfa'], {})
