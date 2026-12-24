"""wovf2ovp: upstream omegaware OVF/VF tests (ofonts, vrepeat, bad, charcode-format, CLI)."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')


def read(name):
    with open(os.path.join(TESTS, name), 'rb') as f:
        return f.read()


def cases():
    env = {'OFMFONTS': '.', 'OVFFONTS': '.'}
    all_fonts = {
        'ofontr0.tfm': read('ofontr0.tfm'),
        'ofontr1.tfm': read('ofontr1.tfm'),
        'ofontr1.vf': read('ofontr1.vf'),
        'ofontr2.ofm': read('ofontr2.ofm'),
        'ofontr2.ovf': read('ofontr2.ovf'),
        'ofontr3.ofm': read('ofontr3.ofm'),
        'ofontr3.ovf': read('ofontr3.ovf'),
        'ofontv4.tfm': read('ofontv4.tfm'),
        'ofontv4.vf': read('ofontv4.vf'),
        'ofontv5.ofm': read('ofontv5.ofm'),
        'ofontv5.ovf': read('ofontv5.ovf'),
        'ofontv6.ofm': read('ofontv6.ofm'),
        'ofontv6.ovf': read('ofontv6.ovf'),
        'vrepeat0.ofm': read('vrepeat0.ofm'),
        'vrepeat1.ofm': read('vrepeat1.ofm'),
        'vrepeat1.ovf': read('vrepeat1.ovf'),
        'badovf.ovf': read('badovf.ovf'),
        'badovf.ofm': read('badovf.ofm') if os.path.exists(os.path.join(TESTS, 'badovf.ofm')) else read('badofm.ofm'),
    }
    yield 'ofontr1', all_fonts, ['-verbose', 'ofontr1.vf', 'ofontr1.tfm', 'out.ovp'], env
    yield 'ofontr2', all_fonts, ['-verbose', 'ofontr2.ovf', 'ofontr2.ofm', 'out.ovp'], env
    yield 'ofontr3', all_fonts, ['-verbose', 'ofontr3.ovf', 'ofontr3.ofm', 'out.ovp'], env
    yield 'ofontv4', all_fonts, ['-verbose', 'ofontv4.vf', 'ofontv4.tfm', 'out.ovp'], env
    yield 'ofontv5', all_fonts, ['-verbose', 'ofontv5.ovf', 'ofontv5.ofm', 'out.ovp'], env
    yield 'ofontv6', all_fonts, ['-verbose', 'ofontv6.ovf', 'ofontv6.ofm', 'out.ovp'], env
    yield 'vrepeat1', all_fonts, ['-verbose', 'vrepeat1', 'vrepeat1', 'out.ovp'], env
    yield 'vrepeat1-stdout', all_fonts, ['vrepeat1'], env
    yield 'ascii-fmt', all_fonts, ['-charcode-format=ascii', 'ofontr1.vf', 'ofontr1.tfm'], env
    yield 'badovf', {'badovf.ovf': read('badovf.ovf'), 'ofontr0.tfm': read('ofontr0.tfm')}, ['badovf.ovf', 'ofontr0.tfm'], env
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['-char=bar', '-help'], ['--version'], ['-bogus'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, env
