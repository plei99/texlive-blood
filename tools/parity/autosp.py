import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('missing_file', {}, ['nosuch'], {})

    tdir = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/autosp/autosp-src/tests')
    for path in sorted(glob.glob(os.path.join(tdir, '*.aspc'))):
        name = os.path.basename(path)
        with open(path, 'rb') as f:
            data = f.read()
        yield ('upstream_' + name, {name: data}, [name], {})
        yield ('upstream_dotted_' + name, {name: data}, ['-d', name], {})
        yield ('upstream_log_' + name, {name: data}, ['-l', name], {})

    # Test \documentclass rename, bar rests, xtuplets, appoggiaturas, collective notes
    yield ('latex_rename', {
        'doc.aspc': b'\\documentclass{article}\n\\begin{document}\n\\startpiece\n\\anotes \\qa c\\qa d\\en\\bar\n\\endpiece\n\\end{document}\n'
    }, ['doc.aspc'], {})
    yield ('bar_rests_multi', {
        'br.aspc': b'\\instrumentnumber1\n\\startpiece\n\\anotes \\Cpause\\en\\bar\n\\anotes \\Cpause\\en\\bar\n\\anotes \\qa c\\qa d\\en\\bar\n\\endpiece\n'
    }, ['br.aspc'], {})
    yield ('xtuplet_and_beams', {
        'xt.aspc': b'\\instrumentnumber2\n\\startpiece\n\\anotes \\triolet g\\ibu0g0\\qb0{ghi}\\tbu0\\qb0j&\\qa c\\qa d\\en\\bar\n\\anotes \\tinynotesize\\grcu g\\qa h&\\ha c\\en\\bar\n\\endpiece\n'
    }, ['xt.aspc'], {})
    yield ('transform_notes', {
        'tn.aspc': b'\\TransformNotes{#2|#3&#4}{#2&#4}\n\\startpiece\n\\anotes \\qa c|\\qa d&\\qa e\\en\\bar\n\\endpiece\n'
    }, ['tn.aspc'], {})
