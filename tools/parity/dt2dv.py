"""dt2dv: convert human-readable DTL files back to binary DVI."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
EDITED = os.path.join(SRC, 'texk', 'dtl', 'edited.txt')


def cases():
    edited = open(EDITED, 'rb').read()
    yield 'upstream-edited', {'edited.txt': edited}, ['edited.txt', 'out.dvi'], {}
    yield 'stdout-mode', {'edited.txt': edited}, ['-so', 'edited.txt'], {}
    yield 'debug-mode', {'edited.txt': edited}, ['-debug', 'edited.txt', 'out.dvi'], {}
    yield 'minimal-valid', {'m.dtl': b"variety sequences-6\npre 2 25400000 473628672 1000 4 'test'\nbop 1 0 0 0 0 0 0 0 0 0 -1\n(Hi \\\\ \\( \\) \\\")\n\\0A\neop\npost 19 25400000 473628672 1000 100 100 1 1\npost_post 80 2 223 223 223 223\n"}, ['m.dtl', 'm.dvi'], {}
    yield 'grouped', {'g.dtl': b"variety sequences-6\n{pre 2 25400000 473628672 1000 2 'ok'}\n{bop 1 0 0 0 0 0 0 0 0 0 -1}\n{eop}\n{post 17 25400000 473628672 1000 0 0 0 1}\n{post_post 62 2 223 223 223 223}\n"}, ['-group', 'g.dtl', 'g.dvi'], {}
    yield 'wrong-bop-and-pad', {'w.dtl': b"variety sequences-6\npre 2 25400000 473628672 1000 1 'x'\nbop 1 0 0 0 0 0 0 0 0 0 99\neop\npost 999 25400000 473628672 1000 0 0 0 1\npost_post 999 2 223 223\n"}, ['w.dtl', 'w.dvi'], {}
    yield 'no-args', {}, [], {}
    yield 'one-arg', {'edited.txt': edited}, ['edited.txt'], {}
    yield 'three-args', {'edited.txt': edited}, ['edited.txt', 'a.dvi', 'b.dvi'], {}
    yield 'missing-file', {}, ['nosuch.dtl', 'out.dvi'], {}
    yield 'bad-variety', {'b.dtl': b'variety wrong\n'}, ['b.dtl', 'out.dvi'], {}
    yield 'unknown-cmd', {'b.dtl': b'variety sequences-6\nfoobar\n'}, ['b.dtl', 'out.dvi'], {}
