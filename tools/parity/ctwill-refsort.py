"""ctwill-refsort: upstream's ham.ref, orders of keys, every way a line can be wrong, and random lists."""
import os, random
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/cwebdir/tests')


def cases():
    typed = {'empty': b''}
    with open(os.path.join(TESTS, 'ham.ref'), 'rb') as f: typed['upstream'] = f.read()
    typed['orders'] = b'!12\n+ 1 \\\\{b\\_a}, x.\n+ 2 \\|{B}, x.\n+ 3 \\\\{b}, x.\n+ 4 \\&{ba}, x.\n+ 5 \\\\{B\\_A}, x.\n+ 6 $\\Zeta $ y\n+ 7 \\\\{}, x.\n!13\n!14\n+ 1 \\\\{a}, z.\n'
    typed['quotes'] = b'!1\n+ "a b.h" \\\\{z}, x.\n+ "c d" "e f" \\\\{y}, x.\n+ x"y" \\\\{x}, x.\n'
    typed['no_last_newline'] = b'!1\n+ 1 \\\\{ab}, x.\n+ 2 \\\\{aa}, x.'
    typed['nul_behind'] = b'!1\0\n+ 1 \\\\{ab}, x\0y\n+ 2 \\\\{aa}\0, z\n!1\0002\n'
    typed['same_start'] = b'!1\n' + b''.join(b'+ %d \\\\{abcdefgh%s}, x.\n' % (i, k) for i, k in enumerate((b'z', b'', b'a', b'ab', b'\\_', b'a')))
    good = b'!3\n+ 1 \\\\{b}, x.\n+ 2 \\\\{a}, x.\n'
    for name, line in {
        'no_page': b'x\n', 'empty_line': b'\n', 'long_page': b'!12345678901\n', 'page_of_10': b'!1234567890\n', 'no_blank': b'+1 \\\\{a}\n', 'only_plus': b'+\n',
        'no_alpha': b'+ 1\n', 'open_quote': b'+ "1 \\\\{a}\n', 'no_backslash': b'+ 1 a\n', 'no_brace': b'+ 1 \\\\a}\n', 'no_right': b'+ 1 \\\\{a\n',
        'custom_backslash': b'+ 1 $a $\n', 'custom_space': b'+ 1 $\\a$\n', 'custom_dollar': b'+ 1 $\\a x\n', 'nul': b'+ 1 \\\\{a\0b}, x.\n',
    }.items():
        typed['first_' + name] = b'!3\n' * (line[:1] == b'+') + line
        typed['later_' + name] = good + line + good
        typed['page_' + name] = good + good + line + good
    r = random.Random(3)
    for n in range(12):
        typed['random%d' % n] = b''.join(b'!%d\n' % p + b''.join(
            b'+ %d \\%s{%s}, \\[%d].\n' % (r.randint(1, 99), r.choice([b'\\', b'|', b'&']), b''.join(r.choice([b'a', b'B', b'b', b'\\_', b'z1']) for _ in range(r.randint(1, 9))), i)
            for i in range(r.choice([0, 1, 5, 40, 200]))) for p in range(9))
    for name, data in typed.items(): yield name, {}, [], {}, data
    yield 'arguments', {}, ['a', '--help'], {}, typed['upstream']
