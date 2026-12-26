import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('missing_file', {}, ['nosuch'], {})
    yield ('empty_stdin', {}, [], {})

    tdir = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/musixtnt/tests')
    for fname in ('linttest.tex', 'badtest.tex'):
        p = os.path.join(tdir, fname)
        if os.path.exists(p):
            with open(p, 'rb') as f:
                data = f.read()
            base = fname[:-4]
            yield ('upstream_' + base, {fname: data}, [base], {})
            yield ('upstream_debug_' + base, {fname: data}, ['-d', fname], {})
            yield ('upstream_ddd_' + base, {fname: data}, ['-ddd', fname], {})

    yield ('too_many_fields', {'a.tex': b'\\instrumentnumber2\n\\notes \\qa c&\\qa d&\\qa e\\en\n'}, ['a.tex'], {})
    yield ('too_few_instr', {'a.tex': b'\\instrumentnumber2\n\\notes \\qa c\\en\n'}, ['a.tex'], {})
    yield ('staffs_ok_and_bad', {'a.tex': b'\\instrumentnumber1\n\\setstaffs12\n\\notes \\qa c|\\qa d\\en\n\\notes \\qa c\\en\n\\notes \\qa c|\\qa d|\\qa e\\en\n'}, ['a.tex'], {})
    yield ('transform_notes', {'a.tex': b'\\TransformNotes{#2|#3&#4}{#2&#4}\n\\notes \\qa c|\\qa d&\\qa e\\en\n\\notes \\qa c|\\qa d&\\qa e\\enotes\n'}, ['a.tex'], {})
    yield ('atnextbar', {'a.tex': b'\\instrumentnumber2\n\\def\\atnextbar{\\znotes \\centerpause&\\centerpause\\en}\n'}, ['a.tex'], {})

    yield ('bytes', {'a.tex': b'\\TransformNotes{\xe4#2}{#2}\n\\def\\vnotes#1\\elemskip#2\xf6{x}\n\\notes \\qa c\\en\n'}, ['a.tex'], {})
    yield ('nul', {'a.tex': b'\\notes \\qa c\0\n\\qa d\\en\n'}, ['a.tex'], {})
