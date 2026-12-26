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

    # An object without a semicolon, and what numbers are missing or too large do.
    for name, data in {
        'no_semicolon': b'[1] Line 1 2 3 4 0.5\n[2] Line 1 2 3 4 0.5;\n[3] Line 1 2 3 4 0.5;\n',
        'no_numbers': b'[1] Line;\n[2] Line 1 2 3 4 0.5;\n[3] Curve ;\n[4] Line 1 2 3 4 0.5;\n',
        'tab_at_end': b'[1] Line 1 2 3 4\t;\n[2] Line 1 2 3 4 0.5;\n',
        'overflow': b'[1] Line 1 60214748364 3 0.99999999999 0.5;\n[2] Line 2147483647 1 2147483647 4 0.5;\n',
        'far_away': b'[1] AxoLine 0 2 2147483647 2 2.5 0 0 0 0 0 0 0 0 0 0 1;\n[2] ArrowLine 0 0 0 0 0 0.5 0.5;\n',
        'bytes': b'[1\xe4] Li\xf6ne 1 2 3 4 0.5;\n[2] Line 1\xa02 3 4 0.5;\n',
        'nul': b'[1] Line 1 2\0 3 4 0.5;\n[2] Line 1 2 3 4 0.5;\n',
        'comment_in_label': b'[1%] Line 1 2 3 4 0.5;\n[2\\%] Line 1 2 3 4 0.5;\n',
        'no_label_end': b'[1 Line 1 2 3 4 0.5;\n',
    }.items():
        yield (name, {'a.ax1': data}, ['a'], {})
