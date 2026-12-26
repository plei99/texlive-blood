"""histretch: convert binary .hnt HINT files into long ASCII .hint files."""
import os, struct, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/hitexdir/doc')
TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/hitexdir/tests')
REF = os.path.join(ROOT, 'texlive-release/bin/ref')


def _make_sample_hnt(hint_text, aux_files=None, compress=False):
    with tempfile.TemporaryDirectory() as d:
        hp = os.path.join(d, 'sample.hint')
        with open(hp, 'wb') as f:
            f.write(hint_text.encode('utf-8'))
        for name, data in (aux_files or {}).items():
            p = os.path.join(d, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                f.write(data)
        args = [os.path.join(REF, 'hishrink')]
        if compress:
            args.append('-c')
        args.append(hp)
        r = subprocess.run(args, cwd=d, capture_output=True)
        assert r.returncode == 0, r.stderr.decode('latin-1')
        return open(os.path.join(d, 'sample.hnt'), 'rb').read()


def _make_hitex_hnt(tex_name):
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ)
        env['TEXMFCNF'] = os.path.join(ROOT, 'texlive-release/texmf-dist/web2c')
        env['TEXINPUTS'] = TESTS + ':'
        env['TFMFONTS'] = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tests') + ':'
        env['T1FONTS'] = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tests') + ':'
        r = subprocess.run(
            [os.path.join(REF, 'hitex'), '-ini', '-interaction=nonstopmode', os.path.join(TESTS, tex_name)],
            cwd=d, env=env, capture_output=True,
        )
        assert r.returncode == 0, r.stdout.decode('latin-1') + r.stderr.decode('latin-1')
        stem = os.path.splitext(tex_name)[0]
        return open(os.path.join(d, stem + '.hnt'), 'rb').read()


