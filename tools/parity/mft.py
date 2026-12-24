"""MFT: real .mf and .mp files from TeX Live, upstream tests, styles, change files, and broken inputs."""
import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join(ROOT, 'texlive-release/texmf-dist')
SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def pick(pattern, n):
    xs = sorted(glob.glob(os.path.join(REL, pattern), recursive=True))
    if len(xs) <= n:
        return xs
    step = max(1, len(xs) // n)
    return xs[::step][:n]


def cases():
    # Upstream mft.test input (io.mf + io.mft? check tests/io*)
    io_mf = os.path.join(SRC, 'tests/io.mf')
    if os.path.exists(io_mf):
        yield 'upstream-io', {'io.mf': read(io_mf)}, ['io'], {}

    # Real .mf files from texlive-release (including big ones like plain.mf, cmbase.mf, logo.mf, etc.)
    for p in pick('metafont/**/*.mf', 40) + pick('fonts/source/**/*.mf', 60):
        tag = os.path.relpath(p, REL).replace('/', '_').replace('.mf', '')
        yield 'mf-' + tag, {'in.mf': read(p)}, ['in.mf'], {}

    # Real .mp files from texlive-release (with .mp suffix auto-detect and -metapost)
    for i, p in enumerate(pick('metapost/**/*.mp', 40)):
        tag = os.path.relpath(p, REL).replace('/', '_').replace('.mp', '')
        args = ['in.mp'] if i % 2 == 0 else ['-metapost', 'in']
        yield 'mp-' + tag, {'in.mp': read(p)}, args, {}

    # Multiple styles, custom style, cmbase.mft, e.mft.
    cmr = pick('fonts/source/public/cm/cmr10.mf', 1)
    if cmr:
        yield 'style-cmbase', {'cmr10.mf': read(cmr[0])}, ['-style=plain', '-style=cmbase', 'cmr10'], {}
        yield 'style-e', {'cmr10.mf': read(cmr[0])}, ['-style=e', 'cmr10'], {}

    # Synthetic MF + MP + change file + style file covering every MFT feature and error.
    syn_mf = b'''% Comment with |x + 1/2| and trailing \\
%% raw TeX line
%%% def mydef
%%%% ignored line
mydef foo(expr a, b) =
  numeric x, y;
  x := 1/2 + 3.14 + .5 + a1b2 + z_1# + good.x + x';
  y := a <= b and a >= b or a <> b;
  message "hello world";
  input subfile;
  if x = 1: y := x +-+ 2; fi
  \\ \\\\ .. ... : :: ||: &
enddef;
'''
    yield 'syn-mf', {'s.mf': syn_mf}, ['s'], {}

    syn_mp = b'''verbatimtex
\\documentclass{article}
\\begin{document}
etex
beginfig(1);
  color c;
  path p;
  p := (0,0)..(10,10);
  draw p withcolor red;
  label(btex $x^2$ etex, (5,5));
endfig;
end.
'''
    yield 'syn-mp', {'s.mp': syn_mp}, ['s.mp'], {}
    yield 'syn-mp-flag', {'s.mp': syn_mp}, ['-metapost', 's'], {}

    # Change file tests.
    ch_ok = b'@x\n  x := 1;\n@y\n  x := 2;\n@z\n'
    yield 'chg-ok', {'a.mf': b'  x := 1;\n', 'a.ch': ch_ok}, ['-change=a', 'a'], {}
    yield 'chg-unmatched', {'a.mf': b'  x := 9;\n', 'a.ch': ch_ok}, ['-change=a.ch', 'a.mf'], {}
    yield 'chg-eof-in-mf', {'a.mf': b'a\n', 'a.ch': b'@x\na\nb\n@y\nc\n@z\n'}, ['-change=a', 'a'], {}
    yield 'chg-mismatch', {'a.mf': b'a\nx\n', 'a.ch': b'@x\na\nb\n@y\nc\n@z\n'}, ['-change=a', 'a'], {}

    # Broken inputs & diagnostics.
    bads = {
        'incomplete-str': b'message "unclosed\n',
        'bad-triple-pct': b'%%% 123\n',
        'long-line': b'x := ' + b'a' * 95 + b';\n',
        'nul-del': b'x := 1;\x00\x7f\n',
        'crlf': b'x := 1;\r\ny := 2;\r\n',
        'empty': b'',
        'style-err': b'x := 1;\n',
    }
    for name, data in bads.items():
        if name == 'style-err':
            yield 'bad-style-err', {'b.mf': data, 'bad.mft': b'%%% 123\n'}, ['-style=bad', 'b'], {}
        else:
            yield 'bad-' + name, {'b.mf': data}, ['b'], {}

    # CLI args and missing files.
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['--bogus'], ['nosuch'], ['-metapost', 'nosuch'], ['-style=nosuch', 'a'], ['-change=nosuch', 'a']):
        files = {'a.mf': b'x := 1;\n'} if 'a' in a else {}
        yield 'args-' + '_'.join(a), files, a, {}
