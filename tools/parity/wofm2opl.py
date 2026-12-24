"""wofm2opl: upstream omegaware OFM/TFM tests (level1, check, repeat, vrepeat, ofonts, bad, charcode-format, CLI)."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')


def read(name):
    with open(os.path.join(TESTS, name), 'rb') as f:
        return f.read()


def cases():
    env = {'OFMFONTS': '.'}
    for name in [
        'badofm.ofm', 'check.ofm', 'ofontr0.tfm', 'ofontr1.tfm', 'ofontr2.ofm',
        'ofontr3.ofm', 'ofontv4.tfm', 'ofontv5.ofm', 'ofontv6.ofm',
        'vrepeat0.ofm', 'vrepeat1.ofm', 'Cherokee.tfm',
    ]:
        p = os.path.join(TESTS, name)
        if not os.path.exists(p):
            continue
        yield 'file-' + name, {name: read(name)}, ['-verbose', name, 'out.opl'], env
    yield 'stdout-check', {'check.ofm': read('check.ofm')}, ['check'], env
    yield 'ascii-fmt', {'ofontr0.tfm': read('ofontr0.tfm')}, ['-charcode-format=ascii', 'ofontr0.tfm'], env
    yield 'hex-fmt', {'ofontr0.tfm': read('ofontr0.tfm')}, ['-charcode-format=hex', 'ofontr0.tfm'], env
    yield 'bad-fmt', {'ofontr0.tfm': read('ofontr0.tfm')}, ['-charcode-format=foo', 'ofontr0.tfm'], env
    for a in ([], ['a', 'b', 'c'], ['--help'], ['-char=foo', '-help'], ['--version'], ['-bogus'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, env