RICH_HINT = """HINT 2.2 synthetic feature test
<directory 4
 <section 3 '/fake/font.tfm'>
 <section 4 '/fake/img.png'>
>
<definitions
 <max
  <font 2>
  <int 25>
  <dimen 12>
  <xdimen 4>
  <glue 16>
  <ligature 2>
  <disc 2>
  <language 8>
  <rule 2>
  <image 2>
  <leaders 2>
  <baseline 2>
  <param 2>
  <stream 2>
  <page 2>
  <range 3>
  <label 300>
  <outline 2>
  <color 3>
 >
 <int *23 +12345>
 <int *24 -500>
 <int *1 *0>
 <dimen *10 12.5pt>
 <dimen *11 1in>
 <dimen *1 *0>
 <xdimen *3 5pt+0.5h-0.25v>
 <glue *15 10pt plus 2fil minus 1fill>
 <glue *3 *0>
 <language *0 'english'>
 <language *7 'german'>
 <font *0 'cmr10' 10pt 3 3
  <glue 3.3333pt plus 1.6667pt minus 1.1111pt>
  <disc "-" <>>
  <penalty *0 +100>
  <kern *1 ! 0.5pt>
  <glue *2 4pt plus 1pt>
 >
 <font *1 'test''font' 12pt 3
  <glue *0>
  <disc ! 1 "-" <>>
 >
 <rule *0 0.4pt 0pt _>
 <rule *1 | | 10pt>
 <ligature *0 *0 'f' "fi">
 <ligature *1 *0 0x00E9 "abcdefg">
 <disc *0 "a" "b">
 <leaders *0 <glue *1> center <rule 1pt 0pt _>>
 <leaders *1 <glue *0> expand <hbox 1pt 0pt 2pt <>>>
 <baseline *1 1pt <glue 12pt> <glue *3>>
 <param *1 <int *1 +150> <dimen *4 2pt> <glue *9 5pt>>
 <color *0 <<0x112233FF 0x44556600> <0x778899FF> <0xAABBCCFF>> <<0xFFEEDDCC>>>
 <color *2 <<<10 20 30 40> <50 60 70>>>>
 <unknown 0xEE 2 1>
 <page *1 'main' 2 <glue *0> 10pt <xdimen 100pt> <xdimen 200pt>
  <<hbox 10pt 0pt 100pt <<stream *1>>>>
  <stream *1 <xdimen 50pt> 500 * *2 250 <> <xdimen 10pt> <glue *0> <> <glue *0>>
  <stream *2 first <> <xdimen 5pt> <glue *0> <> <glue *0>>
 >
 <outline *0 0 "Top Section">
 <outline *1 2 "Sub Section">
 <outline *260 1 "Peer Section">
>
<content
 <range *1 on>
 <label *0 top>
 <language *0>
 <language *7>
 <color *2>
 <par *1 *1 "Hello \\0world\\F1\\ \\a \\P23\\ \\K10\\ \\L0\\ \\D0\\ \\G15\\ \\S7\\ \\R0\\ \\@ \\<\\>\\\"\\\\\\ \\-\\C7\\\\C233\\-end<kern ! 1pt><glyph 233 *0><glyph 7 *0><glyph '''' *0>">
 <par 10pt+0.5h *1 <<glyph 'A' *0> <label *1 bot> <link *260 on *2> <glyph 'B' *0> <link *260 off>>>
 <par 10pt+0.5h <<int *1 +50>> <<kern ! xdimen *3> <kern *10> <kern 2pt+0.1v> <penalty *23> <penalty -10000>>>
 <math on>
 <math *1 <hbox 5pt 1pt 20pt <<glyph 'x' *0>>> <<glyph 'y' *0>>>
 <math <<int *1 +10>> <<glyph 'z' *0>> <hbox 5pt 0pt 10pt <>>>
 <math off>
 <vbox 20pt 5pt 50pt shifted 2pt plus 1.5fil <<adjust <<penalty +100>>> <hset 10pt 2pt 30pt shifted 1pt plus 1pt minus 2pt <xdimen 40pt> <>> <vset top 10pt 2pt 30pt plus 1pt minus 1pt *1 <>>>>
 <hpack to *1 <<vpack top max depth 4pt add <xdimen 20pt> <>>>>
 <table h to *1 <<item <<rule *0>>> <item <rule *1>> <item 3 <rule *0>> <item 8 <rule *0>>> <<hbox 1pt 0pt 1pt <>>>>
 <image 4 1.5 width 20pt height 10pt <>>
 <image 4 2.0 width *1 height 10pt+0.1v <>>
 <image 4 2.0 width *1 height *2 <>>
 <unknown 0xEE 0x12 0x34 <xdimen 1pt>>
 <stream *1 *1 <<glyph 'S' *0>>>
 <label *260 mid>
 <color off>
 <range *1 off>
>
"""


