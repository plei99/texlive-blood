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
    yield ('bad_opt_short', {}, ['-Z'], {})
    yield ('bad_opt_h', {}, ['-h'], {})
    yield ('bad_opt_long', {}, ['--bogus'], {})
    yield ('bad_int', {}, ['-l', 'abc'], {})
    yield ('missing_arg', {}, ['-l'], {})
    yield ('missing_file', {}, ['no_such.pfb'], {})
    yield ('too_many_args', {'a.pfb': b'%!PS'}, ['a.pfb', 'b.pfa', 'c.pfa'], {})
    yield ('dup_out', {'a.pfb': b'%!PS'}, ['-o', 'x.pfa', '-o', 'y.pfa', 'a.pfb'], {})

    sym_pfb = rd(os.path.join(T1TEST, 'Symbol.pfb'))
    sym_pfa = rd(os.path.join(T1TEST, 'Symbol.pfa'))
    yield ('symbol_pfb_stdout', {'Symbol.pfb': sym_pfb}, ['Symbol.pfb'], {})
    yield ('symbol_pfb_out', {'Symbol.pfb': sym_pfb}, ['Symbol.pfb', 'out.pfa'], {})
    yield ('symbol_pfb_o', {'Symbol.pfb': sym_pfb}, ['-o', 'out.pfa', 'Symbol.pfb'], {})
    yield ('symbol_pfb_l32', {'Symbol.pfb': sym_pfb}, ['-l', '32', 'Symbol.pfb'], {})
    yield ('symbol_pfb_l_low', {'Symbol.pfb': sym_pfb}, ['-l', '2', 'Symbol.pfb'], {})
    yield ('symbol_pfb_l_high', {'Symbol.pfb': sym_pfb}, ['--line-length=2000', 'Symbol.pfb'], {})
    yield ('symbol_pfb_warn_long_ll', {'Symbol.pfb': sym_pfb}, ['-w', '-l', '300', 'Symbol.pfb'], {})
    yield ('symbol_pfb_nowarn', {'Symbol.pfb': sym_pfb}, ['--no-warnings', '-l', '300', 'Symbol.pfb'], {})
    yield ('symbol_pfa_passthrough', {'Symbol.pfa': sym_pfa}, ['Symbol.pfa'], {})

    qplr = os.path.join(T1FONTS, 'public/tex-gyre/qplr.pfb')
    if os.path.exists(qplr):
        yield ('qplr', {}, [qplr, 'qplr.pfa'], {})

    # Broken/corrupt inputs
    yield ('bad_magic', {'bad.pfb': b'not a font'}, ['bad.pfb'], {})
    yield ('truncated_pfb', {'bad.pfb': sym_pfb[:100]}, ['bad.pfb'], {})
    yield ('trailing_after_eof', {'bad.pfb': sym_pfb + b'extra'}, ['bad.pfb'], {})
    yield ('bad_marker', {'bad.pfb': b'\x80\x09\x00\x00\x00\x00'}, ['bad.pfb'], {})
    yield ('bad_length', {'bad.pfb': b'\x80\x01\x05\x00'}, ['bad.pfb'], {})
    yield ('nul_in_text', {'bad.pfb': b'\x80\x01\x0c\x00\x00\x00abc\0def\nghi\n\x80\x03'}, ['bad.pfb'], {})
