"""ctie: upstream ctie.test data (with @i includes), errors, and CLI options."""
import os
from run import ROOT

CTIEDIR = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/ctiedir')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    up = {
        'ctie.tie': read(os.path.join(CTIEDIR, 'ctie.tie')),
        'ctie.cf1': read(os.path.join(CTIEDIR, 'ctie.cf1')),
        'ctie.cf2': read(os.path.join(CTIEDIR, 'ctie.cf2')),
        'ctie.cf3': read(os.path.join(CTIEDIR, 'ctie.cf3')),
        'ctie.inc': read(os.path.join(CTIEDIR, 'ctie.inc')),
        'ctie.inc2': read(os.path.join(CTIEDIR, 'ctie.inc2')),
    }
    yield 'upstream-c', up, ['-c', 'out.ch', 'ctie.tie', 'ctie.cf1', 'ctie.cf2', 'ctie.cf3'], {}
    yield 'upstream-m', up, ['-m', 'out.m', 'ctie.tie', 'ctie.cf1', 'ctie.cf2', 'ctie.cf3'], {}
    yield 'mismatch-err', {
        'm.w': 'line 1\nline 2\nline 3\n',
        'c.ch': '@x\nline 1\nWRONG\n@y\nnew\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'unmatched-ch', {
        'm.w': 'line 1\nline 2\n',
        'c.ch': '@x\nnever matched\n@y\nnew\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    yield 'missing-inc', {
        'm.w': '@i nonexistent.w\nhello\n',
        'c.ch': '@x\nhello\n@y\nHELLO\n@z\n',
    }, ['-m', 'out.w', 'm.w', 'c.ch'], {}
    for a in ([], ['--help'], ['-help'], ['--version'], ['-version'], ['-x', 'o', 'm', 'c'], ['-m', 'o', 'nosuch', 'c']):
        yield 'args-' + '_'.join(a), {}, a, {}
