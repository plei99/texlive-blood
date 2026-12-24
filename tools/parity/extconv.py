"""extconv: CJK preprocessor escaping high-bit two-byte sequences (stdin -> stdout)."""
import os, subprocess, sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
CJK_TESTS = os.path.join(SRC, 'texk', 'cjkutils', 'tests')


def cases():
    # run.py feeds DEVNULL on stdin; still verifies empty-input banner output and exit code
    yield 'empty-stdin', {}, [], {}
    yield 'ignored-args', {}, ['foo', '-x'], {}


def stdin_cases():
    tex = open(os.path.join(CJK_TESTS, 'extconv.tex'), 'rb').read()
    yield 'upstream-extconv-tex', tex
    yield 'empty', b''
    yield 'ascii-only', b'Hello, World!\n\\documentclass{article}\n'
    yield 'boundary-bytes', bytes([0x00, 0x7f, 0x80, 0x81, 0x41, 0xfe, 0xff, 0xff, 0x81])
    yield 'trailing-high', b'abc\x81'
    yield 'all-pairs', bytes([b for b in range(0x80, 0x100) for _ in (0, 1)])
    yield 'large-cjk', tex * 400


if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ref = os.path.join(root, 'texlive-release/bin/ref/extconv')
    new = os.path.join(root, 'texlive-release/bin/new/extconv')
    bad = 0
    all_cases = list(stdin_cases())
    for name, data in all_cases:
        a = subprocess.run([ref], input=data, capture_output=True)
        b = subprocess.run([new], input=data, capture_output=True)
        if (a.returncode, a.stdout, a.stderr) != (b.returncode, b.stdout, b.stderr):
            bad += 1
            print(f'DIFFERS {name}: rc=({a.returncode},{b.returncode}) out=({len(a.stdout)},{len(b.stdout)})')
    print(f'{len(all_cases)} stdin cases, {bad} differ')
    sys.exit(bad > 0)
