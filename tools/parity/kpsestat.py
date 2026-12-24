import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join(ROOT, 'texlive-release/bin/universal-darwin')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('one_arg', {}, ['='], {})
    yield ('three_args', {}, ['=', 'a', 'b'], {})
    yield ('bad_mode_empty', {'a': 'hi'}, ['', 'a'], {})
    yield ('bad_mode_no_op', {'a': 'hi'}, ['ug', 'a'], {})
    yield ('bad_mode_trailing', {'a': 'hi'}, ['=rwxz', 'a'], {})
    yield ('bad_mode_bad_op', {'a': 'hi'}, ['u!r', 'a'], {})
    yield ('missing_file', {}, ['=', 'missing'], {})
    yield ('not_a_dir', {'a': 'hi'}, ['=', 'a/b'], {})
    yield ('eq_file', {'a': 'hi'}, ['=', 'a'], {})
    yield ('eq_dir', {'d': None}, ['=', 'd'], {})
    yield ('plus_x', {'a': 'hi'}, ['+x', 'a'], {})
    yield ('a_plus_rwx', {'a': 'hi'}, ['a+rwx', 'a'], {})
    yield ('go_minus_w', {'a': 'hi'}, ['go-w', 'a'], {})
    yield ('multi_clause', {'a': 'hi'}, ['u+x,g+w,o-r', 'a'], {})
    yield ('setuid_sticky', {'a': 'hi'}, ['u+s,g+s,o+t', 'a'], {})
    yield ('a_setuid_sticky', {'a': 'hi'}, ['a+st', 'a'], {})
    yield ('clear_all', {'a': 'hi'}, ['a-rwxst', 'a'], {})
    yield ('bin_eq', {}, ['=', os.path.join(REL, 'kpsestat')], {})
    yield ('symlink_follow', {}, ['=', os.path.join(REL, 'pdflatex')], {})
