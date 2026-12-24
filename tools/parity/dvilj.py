"""dvilj: DVI to HP LaserJet PCL converter."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dviout-util', 'tests')
D2T = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dvi2tty', 'dvi2tty-src', 'test')


def cases():
    dvi = open(os.path.join(SRC, 'oldindep.dvi'), 'rb').read()
    pk = open(os.path.join(SRC, 'cmr10.pk'), 'rb').read()
    lig = open(os.path.join(D2T, 'ligtest.dvi'), 'rb').read()
    env = {'PKFONTS': '.:', 'TFMFONTS': '.:', 'MKTEXPK': '0'}
    files = {'oldindep.dvi': dvi, 'cmr10.300pk': pk}

    yield 'default-file', files, ['-M1', 'oldindep.dvi'], env
    yield 'stdout-quiet', files, ['-M1', '-q', '-e-', 'oldindep.dvi'], env
    yield 'reverse-range', files, ['-M1', '-r', '-f2', '-t3', '-eout.lj', 'oldindep.dvi'], env
    yield 'double-page', files, ['-M1', '-D', '-eout.lj', 'oldindep.dvi'], env
    yield 'offsets-copies-size', files, ['-M1', '-c2', '-s26', '-x5.5', '-y-3', '-g', '-z', '-A', '-eout.lj', 'oldindep.dvi'], env
    yield 'lig-rules-verbose', {'ligtest.dvi': lig, 'cmr10.300pk': pk}, ['-M1', '-v', '-w', '-eout.lj', 'ligtest'], env
    yield 'version', {}, ['--version'], env
    yield 'usage', {}, [], env
    yield 'missing', {}, ['nosuch.dvi'], env
