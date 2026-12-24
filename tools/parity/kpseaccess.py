import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join(ROOT, 'texlive-release/bin/universal-darwin')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('one_arg', {}, ['-r'], {})
    yield ('three_args', {}, ['-r', 'a', 'b'], {})
    yield ('bad_mode_char', {'a': 'hi'}, ['-z', 'a'], {})
    yield ('double_dash_mode', {'a': 'hi'}, ['--r', 'a'], {})
    yield ('dash_after_r', {'a': 'hi'}, ['-r-', 'a'], {})
    yield ('exists_r', {'a': 'hi'}, ['-r', 'a'], {})
    yield ('exists_w', {'a': 'hi'}, ['-w', 'a'], {})
    yield ('exists_rw', {'a': 'hi'}, ['-rw', 'a'], {})
    yield ('exists_no_dash', {'a': 'hi'}, ['rw', 'a'], {})
    yield ('exists_empty_mode', {'a': 'hi'}, ['', 'a'], {})
    yield ('exists_dash_only', {'a': 'hi'}, ['-', 'a'], {})
    yield ('exists_x_fail', {'a': 'hi'}, ['-x', 'a'], {})
    yield ('exists_rwx_fail', {'a': 'hi'}, ['-rwx', 'a'], {})
    yield ('missing_file', {}, ['-r', 'nope'], {})
    yield ('missing_exists', {}, ['-', 'nope'], {})
    yield ('dir_rx', {'d': None}, ['-rx', 'd'], {})
    yield ('bin_rx', {}, ['-rx', os.path.join(REL, 'kpseaccess')], {})
    yield ('bin_rwx', {}, ['-rwx', '/usr/bin/true'], {})
    yield ('bin_x', {}, ['-x', '/usr/bin/true'], {})
