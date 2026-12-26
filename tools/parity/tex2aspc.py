import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('missing_file', {}, ['nosuch'], {})

    tdir = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/autosp/autosp-src/tests')
    p = os.path.join(tdir, 'quod4.tex')
    if os.path.exists(p):
        with open(p, 'rb') as f:
            data = f.read()
        yield ('upstream_quod4', {'quod4.tex': data}, ['quod4.tex', 'quod4.aspc'], {})
        yield ('upstream_quod4_default_out', {'quod4.tex': data}, ['quod4'], {})

    yield ('multi_staff', {
        'm.tex': b'\\instrumentnumber2\n\\setstaffs12\n\\startpiece\n\\Notes \\qa c|\\qa d&\\qa e\\en\n\\notes \\cu c|\\cu d&\\cu e\\en\n\\bar\n\\endpiece\n'
    }, ['m.tex'], {})

    yield ('nul', {'a.tex': b'\\startpiece\n\\Notes \\qa c\0\n\\qa d\\en\n\\bar\n'}, ['a.tex'], {})
