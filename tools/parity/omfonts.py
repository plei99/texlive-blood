"""omfonts: all 4 modes (-ofm2opl, -opl2ofm, -ovf2ovp, -ovp2ovf), all upstream omegafonts tests, formats, CLI."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegafonts/tests')
WTESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')


def read(base, name):
    with open(os.path.join(base, name), 'rb') as f:
        return f.read()


def cases():
    env = {'OFMFONTS': '.', 'OVFFONTS': '.', 'OPLFONTS': '.', 'OVPFONTS': '.'}
    # -opl2ofm cases
    for name in [
        'Cherokee.pl', 'adbjpn.opl', 'arabicr.pl', 'badopl.opl', 'charwd-r.pl',
        'check.opl', 'inbmp.opl', 'level1.opl', 'ligall.opl', 'ligbch.opl',
        'ligbdy.opl', 'ligblb.opl', 'ligblv.opl', 'ligloop1.opl', 'ligloop2.opl',
        'liguse.opl', 'ofontr0.pl', 'ofontr2.opl', 'ofontr3.opl', 'ofontv5.opl',
        'ofontv6.opl', 'overbmp.opl', 'overucs.opl', 'realnum.opl', 'repeat.opl',
        'sample0-h.opl', 'shorten.opl',
    ]:
        yield 'opl2ofm-' + name, {name: read(TESTS, name)}, ['-opl2ofm', name, 'out.ofm'], env

    # -ovp2ovf cases
    for name in [
        'OCherokee.ovp', 'arabic.ovp', 'badovp.ovp', 'charwd-v.vpl', 'ligblv.ovp',
        'ofontr1.vpl', 'ofontr2.ovp', 'ofontr3.ovp', 'ofontv4.vpl', 'ofontv5.ovp',
        'ofontv6.ovp', 'overbmp.ovp', 'overucs.ovp', 'sample.ovp', 'specialhex.ovp',
    ]:
        yield 'ovp2ovf-' + name, {name: read(TESTS, name)}, ['-ovp2ovf', name, 'out.ovf', 'out.ofm'], env
    yield 'ovp2ovf-omit-ofm', {'sample.ovp': read(TESTS, 'sample.ovp')}, ['-ovp2ovf', '-omit-ofm', 'sample.ovp', 'out.ovf', 'out.ofm'], env

    # -ofm2opl cases
    for name in ['badofm.ofm', 'check.ofm']:
        yield 'ofm2opl-' + name, {name: read(TESTS, name)}, ['-ofm2opl', '-verbose', name, 'out.opl'], env
    for name in ['ofontr0.tfm', 'ofontr2.ofm', 'ofontr3.ofm', 'vrepeat0.ofm', 'vrepeat1.ofm']:
        yield 'ofm2opl-' + name, {name: read(WTESTS, name)}, ['-ofm2opl', '-verbose', name, 'out.opl'], env
    yield 'ofm2opl-ascii-octal-upper', {'check.ofm': read(TESTS, 'check.ofm')}, ['-ofm2opl', '-char-format=ascii', '-num-format=octal', '-text-format=upper', 'check.ofm'], env
    yield 'ofm2opl-charcode-octal', {'ofontr0.tfm': read(WTESTS, 'ofontr0.tfm')}, ['-ofm2opl', '-charcode-format=octal', 'ofontr0.tfm'], env

    # -ovf2ovp cases
    for vf, ofm in [
        ('ofontr1.vf', 'ofontr1.tfm'),
        ('ofontr2.ovf', 'ofontr2.ofm'),
        ('ofontr3.ovf', 'ofontr3.ofm'),
        ('ofontv4.vf', 'ofontv4.tfm'),
        ('ofontv5.ovf', 'ofontv5.ofm'),
        ('ofontv6.ovf', 'ofontv6.ofm'),
        ('vrepeat1.ovf', 'vrepeat1.ofm'),
    ]:
        yield 'ovf2ovp-' + vf, {vf: read(WTESTS, vf), ofm: read(WTESTS, ofm)}, ['-ovf2ovp', '-verbose', vf, ofm, 'out.ovp'], env
    yield 'ovf2ovp-badovf', {'badovf.ovf': read(TESTS, 'badovf.ovf'), 'ofontr0.tfm': read(WTESTS, 'ofontr0.tfm')}, ['-ovf2ovp', 'badovf.ovf', 'ofontr0.tfm'], env

    # CLI / help / version / errors
    for a in (
        [], ['--help'], ['--version'],
        ['-ofm2opl', '--help'], ['-opl2ofm', '--help'], ['-ovf2ovp', '--help'], ['-ovp2ovf', '--help'],
        ['-ofm2opl', '--version'], ['-opl2ofm', '--version'], ['-ovf2ovp', '--version'], ['-ovp2ovf', '--version'],
        ['-ofm2opl'], ['-opl2ofm'], ['-ovf2ovp'], ['-ovp2ovf'],
        ['-ofm2opl', '-char-format=bad', '-num-format=bad', '-text-format=bad', '--help'],
        ['-bogus'],
    ):
        yield 'args-' + '_'.join(a), {}, a, env
