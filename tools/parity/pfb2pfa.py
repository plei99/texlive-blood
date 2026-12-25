import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T1TEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/t1utils/tests')
T1FONTS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/type1')


def rd(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    yield ('no_args', {}, [], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('too_many_args', {}, ['a.pfb', 'b.pfa', 'c.pfa'], {})
    yield ('missing_file', {}, ['nope.pfb'], {})

    sym = rd(os.path.join(T1TEST, 'Symbol.pfb'))
    yield ('symbol_default', {'Symbol.pfb': sym}, ['Symbol.pfb'], {})
    yield ('symbol_explicit_out', {'Symbol.pfb': sym}, ['Symbol.pfb', 'out.pfa'], {})
    yield ('symbol_verbose', {'Symbol.pfb': sym}, ['-v', 'Symbol.pfb', 'out.pfa'], {})

    qplr = os.path.join(T1FONTS, 'public/tex-gyre/qplr.pfb')
    if os.path.exists(qplr):
        yield ('qplr_explicit', {}, [qplr, 'qplr.pfa'], {})
        yield ('qplr_verbose', {}, ['-v', qplr, 'qplr.pfa'], {})

    cmr = os.path.join(T1FONTS, 'public/amsfonts/cm/cmr10.pfb')
    if os.path.exists(cmr):
        yield ('cmr10', {}, ['-v', cmr, 'cmr10.pfa'], {})

    # Broken inputs
    yield ('not_pfb', {'bad.pfb': b'hello world'}, ['bad.pfb', 'out.pfa'], {})
    yield ('unknown_type', {'bad.pfb': b'\x80\x09\x00\x00\x00\x00'}, ['bad.pfb', 'out.pfa'], {})
    yield ('cr_conversion', {'cr.pfb': b'\x80\x01\x06\x00\x00\x00a\rb\nc\r\x80\x03'}, ['cr.pfb', 'out.pfa'], {})
    yield ('cut_text', {'cut.pfb': b'\x80\x01\x20\x00\x00\x00abc'}, ['cut.pfb', 'out.pfa'], {})
    yield ('cut_binary', {'cut.pfb': b'\x80\x02\x20\x00\x00\x00abc'}, ['-v', 'cut.pfb', 'out.pfa'], {})
    yield ('no_end', {'cut.pfb': b'\x80\x02\x03\x00\x00\x00abc'}, ['cut.pfb', 'out.pfa'], {})
