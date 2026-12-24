import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join(ROOT, 'texlive-release/bin/universal-darwin')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('two_args', {}, ['a', 'b'], {})
    yield ('regular_file', {'a': 'hi'}, ['a'], {})
    yield ('directory', {'d': None}, ['d'], {})
    yield ('missing', {}, ['nope'], {})
    yield ('symlink_pdflatex', {}, [os.path.join(REL, 'pdflatex')], {})
    yield ('symlink_latex', {}, [os.path.join(REL, 'latex')], {})
    yield ('non_symlink_bin', {}, [os.path.join(REL, 'kpsereadlink')], {})
    yield ('trailing_slash', {}, [os.path.join(REL, 'pdflatex') + '/'], {})
