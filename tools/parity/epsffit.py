"""epsffit: fit an EPSF file into a constrained bounding box."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'psutils')
PLOT_EPS = os.path.join(SRC, 'tests', 'plot.eps')


def cases():
    plot = open(PLOT_EPS, 'rb').read()
    yield 'upstream-h', {'plot.eps': plot}, ['-c', '0', '0', '600', '368', 'plot.eps', 'out.eps'], {}
    yield 'upstream-v', {'plot.eps': plot}, ['-c', '0', '0', '500', '400', 'plot.eps', 'out.eps'], {}
    yield 'upstream-m', {'plot.eps': plot}, ['-m', '0', '0', '368', '500', 'plot.eps', 'out.eps'], {}
    yield 'rotate-showpage', {'plot.eps': plot}, ['-r', '-s', '10', '20', '300', '400', 'plot.eps'], {}
    yield 'aspect-centre', {'plot.eps': plot}, ['-a', '-c', '0', '0', '500', '200', 'plot.eps', 'out.eps'], {}
    yield 'rotate-centre', {'plot.eps': plot}, ['-r', '-c', '0', '0', '500', '400', 'plot.eps'], {}
    yield 'float-bbox', {'f.eps': b'%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 10.2 20.8 110.6 220.4\n%%EndComments\nnewpath stroke\n'}, ['-c', '0', '0', '200', '200', 'f.eps'], {}
    yield 'no-bbox', {'n.eps': b'%!PS-Adobe-3.0\nnewpath stroke\n'}, ['0', '0', '100', '100', 'n.eps'], {}
    yield 'version', {}, ['-v'], {}
    yield 'too-few-args', {'plot.eps': plot}, ['0', '0', '100'], {}
    yield 'missing-file', {}, ['0', '0', '100', '100', 'nosuch.eps'], {}
    # Regression: header-only file without non-comment body echoes last line (matching epsffit.c do-while)
    yield 'header-only-no-bbox', {'n.eps': b'%!PS-Adobe-3.0\n'}, ['0', '0', '100', '100', 'n.eps'], {}
