"""pooltype: real TANGLE pool files, synthetic edge cases, errors, and CLI options."""
import os
from run import ROOT

SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def make_pool(lines, checksum='*123456789\n', extra=''):
    body = ''.join(f'{len(s):02d}{s}\n' for s in lines)
    return body + checksum + extra


def cases():
    yield 'simple', {'a.pool': make_pool(['hello', 'world', 'quote"here', '""', ''])}, ['a'], {}
    yield 'ext-given', {'a.pool': make_pool(['alpha', 'beta', 'gamma'])}, ['a.pool'], {}
    yield 'long-strings', {'b.pool': make_pool(['x' * 99, 'a"b"c"d' * 10, '0123456789'])}, ['b'], {}
    yield 'many-strings', {'m.pool': make_pool([f'str_{i}' for i in range(1200)])}, ['m.pool'], {}
    yield 'high-bytes', {'h.pool': b'04\x01\x7f\x80\xff\n*999\n'}, ['h.pool'], {}
    yield 'err-empty', {'e.pool': ''}, ['e.pool'], {}
    yield 'err-no-xsum', {'e.pool': '03abc\n'}, ['e.pool'], {}
    yield 'err-bad-digits', {'e.pool': 'ab123\n*1\n'}, ['e.pool'], {}
    yield 'err-too-short', {'e.pool': '10abc\n*1\n'}, ['e.pool'], {}
    yield 'err-cr-eol', {'e.pool': b'05hello\n10\rabc\n*1\n'}, ['e.pool'], {}
    yield 'err-junk-after', {'e.pool': '02hi\n*123\nextra\n'}, ['e.pool'], {}
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-bogus', 'a'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
