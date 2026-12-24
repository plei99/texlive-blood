"""pk2bm: extract glyphs from PK fonts as X11 bitmaps, dots, or hex."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
PS2PK_TESTS = os.path.join(SRC, 'texk', 'ps2pk', 'tests')


def cases():
    sym = open(os.path.join(PS2PK_TESTS, 'Symbol10.300pk'), 'rb').read()
    lmmi = open(os.path.join(PS2PK_TESTS, 'lmmi12.600pk'), 'rb').read()

    yield 'sym-hex-a', {'Symbol10.300pk': sym}, ['-h', '-ca', 'Symbol10.300pk'], {}
    yield 'sym-pix-oct141', {'Symbol10.300pk': sym}, ['-b', '-o141', 'Symbol10.300pk'], {}
    yield 'sym-xbm-a', {'Symbol10.300pk': sym}, ['-ca', 'Symbol10.300pk'], {}
    # Note: -W 40 on a 29px glyph triggers an OOB heap read in upstream pk2bm.c (col-dw<W reads 3 words/row from a 2-word/row malloc); use -W 32 (valid)
    yield 'sym-xbm-A-WH', {'Symbol10.300pk': sym}, ['-c', 'A', '-W', '32', '-H', '40', 'Symbol10.300pk'], {}
    yield 'sym-pix-W32H32', {'Symbol10.300pk': sym}, ['-b', '-c', 'a', '-W32', '-H32', 'Symbol10.300pk'], {}
    yield 'sym-hex-W30H30', {'Symbol10.300pk': sym}, ['-h', '-o', '141', '-W30', '-H30', 'Symbol10.300pk'], {}
    yield 'sym-combined-flags', {'Symbol10.300pk': sym}, ['-bca', 'Symbol10.300pk'], {}
    yield 'sym-missing-char', {'Symbol10.300pk': sym}, ['-b', '-o0', 'Symbol10.300pk'], {}

    yield 'lmmi-pix-a', {'lmmi12.600pk': lmmi}, ['-b', '-ca', 'lmmi12.600pk'], {}
    yield 'lmmi-hex-A', {'lmmi12.600pk': lmmi}, ['-h', '-cA', 'lmmi12.600pk'], {}
    yield 'lmmi-xbm-x', {'lmmi12.600pk': lmmi}, ['-cx', 'lmmi12.600pk'], {}

    # Errors
    yield 'no-args', {}, [], {}
    yield 'bad-opt', {}, ['-z', 'Symbol10.300pk'], {}
    yield 'missing-opt-val', {}, ['-c'], {}
    yield 'missing-file', {}, ['-ca', 'nosuch.pk'], {}
    yield 'bad-pre', {'bad.pk': b'\x00\x00\x00'}, ['-ca', 'bad.pk'], {}
    yield 'bad-ver', {'bad.pk': b'\xf7\x00\x00'}, ['-ca', 'bad.pk'], {}
    yield 'trunc', {'bad.pk': sym[:15]}, ['-ca', 'bad.pk'], {}
