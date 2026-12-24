"""dvilj4l: DVI to HP LaserJet 4L PCL converter (300dpi, PJL + compressed fonts)."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dviout-util', 'tests')


def cases():
    dvi = open(os.path.join(SRC, 'oldindep.dvi'), 'rb').read()
    pk = open(os.path.join(SRC, 'cmr10.pk'), 'rb').read()
    env = {'PKFONTS': '.:', 'TFMFONTS': '.:', 'MKTEXPK': '0'}
    files = {'oldindep.dvi': dvi, 'cmr10.300pk': pk}

    yield 'default-300-compressed', files, ['-M1', 'oldindep.dvi'], env
    yield 'raw-n-econo', files, ['-M1', '-n', '-E', '-eout.lj', 'oldindep.dvi'], env
    yield 'version', {}, ['--version'], env
    yield 'usage', {}, [], env