def cases():
    rule_hnt = _make_hitex_hnt('rule.tex')
    hello_hnt = _make_hitex_hnt('hello.tex')
    hitexman = open(os.path.join(DOC, 'hitexman.hnt'), 'rb').read()
    hiformat = open(os.path.join(DOC, 'hiformat.hnt'), 'rb').read()
    rich_hnt = _make_sample_hnt(RICH_HINT, {
        'sample.abs/fake/font.tfm': b'TFMDATA' * 4,
        'sample.abs/fake/img.png': b'\x89PNG\r\n\x1a\n' + b'\x00' * 32,
    })
    rich_c_hnt = _make_sample_hnt(RICH_HINT, {
        'sample.abs/fake/font.tfm': b'TFMDATA' * 4,
        'sample.abs/fake/img.png': b'\x89PNG\r\n\x1a\n' + b'\x00' * 32,
    }, compress=True)

    # CLI flags
    yield 'help', {}, ['--help'], {}
    yield 'version', {}, ['--version'], {}
    yield 'no-args', {}, [], {}
    yield 'bad-opt', {}, ['-Z', 'a.hnt'], {}
    yield 'missing-d-arg', {}, ['-d'], {}
    yield 'missing-input-name', {}, ['-u'], {}
    yield 'extra-arg', {}, ['a.hnt', 'b.hnt'], {}
    yield 'missing-file', {}, ['nosuch.hnt'], {}
    yield 'empty-file', {'empty.hnt': b''}, ['empty.hnt'], {}

    # Real documents & options
    yield 'rule-default', {'rule.hnt': rule_hnt}, ['rule.hnt'], {}
    yield 'rule-no-ext', {'rule.hnt': rule_hnt}, ['rule'], {}
    yield 'rule-out-nested', {'rule.hnt': rule_hnt}, ['-o', 'sub/dir/out', 'rule.hnt'], {}
    yield 'rule-log', {'rule.hnt': rule_hnt}, ['-l', 'rule.hnt'], {}
    yield 'hello-default', {'hello.hnt': hello_hnt}, ['hello.hnt'], {}
    yield 'hello-aux', {'hello.hnt': hello_hnt}, ['-a', 'hello.hnt'], {}
    yield 'hitexman-default', {'hitexman.hnt': hitexman}, ['hitexman.hnt'], {}
    yield 'hitexman-utf8', {'hitexman.hnt': hitexman}, ['-u', 'hitexman.hnt'], {}
    yield 'hitexman-hex', {'hitexman.hnt': hitexman}, ['-x', 'hitexman.hnt'], {}
    yield 'hitexman-aux-force', {'hitexman.hnt': hitexman}, ['-a', '-f', 'hitexman.hnt'], {}
    yield 'hiformat-default', {'hiformat.hnt': hiformat}, ['hiformat.hnt'], {}

    # Rich synthetic coverage (uncompressed + compressed + aux existing warning + force)
    yield 'rich-uncompressed', {'rich.hnt': rich_hnt}, ['rich.hnt'], {}
    yield 'rich-compressed', {'rich.hnt': rich_c_hnt}, ['rich.hnt'], {}
    yield 'rich-utf8-hex', {'rich.hnt': rich_hnt}, ['-u', '-x', 'rich.hnt'], {}
    yield 'rich-aux-new', {'rich.hnt': rich_hnt}, ['-a', 'rich.hnt'], {}
    yield 'rich-aux-exists', {'rich.hnt': rich_hnt, 'rich.abs/fake/font.tfm': b'OLD'}, ['-a', 'rich.hnt'], {}
    yield 'rich-aux-force', {'rich.hnt': rich_hnt, 'rich.abs/fake/font.tfm': b'OLD'}, ['-a', '-f', 'rich.hnt'], {}

    # Damaged / malformed files
    yield 'bad-magic', {'bad.hnt': b'NOTH 2.2 foo\n'}, ['bad.hnt'], {}
    yield 'bad-version', {'bad.hnt': b'hint 3.0 foo\n'}, ['bad.hnt'], {}
    yield 'bad-no-space', {'bad.hnt': b'hintX2.2 foo\n'}, ['bad.hnt'], {}
    yield 'bad-no-dot', {'bad.hnt': b'hint 22 foo\n'}, ['bad.hnt'], {}
    yield 'bad-long-banner', {'bad.hnt': b'hint 2.2 ' + b'a' * 260}, ['bad.hnt'], {}
    yield 'newer-minor', {'bad.hnt': b'hint 2.5' + rule_hnt[8:]}, ['bad.hnt'], {}
    yield 'truncated-dir', {'bad.hnt': rule_hnt[:28]}, ['bad.hnt'], {}
    yield 'truncated-mid', {'bad.hnt': rule_hnt[:120]}, ['bad.hnt'], {}
    # Flip a closing tag byte in content
    corrupt = bytearray(rule_hnt)
    corrupt[-1] ^= 0x01
    yield 'corrupt-tag', {'bad.hnt': bytes(corrupt)}, ['bad.hnt'], {}
    # Regression: valid banner followed by truncated directory still flushes stretched banner
    yield 'banner-then-trunc-dir', {'bad.hnt': rule_hnt[:34]}, ['bad.hnt'], {}
    # Regressions: raw non-UTF-8 bytes in banner and zlib error text on damaged compressed section
    yield 'banner-non-utf8', {'bad.hnt': b'hint 2.2 HiTe\xbb\xd7\n' + rule_hnt[rule_hnt.index(b'\n') + 1:]}, ['bad.hnt'], {}
    bad_z = bytearray(rich_c_hnt)
    bad_z[-1] ^= 0xFF
    yield 'corrupt-zlib-adler', {'bad.hnt': bytes(bad_z)}, ['bad.hnt'], {}
