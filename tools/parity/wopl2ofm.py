"""wopl2ofm: upstream omegaware tests (level1, ligkern, overbmp, realnum, repeat, shorten, vrepeat, yannis, bad, CLI)."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')


def read(name):
    with open(os.path.join(TESTS, name), 'rb') as f:
        return f.read()


def cases():
    for name in [
        'Cherokee.pl', 'arabicr.pl', 'badopl.opl', 'charwd-r.pl', 'check.opl',
        'inbmp.opl', 'level1.opl', 'ligall.opl', 'ligbch.opl', 'ligbdy.opl',
        'ligblb.opl', 'ligblv.opl', 'ligloop1.opl', 'ligloop2.opl', 'liguse.opl',
        'ofontr0.pl', 'ofontr2.opl', 'ofontr3.opl', 'ofontv5.opl', 'ofontv6.opl',
        'overbmp.opl', 'realnum.opl', 'repeat.opl', 'sample0-h.opl', 'shorten.opl',
        'vrepeat0.opl', 'vrepeat1.opl',
    ]:
        yield 'file-' + name, {name: read(name)}, ['-verbose', name, 'out.ofm'], {}
    yield 'default-out', {'sample0-h.opl': read('sample0-h.opl')}, ['sample0-h'], {}
    yield 'err-bad-radix', {'bad.opl': '(CHECKSUM X 1)\n'}, ['bad.opl', 'out.ofm'], {}
    yield 'tfm-char-over-255', {'over.opl': '(CHARACTER H 41 (CHARWD R 0.5))\n(CHARACTER H 243 (CHARWD R 0.5))\n'}, ['over.opl', 'out.ofm'], {}
    for a in ([], ['a', 'b', 'c'], ['--help'], ['--version'], ['-bogus'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
