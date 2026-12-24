import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('no_args', {}, [], {})
    yield ('help', {}, ['--help'], {})
    yield ('help_short', {}, ['-h'], {})
    yield ('version', {}, ['--version'], {})
    yield ('version_short', {}, ['-v'], {})
    yield ('bad_opt', {}, ['-z', 'foo'], {})
    yield ('too_many', {}, ['a', 'b'], {})
    yield ('missing_file', {}, ['nosuch'], {})

    tdir = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/axodraw2/axodraw2-src')
    for fname in ('test.ax1', 'test-big.ax1'):
        p = os.path.join(tdir, fname)
        if os.path.exists(p):
            with open(p, 'rb') as f:
                data = f.read()
            base = fname[:-4]
            yield ('upstream_' + base, {fname: data}, [base], {})
            yield ('upstream_ext_' + base, {fname: data}, [fname], {})

    yield ('errors', {
        'bad.ax1': b'[0] BadID;\n[1] UnknownCmd 1 2 3;\n[2] Line 1 2;\n[3] Line 1 2 3 abc 0.5;\n[4] Curve (1,2) (3,4) 0.5 0.5;\n'
    }, ['bad'], {})
