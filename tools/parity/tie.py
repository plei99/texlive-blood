"""tie: upstream tie.test data, multiple changefiles, errors, and CLI options."""
import os
from run import ROOT

TIEDIR = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tiedir')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    up = {
        'tie.tie': read(os.path.join(TIEDIR, 'tie.tie')),
        'tie.cf1': read(os.path.join(TIEDIR, 'tie.cf1')),
        'tie.cf2': read(os.path.join(TIEDIR, 'tie.cf2')),
        'tie.cf3': read(os.path.join(TIEDIR, 'tie.cf3')),
    }
    yield 'upstream-c', up, ['-c', 'out.ch', 'tie.tie', 'tie.cf1', 'tie.cf2', 'tie.cf3'], {}
    yield 'upstream-m', up, ['-m', 'out.m', 'tie.tie', 'tie.cf1', 'tie.cf2', 'tie.cf3'], {}
    yield 'upper-flags', up, ['-M', 'out.m', 'tie.tie', 'tie.cf1'], {}
    yield 'upper-c', up, ['-C', 'out.ch', 'tie.tie', 'tie.cf1', 'tie.cf2'], {}
    yield 'mismatch-err', {
        'm.w': 'line 1\nline 2\nline 3\n',
        'c.ch': '@x\nline 1\nWRONG\n@y\nnew\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'unmatched-ch', {
        'm.w': 'line 1\nline 2\n',
        'c.ch': '@x\nnever matched\n@y\nnew\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'missing-x', {
        'm.w': 'a\nb\n',
        'c.ch': '@y\n@x\na\n@y\nA\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'missing-z', {
        'm.w': 'a\nb\n',
        'c.ch': '@x\na\n@y\nA\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'eof-after-x-nl', {'m.w': 'a\n', 'c.ch': '@x\n'}, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'eof-after-x-nonl', {'m.w': 'a\n', 'c.ch': '@x'}, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'trailing-ws', {
        'm.w': 'hello   \t\r\nworld\n',
        'c.ch': '@x\nhello\n@y\nHELLO\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    for a in ([], ['-m'], ['-x', 'o', 'm', 'c'], ['-m', 'o', 'nosuch', 'c']):
        yield 'args-' + '_'.join(a), {}, a, {}
