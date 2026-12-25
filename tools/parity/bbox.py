"""bbox: raw PBM (P4) and PPM (P6) bounding box calculator."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
PLOT_PBM = os.path.join(SRC, 'utils', 'ps2eps', 'tests', 'plot.pbm')


def make_p4(w, h, pixels, comment=None):
    bw = (w + 7) // 8
    rows = bytearray(bw * h)
    for x, y in pixels:
        rows[y * bw + (x // 8)] |= 1 << (7 - (x % 8))
    hdr = b'P4\n'
    if comment:
        hdr += comment
    hdr += f'{w} {h}\n'.encode()
    return hdr + bytes(rows)


def make_p6(w, h, pixels, maxval=255, comment=None):
    rows = bytearray([maxval] * (w * h * 3))
    for x, y, rgb in pixels:
        off = (y * w + x) * 3
        rows[off:off + 3] = bytes(rgb)
    hdr = b'P6\n'
    if comment:
        hdr += comment
    hdr += f'{w} {h}\n{maxval}\n'.encode()
    return hdr + bytes(rows)


def cases():
    plot = open(PLOT_PBM, 'rb').read()
    yield 'upstream-plot-r20', {'plot.pbm': plot}, ['-r', '20', 'plot.pbm'], {}
    yield 'upstream-plot-default', {'plot.pbm': plot}, ['plot.pbm'], {}
    yield 'upstream-plot-loose', {'plot.pbm': plot}, ['-l', '-r', '20', 'plot.pbm'], {}
    yield 'upstream-plot-r300', {'plot.pbm': plot}, ['-r', '300', 'plot.pbm'], {}
    yield 'upstream-plot-loose-r300', {'plot.pbm': plot}, ['-l', '-r', '300', 'plot.pbm'], {}

    p4_simple = make_p4(20, 15, [(3, 2), (17, 12)], comment=b'# comment line 1\n# line 2\n')
    yield 'p4-simple', {'a.pbm': p4_simple}, ['a.pbm'], {}
    yield 'p4-simple-loose', {'a.pbm': p4_simple}, ['-l', 'a.pbm'], {}
    yield 'p4-simple-r144', {'a.pbm': p4_simple}, ['-r', '144', 'a.pbm'], {}
    yield 'p4-multi-bit-byte', {'a.pbm': make_p4(16, 4, [(0, 1), (5, 1), (10, 2), (15, 2)])}, ['a.pbm'], {}
    yield 'p4-blank', {'a.pbm': make_p4(16, 16, [])}, ['a.pbm'], {}
    yield 'p4-single-pixel', {'a.pbm': make_p4(10, 10, [(0, 0)])}, ['-l', 'a.pbm'], {}
    yield 'p4-truncated', {'a.pbm': p4_simple[:-5]}, ['a.pbm'], {}

    p6_simple = make_p6(12, 10, [(2, 1, (0, 0, 0)), (9, 8, (255, 0, 255))], comment=b'# ppm\n')
    yield 'p6-simple', {'a.ppm': p6_simple}, ['a.ppm'], {}
    yield 'p6-loose-r100', {'a.ppm': p6_simple}, ['-l', '-r', '100', 'a.ppm'], {}
    yield 'p6-maxval15', {'a.ppm': make_p6(8, 8, [(1, 1, (15, 14, 15)), (6, 5, (0, 0, 0))], maxval=15)}, ['a.ppm'], {}

    # Errors & flags
    yield 'help-h', {}, ['-h'], {}
    yield 'help-long', {}, ['--help'], {}
    yield 'version-V', {}, ['-V'], {}
    yield 'version-long', {}, ['--version'], {}
    yield 'bad-opt', {}, ['-z'], {}
    yield 'missing-file', {}, ['nosuch.pbm'], {}
    yield 'empty-file', {'e.pbm': b''}, ['e.pbm'], {}
    yield 'bad-magic', {'e.pbm': b'P5\n10 10\n255\n'}, ['e.pbm'], {}
    yield 'eof-after-magic', {'e.pbm': b'P4\n'}, ['e.pbm'], {}
    yield 'eof-after-size-p6', {'e.ppm': b'P6\n10 10\n'}, ['e.ppm'], {}
    yield 'missing-r-val', {'a.pbm': p4_simple}, ['-r'], {}
    # Regression: P4 padding bits past width still advance x before loop break (matching bbox.c)
    yield 'p4-padding-bit', {'a.pbm': b'P4\n10 2\n\x00\x00\x80\x20'}, ['a.pbm'], {}
