"""hishrink: convert long ASCII .hint files into binary .hnt files."""
import os, struct, subprocess, tempfile
import histretch

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/hitexdir/doc')
REF = os.path.join(ROOT, 'texlive-release/bin/ref')


def _stretch_hnt(hnt_bytes, extra_args=None):
    with tempfile.TemporaryDirectory() as d:
        hp = os.path.join(d, 'in.hnt')
        with open(hp, 'wb') as f:
            f.write(hnt_bytes)
        args = [os.path.join(REF, 'histretch')] + (extra_args or []) + [hp]
        r = subprocess.run(args, cwd=d, capture_output=True)
        assert r.returncode == 0, r.stderr.decode('latin-1')
        out = open(os.path.join(d, 'in.hint'), 'rb').read()
        aux = {}
        for base, _, names in os.walk(d):
            for n in names:
                p = os.path.join(base, n)
                rel = os.path.relpath(p, d)
                if rel not in ('in.hnt', 'in.hint'):
                    aux[rel] = open(p, 'rb').read()
        return out, aux


def _make_bmp(w, h, ppm=2835):
    hdr = bytearray(0x36)
    hdr[0:2] = b'BM'
    struct.pack_into('<I', hdr, 0x12, w)
    struct.pack_into('<I', hdr, 0x16, h)
    struct.pack_into('<I', hdr, 0x26, ppm)
    struct.pack_into('<I', hdr, 0x2A, ppm)
    return bytes(hdr)


def _make_png(w, h, with_phys=True):
    out = bytearray(b'\x89PNG\r\n\x1a\n')
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    out += struct.pack('>I', len(ihdr)) + b'IHDR' + ihdr + b'\x00\x00\x00\x00'
    if with_phys:
        phys = struct.pack('>IIB', 2835, 2835, 1)
        out += struct.pack('>I', len(phys)) + b'pHYs' + phys + b'\x00\x00\x00\x00'
    out += struct.pack('>I', 0) + b'IDAT' + b'\x00\x00\x00\x00'
    return bytes(out)


def _make_jpg(w, h):
    out = bytearray(b'\xFF\xD8')
    # JFIF APP0
    jfif = b'JFIF\x00\x01\x01\x01' + struct.pack('>HH', 72, 72) + b'\x00\x00'
    out += b'\xFF\xE0' + struct.pack('>H', len(jfif) + 2) + jfif
    # SOF0
    sof = struct.pack('>BHHB', 8, h, w, 3) + b'\x00' * 12
    out += b'\xFF\xC0' + struct.pack('>H', len(sof) + 2) + sof
    out += b'\xFF\xD9'
    return bytes(out)


