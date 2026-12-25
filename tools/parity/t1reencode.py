import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LTEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
T1S = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/type1')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['-e', 'ISOLatin1Encoding', 'no_such.pfb'], {})
    yield ('empty_file', {'empty.pfb': b''}, ['-e', 'ISOLatin1Encoding', 'empty.pfb'], {})

    uhv = os.path.join(LTEST, 'uhvrrc8a.pfb')
    t2c = os.path.join(LTEST, 't2c.enc')
    yield ('missing_enc', {}, [uhv], {})
    yield ('uhv_t2c_pfa', {}, ['-a', '-e', t2c, uhv, 're.pfa'], {})
    yield ('uhv_t2c_pfb', {}, ['-b', '-e', t2c, uhv, 're.pfb'], {})
    yield ('uhv_latin1', {}, ['-a', '-e', 'ISOLatin1Encoding', uhv, 'l1.pfa'], {})
    yield ('uhv_latin9', {}, ['-a', '-e', 'ISOLatin9Encoding', uhv, 'l9.pfa'], {})
    yield ('uhv_std', {}, ['-a', '-e', 'StandardEncoding', uhv, 'std.pfa'], {})
    yield ('uhv_koi8r', {}, ['-a', '-e', 'KOI8REncoding', uhv, 'koi.pfa'], {})
    yield ('uhv_expert', {}, ['-a', '-e', 'ExpertEncoding', uhv, 'exp.pfa'], {})
    yield ('uhv_symbol', {}, ['-a', '-e', 'SymbolEncoding', uhv, 'sym.pfa'], {})
    yield ('uhv_custom_names', {}, ['-a', '-n', 'CustomFont', '-N', 'Custom Full Name', '-e', t2c, uhv, 'cn.pfa'], {})
    yield ('uhv_enc_text', {}, ['-a', '-E', '/MyEnc [ /A /B /C ] def', uhv, 'et.pfa'], {})
    yield ('bad_enc_text', {}, ['-E', 'not_a_name [ /A ] def', uhv], {})

    cmr = os.path.join(T1S, 'public/amsfonts/cm/cmr10.pfb')
    if os.path.exists(cmr):
        yield ('cmr10_latin2', {}, ['-e', 'ISOLatin2Encoding', cmr, 'cmr.pfb'], {})

    # damaged fonts: charstrings without an end, blend and unknown commands, NULs and bytes that are not UTF-8 in names, a second glyph of a name
    with open(uhv, 'rb') as f:
        pfb = f.read()
    for at, byte in ((8370, 0), (20411, 0), (11748, 255), (17368, 255), (300, 255)):
        yield (f'damaged_{at}_{byte}', {'bad.pfb': pfb[:at] + bytes([byte]) + pfb[at + 1:]}, ['-a', '-e', 'StandardEncoding', 'bad.pfb', 'out.pfa'], {})
    yield ('cut', {'bad.pfb': pfb[:9000]}, ['-a', '-e', 'StandardEncoding', 'bad.pfb', 'out.pfa'], {})
