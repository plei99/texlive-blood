import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T1TEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/t1utils/tests')


def rd(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.raw'], {})

    sym_raw = rd(os.path.join(T1TEST, 'Symbol.raw'))
    yield ('symbol_pfb_default', {'Symbol.raw': sym_raw}, ['Symbol.raw', 'out.pfb'], {})
    yield ('symbol_pfa', {'Symbol.raw': sym_raw}, ['-a', 'Symbol.raw', 'out.pfa'], {})
    yield ('symbol_pfb_flag', {'Symbol.raw': sym_raw}, ['-b', 'Symbol.raw', 'out.pfb'], {})
    yield ('symbol_pfa_l32', {'Symbol.raw': sym_raw}, ['--pfa', '--line-length=32', 'Symbol.raw', 'out.pfa'], {})
    yield ('symbol_pfa_l_low', {'Symbol.raw': sym_raw}, ['-a', '-l', '4', 'Symbol.raw', 'out.pfa'], {})
    yield ('symbol_pfa_l_high', {'Symbol.raw': sym_raw}, ['-a', '-l', '2000', 'Symbol.raw', 'out.pfa'], {})
    yield ('symbol_pfb_l1024', {'Symbol.raw': sym_raw}, ['-b', '-l', '1024', 'Symbol.raw', 'out.pfb'], {})
    yield ('symbol_stdout', {'Symbol.raw': sym_raw}, ['-a', 'Symbol.raw'], {})

    # Edge cases: no charstrings warning, crlf line endings
    yield ('no_cs', {'plain.raw': b'%!PS\ncurrentfile eexec\nfoo\ncurrentfile closefile\n'}, ['-a', 'plain.raw'], {})
    yield ('crlf_raw', {'crlf.raw': sym_raw.replace(b'\n', b'\r\n')}, ['-a', 'crlf.raw', 'out.pfa'], {})
