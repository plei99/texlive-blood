"""TANGLE: every WEB/change pair in the upstream tree, all options, and broken inputs."""
import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def cases():
    # Every *.web (and matching *.ch if present) in upstream texk/web2c.
    webs = sorted(glob.glob(os.path.join(SRC, '**', '*.web'), recursive=True))
    for w in webs:
        rel = os.path.relpath(w, SRC)
        tag = rel.replace('/', '_').replace('.web', '')
        base = os.path.splitext(w)[0]
        ch = base + '.ch'
        # Skip otangle-only omega webs that require otangle (16-bit chars) unless release tangle handles them;
        # actually run ALL of them — release tangle is the oracle!
        files = {'in.web': read(w)}
        yield 'web-' + tag, files, ['in.web'], {}
        if os.path.exists(ch):
            files_ch = {'in.web': read(w), 'in.ch': read(ch)}
            yield 'webch-' + tag, files_ch, ['in.web', 'in.ch'], {}

    # Upstream cftest with explicit names and third arg.
    cfw = read(os.path.join(SRC, 'cftests/cftest.web'))
    cfc = read(os.path.join(SRC, 'cftests/cftest.ch'))
    yield 'cftest-pair', {'cftest.web': cfw, 'cftest.ch': cfc}, ['cftest', 'cftest'], {}
    yield 'cftest-dash-out', {'cftest.web': cfw}, ['cftest', '-', 'out'], {}
    yield 'cftest-dot-out', {'cftest.web': cfw}, ['cftest', '-', 'sub.out.p'], {}

    # Options on pooltype.web and glue.web.
    pt = read(os.path.join(SRC, 'pooltype.web'))
    for opt in (
        ['-uppercase'],
        ['-lowercase'],
        ['-mixedcase'],
        ['-underline'],
        ['-underlines'],
        ['-strict'],
        ['-loose'],
        ['-strict', '-lowercase', '-underline'],
        ['-length=5'],
        ['-length=0'],
        ['-length=99'],
        ['-uppercase', '-underline', '-length=12'],
    ):
        yield 'opt-' + '_'.join(opt), {'in.web': pt}, opt + ['in.web'], {}

    # Synthetic WEB exercises covering macros, strings, hex/octal, pool, verbatim, comments, errors.
    good = b'''limbo text
@* Intro.
@d foo = 10 + @'17 - @"1A + 5
@d bar(#) == (# + 1)
@d baz[#] == [# * 2]
@d simple == 42
@p program p;
var x_a, x_b: integer;
begin
  x_a := foo + bar(simple) + baz[3];
  writeln("hello world", "a", "", "a""b@@c", 'it''s @@ ok');
  x_b := @$ + 1.5e-3 + 2E+4 + .25;
  @{ meta @{ nested @} comment @}
  @=verbatim @@ text@> @\\
  @<Section one@>;
  @<Sec...@>;
end.
@ @<Section one@>=
x_a := x_a + 1
@ @<Section one@>+=
; x_b := x_b - 1
'''
    yield 'syn-good', {'s.web': good}, ['s'], {}
    yield 'syn-good-opts', {'s.web': good}, ['-uppercase', '-underline', '-length=8', 's', '-', 'custom.p'], {}

    # Broken inputs and error paths.
    bads = {
        'no-output': b'@* Just text.\n',
        'id-conflict': b'@p program p; var foo_bar, foobar: integer; begin end.\n',
        'dup-def': b'@d aa = 1\n@d aa = 2\n@p begin x := aa end.\n',
        'already-appeared': b'@p begin x := aa end.\n@ @d aa = 1\n',
        'bad-def-short': b'@d a = 1\n@p begin end.\n',
        'bad-def-start': b'@d aa : 1\n@p begin end.\n',
        'use-eqeq-paren': b'@d mm(#) = # + 1\n@p begin x := mm(2) end.\n',
        'use-eqeq-brack': b'@d mm[#] = # + 1\n@p begin x := mm[2] end.\n',
        'bad-num': b'@d aa = 1; 2\n@d bb = foo\n@p begin x := aa + bb end.\n',
        'big-num': b'@d aa = 2147483647\n@d bb = 1073741824\n@p begin x := 9999999999 + @\'77777777777 + @"FFFFFFFF end.\n',
        'two-nums': b'@p begin x := 1 2 3 end.\n',
        'missing-param': b'@d mm(#) == #\n@p begin x := mm + 1 end.\n',
        'missing-paren': b'@d mm(#) == (# + (1\n@p begin x := mm(2) end.\n',
        'extra-paren': b'@d mm(#) == #)\n@p begin x := mm(2) end.\n',
        'missing-brack': b'@d mm[#] == [# + [1\n@p begin x := mm[2] end.\n',
        'extra-brack': b'@d mm[#] == #]\n@p begin x := mm[2] end.\n',
        'missing-section': b'@p begin @<Missing@> end.\n',
        'ambig-prefix': b'@p begin @<Alpha one@>; @<Alpha two@>; @<Alpha...@>; @<NoMatch...@> end.\n@ @<Alpha one@>= a\n@ @<Alpha two@>= b\n',
        'incompat-sec': b'@p begin @<Foo@>; @<Foo bar@> end.\n',
        'unclosed-str': b'@p begin x := \'unclosed\n; y := "unclosed\n end.\n',
        'unclosed-verb': b'@p begin @=unclosed\n end.\n',
        'unclosed-comment': b'@p begin { unclosed\n@ next section\n',
        'eof-comment': b'@p begin { unclosed',
        'extra-brace': b'@p begin } @} @{ end.\n',
        'bad-at-in-pascal': b'@p begin @d foo = 1\n end.\n',
        'missing-eq': b'@ @<Sec@> a := 1\n',
        'unclosed-secname': b'@p begin @<Sec\n@ next\n',
        'bad-ctrl': b'@p begin @t foo @d bar @> end.\n',
        'long-str': b'@p begin x := "' + b'a' * 110 + b'"; y := \'' + b'b' * 80 + b'\' end.\n',
        'single-at-str': b'@p begin x := \'a@b\'; y := "c@d" end.\n',
        'crlf': b'@* Hi.\r\n@p begin\r\n x := 1;\r\nend.\r\n',
        'nul-del': b'@* Hi\x00\x7f.\n@p begin x := 1 end.\n',
        'no-trailing-nl': b'@p begin x := 1 end.',
        'unclosed-param-macro': b'@d bar(#) == (# + 1)\n@p begin x := bar(1; end.\n',
        'ctrl-text-eof': b'@p begin @t foo',
    }
    for name, data in bads.items():
        yield 'bad-' + name, {'b.web': data}, ['b'], {}

    # Change file errors.
    ch_cases = {
        'unmatched': (b'@p begin x := 1 end.\n', b'@x\nno such line\n@y\nx := 2\n@z\n'),
        'mismatch-mid': (b'@p begin\nx := 1;\ny := 2;\nend.\n', b'@x\nx := 1;\nz := 9;\n@y\nx := 9;\n@z\n'),
        'stray-yz': (b'@p begin x := 1 end.\n', b'@y\n@z\n'),
        'eof-after-x': (b'@p begin x := 1 end.\n', b'@x\n'),
        'eof-before-y': (b'@p begin x := 1 end.\n', b'@x\n@p begin x := 1 end.\n'),
        'eof-without-z': (b'@p begin x := 1 end.\n', b'@x\n@p begin x := 1 end.\n@y\n@p begin x := 2 end.\n'),
        'web-eof-in-change': (b'@p begin\n', b'@x\n@p begin\nmore\n@y\n@p end.\n@z\n'),
        'upper-xyz': (b'@p begin x := 1 end.\n', b'@X\n@p begin x := 1 end.\n@Y\n@p begin x := 2 end.\n@Z\n'),
    }
    for name, (w, c) in ch_cases.items():
        yield 'chg-' + name, {'a.web': w, 'a.ch': c}, ['a', 'a'], {}

    # CLI args and missing files.
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['--bogus'], ['nosuch'], ['a', 'nosuch']):
        files = {'a.web': b'@p begin end.\n'} if a and a[0] == 'a' else {}
        yield 'args-' + '_'.join(a), files, a, {}
