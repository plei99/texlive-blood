"""dvilj4: DVI to HP LaserJet 4 PCL converter (600dpi, compressed fonts/rasters)."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dviout-util', 'tests')
PS2PK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'ps2pk', 'tests')


def cases():
    dvi = open(os.path.join(SRC, 'oldindep.dvi'), 'rb').read()
    pk = open(os.path.join(SRC, 'cmr10.pk'), 'rb').read()
    env = {'PKFONTS': '.:', 'TFMFONTS': '.:', 'MKTEXPK': '0'}
    files300 = {'oldindep.dvi': dvi, 'cmr10.300pk': pk}
    files600 = {'oldindep.dvi': dvi, 'cmr10.600pk': pk}

    yield 'default-600-compressed', files600, ['-M1', 'oldindep.dvi'], env
    yield 'raw-fonts-n', files600, ['-M1', '-n', '-eout.lj', 'oldindep.dvi'], env
    yield 'res300-econo', files300, ['-M1', '-R300', '-E', '-d1', '-l', '-eout.lj', 'oldindep.dvi'], env
    yield 'lj6-econo', files600, ['-M1', '-V6', '-E', '-s26', '-eout.lj', 'oldindep.dvi'], env
    yield 'raster-c0-c2-c3', files600, ['-M1', '-Y0', '-C2', '-W0', '-eout.lj', 'oldindep.dvi'], env
    yield 'raster-c3', files600, ['-M1', '-Y0', '-C3', '-W0', '-eout.lj', 'oldindep.dvi'], env
    yield 'version', {}, ['--version'], env
    yield 'usage', {}, [], env
