"""WEAVE: every WEB/change pair in the upstream tree, all options, and broken inputs."""
import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def cases():
    webs = sorted(glob.glob(os.path.join(SRC, '**', '*.web'), recursive=True))
    for w in webs:
        rel = os.path.relpath(w, SRC)
        tag = rel.replace('/', '_').replace('.web', '')
        base = os.path.splitext(w)[0]
        ch = base + '.ch'
        files = {'in.web': read(w)}
        yield 'web-' + tag, files, ['in.web'], {}
        if os.path.exists(ch):
            files_ch = {'in.web': read(w), 'in.ch': read(ch)}
            yield 'webch-' + tag, files_ch, ['in.web', 'in.ch'], {}

    # Options -p, -x, -p -x, 3-arg output name, '-' null change file.
    pt = read(os.path.join(SRC, 'pooltype.web'))
    ptc = read(os.path.join(SRC, 'pooltype.ch'))
    for opt in (['-p'], ['-x'], ['-p', '-x']):
        yield 'opt-' + '_'.join(opt), {'in.web': pt, 'in.ch': ptc}, opt + ['in.web', 'in.ch'], {}
    yield 'dash-out', {'in.web': pt}, ['in.web', '-', 'custom'], {}

    # Synthetic WEB covering TeX text, comments, |pascal| in text/comments/module names,
    # formatting (@/, @#, @+, @;, @,, @|, @&, @t, @=, @', @", @$, @!, @?, @^, @:, @., @f, @d, @p, @<).
    syn = b'''% limbo comment
\\def\\foo{bar}
@* First section.
Some text with |x + 1| and @'17 and @"AB and @@.
Index entries: @^roman entry@> @:macro entry@> @.typewriter entry@> @! |def_id| @? |use_id|.
@f my_begin == begin
@f my_end == end
@d my_mac(#) == (# + 1) { comment with |a_b| inside }
@p program test;
const c = 1.5e-2;
type t = record a: integer; case b: boolean of true: (x: real); end;
var i, j: integer;
begin
  @<Section with |x + 1| inside@>;
  for i := 1 to 10 do
    while j > 0 do
      if i <> j then repeat j := j - 1 until j <= 0
      else goto 10;
  @=verbatim @@ text@> @t\\hbox{hi}@> @, @| @/ @# @+ @; @& @$ @\\
  writeln('hello_world', "a b $ % # ^ _ ~ & { } \\ ` '");
end.
@ @<Section with |x + 1| inside@>=
i := i + 1; { comment }
@ @<Section with ...@>+=
j := j + 1
'''
    yield 'syn-full', {'s.web': syn}, ['s'], {}
    yield 'syn-full-px', {'s.web': syn}, ['-p', '-x', 's'], {}

    # Broken inputs & diagnostics.
    bads = {
        'bad-limbo-at': b'bad @x in limbo\n@* Sec.\n',
        'extra-gt': b'@* Sec.\n@> text\n@p begin end.\n',
        'unknown-cc': b'@* Sec.\n@q text\n@p begin end.\n',
        'tex-only-err': b'@* Sec.\n@t foo@> @=bar@> @{ @} @$ @, @| @/ @# @+ @& @;\n@p begin end.\n',
        'bad-def': b'@* Sec.\n@d 123\n@f foo\n@p begin end.\n',
        'missing-eq': b'@* Sec.\n@<Mod@> begin end.\n',
        'never-def-use': b'@* Sec.\n@p begin @<Undef@> end.\n@ @<Unused@>= x := 1\n',
        'ambig-nomatch': b'@* Sec.\n@p begin @<Abc one@>; @<Abc two@>; @<Abc...@>; @<Zzz...@> end.\n@ @<Abc one@>= a\n@ @<Abc two@>= b\n',
        'incompat': b'@* Sec.\n@p begin @<Foo@>; @<Foo bar@> end.\n',
        'unclosed-str': b'@* Sec.\n@p begin x := \'abc\n; y := "def\n end.\n',
        'unclosed-ctrl': b'@* Sec.\n@p begin @t abc\n end.\n',
        'bad-ctrl': b'@* Sec.\n@p begin @t abc @d @> end.\n',
        'unclosed-verb': b'@* Sec.\n@p begin @=abc\n end.\n',
        'unclosed-comment': b'@* Sec.\n@p begin { unclosed',
        'at-in-comment': b'@* Sec.\n@p begin { bad @a comment } end.\n',
        'missing-bar': b'@* Sec.\nText |x + 1\n@p begin end.\n',
        'extra-rbrace': b'@* Sec.\n@p begin } end.\n',
        'bad-mod-pascal': b'@* Sec.\n@p begin @<Mod |x@>; @<Mod2 @a@> end.\n@ @<Mod |x@>= a\n@ @<Mod2 @a@>= b\n',
        'single-at-str': b'@* Sec.\n@p begin x := \'a@b\' end.\n',
        'bad-in-pascal': b'@* Sec.\n@p begin @d a = 1 end.\n',
        'long-line': b'@* Sec.\n' + b'x' * 95 + b'\n@p begin end.\n',
        'comment-wrap': b'@* Sec.\n% ' + b'word ' * 25 + b'\n@p begin end.\n',
    }
    for name, data in bads.items():
        yield 'bad-' + name, {'b.web': data}, ['b'], {}

    # Change file cases (including changed modules & errors).
    ch_cases = {
        'changed-mod': (
            b'@* One.\n@p begin x := 1 end.\n@* Two.\n@p begin y := 2 end.\n',
            b'@x\n@p begin x := 1 end.\n@y\n@p begin x := 9 end.\n@z\n',
        ),
        'unmatched': (b'@* One.\n@p begin x := 1 end.\n', b'@x\nno match\n@y\nhi\n@z\n'),
        'mismatch-mid': (b'@* One.\na\nb\n', b'@x\na\nc\n@y\nd\n@z\n'),
        'eof-without-z': (b'@* One.\na\n', b'@x\na\n@y\nb\n'),
    }
    for name, (w, c) in ch_cases.items():
        yield 'chg-' + name, {'a.web': w, 'a.ch': c}, ['a', 'a'], {}

    # CLI args and missing files.
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['--bogus'], ['nosuch'], ['-p', 'nosuch'], ['a', 'nosuch']):
        files = {'a.web': b'@* One.\n@p begin end.\n'} if a and a[0] == 'a' else {}
        yield 'args-' + '_'.join(a), files, a, {}
