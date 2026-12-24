"""dvilj2p: DVI to HP LaserJet IIP PCL converter."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dviout-util', 'tests')


def cases():
    dvi = open(os.path.join(SRC, 'oldindep.dvi'), 'rb').read()
    pk = open(os.path.join(SRC, 'cmr10.pk'), 'rb').read()
    env = {'PKFONTS': '.:', 'TFMFONTS': '.:', 'MKTEXPK': '0'}
    files = {'oldindep.dvi': dvi, 'cmr10.300pk': pk}

    yield 'default-file', files, ['-M1', 'oldindep.dvi'], env
    yield 'duplex-landscape', files, ['-M1', '-d1', '-l', '-eout.lj', 'oldindep.dvi'], env
    yield 'duplex2-reverse', files, ['-M1', '-d2', '-r', '-p2', '-eout.lj', 'oldindep.dvi'], env
    yield 'version', {}, ['--version'], env
    yield 'usage', {}, [], env
