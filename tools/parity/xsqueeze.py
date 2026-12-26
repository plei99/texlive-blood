import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    lpro_dir = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/dvipsk')
    for path in sorted(glob.glob(os.path.join(lpro_dir, '*.lpro'))):
        name = os.path.basename(path)
        with open(path, 'rb') as f:
            data = f.read()
        yield ('lpro_' + name, {name: data}, [name], {})
    yield ('two_args', {'in.ps': b'/foo { 1 2 add } def\n'}, ['in.ps', 'out.ps'], {})
    yield ('comments_and_strings', {'in.ps': b'% header comment\n/a (hello \\(world\\)) <01 02 03> [ 1 2 ] { 3 } def\n'}, ['in.ps'], {})
    yield ('line_wrap', {'in.ps': b' '.join([b'token%02d' % i for i in range(40)]) + b'\n'}, ['in.ps'], {})
    yield ('slash_no_space', {'in.ps': b'foo /bar baz /qux\n'}, ['in.ps'], {})
    yield ('empty_stdin', {}, [], {})
    yield ('missing_file', {}, ['nonexistent.ps'], {})
    yield ('too_many_args', {'a.ps': b'1\n'}, ['a.ps', 'b.ps', 'c.ps'], {})
    yield ('missed_case', {'bad.ps': b'1 ` 2\n'}, ['bad.ps'], {})
    yield ('overrun_string', {'big.ps': b'(' + b'a' * 1005 + b')\n'}, ['big.ps'], {})
    yield ('special_wrap', {'in.ps': b'{ab}[c]' * 60 + b'\n'}, ['in.ps'], {})
    yield ('string_wrap', {'in.ps': b'/a (some text) def ' * 30 + b'\n'}, ['in.ps'], {})
    yield ('unclosed_string', {'in.ps': b'a b (c d\n'}, ['in.ps'], {})
    yield ('nul_in_string', {'in.ps': b'a (b\0c) d <\0e> \0 f' + b' (g\0' + b'h' * 80 + b')' * 9 + b'\n'}, ['in.ps'], {})
    yield ('missed_byte', {'in.ps': b'a b\xe9\n'}, ['in.ps'], {})
