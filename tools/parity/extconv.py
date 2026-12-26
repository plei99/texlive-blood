"""extconv: CJK preprocessor escaping high-bit two-byte sequences (stdin -> stdout)."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
CJK_TESTS = os.path.join(SRC, 'texk', 'cjkutils', 'tests')


def cases():
    yield 'empty-stdin', {}, [], {}
    yield 'ignored-args', {}, ['foo', '-x'], {}
    for name, typed in stdin_cases():
        yield name + '-typed', {}, [], {}, typed


def stdin_cases():
    tex = open(os.path.join(CJK_TESTS, 'extconv.tex'), 'rb').read()
    yield 'upstream-extconv-tex', tex
    yield 'empty', b''
    yield 'ascii-only', b'Hello, World!\n\\documentclass{article}\n'
    yield 'boundary-bytes', bytes([0x00, 0x7f, 0x80, 0x81, 0x41, 0xfe, 0xff, 0xff, 0x81])
    yield 'trailing-high', b'abc\x81'
    yield 'all-pairs', bytes([b for b in range(0x80, 0x100) for _ in (0, 1)])
    yield 'large-cjk', tex * 400