def cases():
    rule_hnt = histretch._make_hitex_hnt('rule.tex')
    rule_hint, _ = _stretch_hnt(rule_hnt)
    hitexman_hnt = open(os.path.join(DOC, 'hitexman.hnt'), 'rb').read()
    hitexman_hint, hitexman_aux = _stretch_hnt(hitexman_hnt, ['-a'])
    hitexman_u_hint, _ = _stretch_hnt(hitexman_hnt, ['-u'])
    hitexman_x_hint, _ = _stretch_hnt(hitexman_hnt, ['-x'])

    # CLI flags
    yield 'help', {}, ['--help'], {}
    yield 'version', {}, ['--version'], {}
    yield 'no-args', {}, [], {}
    yield 'bad-opt', {}, ['-Z', 'a.hint'], {}
    yield 'missing-d-arg', {}, ['-d'], {}
    yield 'missing-input-name', {}, ['-c'], {}
    yield 'extra-arg', {}, ['a.hint', 'b.hint'], {}
    yield 'missing-file', {}, ['nosuch.hint'], {}

    # Rule round-trip
    yield 'rule-default', {'rule.hint': rule_hint}, ['rule.hint'], {}
    yield 'rule-no-ext', {'rule.hint': rule_hint}, ['rule'], {}
    yield 'rule-compress', {'rule.hint': rule_hint}, ['-c', 'rule.hint'], {}
    yield 'rule-out-nested', {'rule.hint': rule_hint}, ['-o', 'sub/out', 'rule.hint'], {}
    yield 'rule-log', {'rule.hint': rule_hint}, ['-l', 'rule.hint'], {}

    # Hitexman round-trip (default, compressed, utf8, hex)
    hm_files = {'in.hint': hitexman_hint}
    hm_files.update(hitexman_aux)
    yield 'hitexman-default', hm_files, ['-a', 'in.hint'], {}
    yield 'hitexman-compress', hm_files, ['-a', '-c', 'in.hint'], {}
    hm_u = {'in.hint': hitexman_u_hint}
    hm_u.update(hitexman_aux)
    yield 'hitexman-utf8', hm_u, ['-a', 'in.hint'], {}
    hm_x = {'in.hint': hitexman_x_hint}
    hm_x.update(hitexman_aux)
    yield 'hitexman-hex', hm_x, ['-a', 'in.hint'], {}

    # Rich synthetic coverage
    rich_files = {
        'sample.hint': histretch.RICH_HINT.encode('utf-8'),
        'sample.abs/fake/font.tfm': b'TFMDATA' * 4,
        'sample.abs/fake/img.png': _make_png(100, 50),
    }
    yield 'rich-default', rich_files, ['-a', 'sample.hint'], {}
    yield 'rich-compress', rich_files, ['-a', '-c', 'sample.hint'], {}

    # Image header auto-extraction (BMP, PNG with pHYs, PNG without pHYs, JPG)
    img_hint = """HINT 2.2 image test
<directory 6
 <section 3 'img.bmp'>
 <section 4 'img.png'>
 <section 5 'img_nophys.png'>
 <section 6 'img.jpg'>
>
<definitions <max>>
<content
 <image 3 width 0pt height 0pt <>>
 <image 4 width 10pt <>>
 <image 5 height 10pt <>>
 <image 6 <>>
>
"""
    img_files = {
        'im.hint': img_hint.encode('utf-8'),
        'img.bmp': _make_bmp(200, 100),
        'img.png': _make_png(200, 100, with_phys=True),
        'img_nophys.png': _make_png(200, 100, with_phys=False),
        'img.jpg': _make_jpg(200, 100),
    }
    yield 'images-auto', img_files, ['-g', 'im.hint'], {}

    # Error / malformed inputs
    yield 'bad-magic', {'b.hint': b'NOPE 2.2 x\n'}, ['b.hint'], {}
    yield 'bad-version', {'b.hint': b'HINT 1.0 x\n'}, ['b.hint'], {}
    yield 'bad-keyword', {'b.hint': b'HINT 2.2 x\n<bogus>\n'}, ['b.hint'], {}
    yield 'bad-char', {'b.hint': b'HINT 2.2 x\n<\x7f>\n'}, ['b.hint'], {}
    yield 'unterminated-str', {'b.hint': b"HINT 2.2 x\n<directory 3 <section 3 'abc\n>>\n"}, ['b.hint'], {}
    yield 'too-many-gt', {'b.hint': b'HINT 2.2 x\n>\n'}, ['b.hint'], {}
    yield 'ref-before-def', {
        'b.hint': b"HINT 2.2 x\n<directory 2>\n<definitions <max <font 1>>>\n<content <glyph 'a' *0>>\n"
    }, ['b.hint'], {}
    yield 'missing-aux', {
        'b.hint': b"HINT 2.2 x\n<directory 3 <section 3 '/does/not/exist.tfm'>>\n<definitions <max>>\n<content>\n"
    }, ['-a', 'b.hint'], {}
    yield 'gt-in-text', {
        'b.hint': b'HINT 2.2 x\n<directory 2>\n<definitions <max>>\n<content <hbox 1pt 0pt 1pt "a>b">>\n'
    }, ['b.hint'], {}
    deep = '<adjust <' * 70 + "<glyph 'x' *0><glyph '''' *0><glyph 'ä' *0><glyph 0x1F600 *0><glyph 0 *0><kern ! *10><glue *15><disc *0>" + '>>' * 70
    yield 'deep-and-leaf-nodes', {
        'd.hint': (
            "HINT 2.2 deep\n<directory 2>\n"
            "<definitions <max <font 2> <dimen 12> <glue 16> <disc 2>>\n"
            " <dimen *10 1pt> <glue *15 2pt> <font *0 'cmr10' 10pt 0 <glue *0> <disc <><>>> <disc *0 <><>>\n>\n"
            "<content\n (comment\n " + deep + "\n>\n"
        ).encode('utf-8')
    }, ['d.hint'], {}
    # Regressions: Bison syntax error wording and signed-char unexpected byte
    yield 'syntax-unexpected-section', {'b.hint': b'HINT 2.2 x\n<directory 2>\n<content>\n'}, ['b.hint'], {}
    yield 'syntax-int-or-ref', {'b.hint': b'HINT 2.2 x\n<directory 2>\n<definitions <max> <int *1 >>\n<content>\n'}, ['b.hint'], {}
    yield 'unexpected-high-byte', {'b.hint': b'HINT 2.2 x\n<\xff>\n'}, ['b.hint'], {}
