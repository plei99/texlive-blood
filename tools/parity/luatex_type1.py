#!/usr/bin/env python3
"""Type 1 fonts with wide characters in LuaTeX against the release.

`python3 tools/parity/luatex_type1.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--step N]`
`compact-`: fonts of the tree as compact ones, with all their glyphs. `plain-`: with pdf.settypeonewidemode(1), some glyphs.
`odd-`: made-up fonts with rare commands and values. `--step 1` takes every font of the tree and not every 20th.
Cases in which the release ends by a signal are counted and left out.
"""
import argparse, glob, os, random, re, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import luatex, luatex_fonts


def ciphered(data, key):
    out = bytearray()
    for b in data:
        c = b ^ key >> 8
        out.append(c)
        key = (c + key) * 52845 + 22719 & 0xFFFF
    return bytes(out)


def deciphered(data, key):
    out = bytearray()
    for c in data:
        out.append(c ^ key >> 8)
        key = (c + key) * 52845 + 22719 & 0xFFFF
    return bytes(out)


def glyph_count(data):
    if data[0] == 0x80:
        parts, at = [], 0
        while at + 6 <= len(data) and data[at] == 0x80 and data[at + 1] != 3:
            size = int.from_bytes(data[at + 2:at + 6], 'little')
            parts.append(data[at + 6:at + 6 + size])
            at += 6 + size
        body = b''.join(parts[1:])
    else:
        body = data[data.index(b'eexec') + 6:]
    if re.match(rb'[0-9a-fA-F\s]{8}', body):
        digits = re.match(rb'[0-9a-fA-F]*', re.sub(rb'\s', b'', body))[0]
        body = bytes.fromhex(digits[:len(digits) & ~1].decode())
    text = deciphered(body, 55665)
    # with the glyphs that are there, not those there is room for
    return len(re.findall(rb'/[^\s/{}()\[\]]+ +\d+ +(?!dict)\S+ ', text[text.index(b'/CharStrings'):]))


NUMBERS = (0, 1, -1, 107, 108, -108, 1131, 1132, 500, -300, 20, 21, 50, 700)


def number(n):
    if -107 <= n <= 107:
        return bytes([n + 139])
    if 108 <= n <= 1131:
        return bytes([247 + (n - 108 >> 8), n - 108 & 255])
    if -1131 <= n <= -108:
        return bytes([251 + (-n - 108 >> 8), -n - 108 & 255])
    return b'\xff' + (n & 0xFFFFFFFF).to_bytes(4, 'big')


OPS = {'hstem': b'\x01', 'vstem': b'\x03', 'vmoveto': b'\x04', 'rlineto': b'\x05', 'hlineto': b'\x06', 'vlineto': b'\x07', 'rrcurveto': b'\x08', 'closepath': b'\x09', 'callsubr': b'\x0a', 'return': b'\x0b',
       'hsbw': b'\x0d', 'endchar': b'\x0e', 'rmoveto': b'\x15', 'hmoveto': b'\x16', 'vhcurveto': b'\x1e', 'hvcurveto': b'\x1f', 'dotsection': b'\x0c\x00', 'vstem3': b'\x0c\x01', 'hstem3': b'\x0c\x02',
       'seac': b'\x0c\x06', 'sbw': b'\x0c\x07', 'div': b'\x0c\x0c', 'callothersubr': b'\x0c\x10', 'pop': b'\x0c\x11', 'setcurrentpoint': b'\x0c\x21'}


def code(text):
    return b''.join(OPS[w] if w in OPS else number(int(w)) for w in text.split())


def random_glyph(r):
    far = lambda: r.choice((0, 0, r.randrange(-300, 300), r.randrange(-30, 30), r.choice(NUMBERS)))
    n = lambda k: ' '.join(str(far()) for _ in range(k))
    out = ['%d %d hsbw' % (r.choice((0, 30, -20)), r.choice((500, 500, 600, 277, 0, 1000)))]
    if r.random() < .1:
        out = ['%s sbw' % n(4)]
    for _ in range(r.randrange(1, 4)):
        if r.random() < .6:
            out.append(r.choice(('%s hstem' % n(2), '%s vstem' % n(2), '0 20 100 20 200 20 hstem3', '0 20 100 20 200 20 vstem3', '%s hstem %s vstem' % (n(2), n(2)))))
        out.append(r.choice(('%s rmoveto' % n(2), '%s hmoveto' % n(1), '%s vmoveto' % n(1))))
        for _ in range(r.randrange(0, 12)):
            out.append(r.choice(('%s rlineto' % n(2), '%s hlineto' % n(1), '%s vlineto' % n(1), '%s hlineto %s vlineto' % (n(1), n(1)), '%s rrcurveto' % n(6), '%s vhcurveto' % n(4), '%s hvcurveto' % n(4),
                                 '%s vhcurveto %s hvcurveto' % (n(4), n(4)), '%s %d div 50 rlineto' % (n(1), r.choice((2, 3, 7, 100))), '4 1 3 callothersubr pop callsubr %s vstem' % n(2),
                                 '1 callsubr 0 0 rmoveto 2 callsubr 10 5 rmoveto 2 callsubr 20 5 rmoveto 2 callsubr 20 0 rmoveto 2 callsubr 20 0 rmoveto 2 callsubr 20 -5 rmoveto 2 callsubr 10 -5 rmoveto 2 callsubr 50 100 200 0 callsubr',
                                 '%d 0 0 %d %d 0 rrcurveto' % (r.randrange(300), r.randrange(300), r.randrange(300)))))
        if r.random() < .95:
            out.append('closepath')
    return ' '.join(out + ['endchar'])


def made_font(r, accents):
    """A font file with rare commands and values."""
    skip = r.choice((4, 4, 0, 1))
    wrapped = lambda b: ciphered(bytes(skip) + b, 4330)
    subrs = ['3 0 callothersubr pop pop setcurrentpoint return', '0 1 callothersubr return', '0 2 callothersubr return', 'return', '1 3 callothersubr pop callsubr return'] + ['%d %d rlineto return' % (i, 2 * i) for i in range(3)]
    names = ['.notdef', 'A', 'B', 'a', 'x', 'o', 'g', 'eight', 'one', 'acute', 'Aacute', 'uni0062', 'u0064', 'O', 'afii10065', 'foo', 'H', 'p'][:r.randrange(3, 19)]
    if r.random() < .1:
        names = names[1:]
    if r.random() < .3:
        r.shuffle(names)
    glyphs = {n: '0 %d hsbw endchar' % r.choice((250, 500)) if n == '.notdef' and r.random() < .7 else '0 500 hsbw 10 100 200 65 194 seac endchar' if n == 'Aacute' and 'A' in names and accents else random_glyph(r) for n in names}
    words = r.choice((('RD', 'ND', 'NP'), ('-|', '|-', '|'), ('XX', 'YY', 'ZZ')))
    private = ['dup /Private 20 dict dup begin', '/%s {string currentfile exch readstring pop} executeonly def' % words[0], '/%s {noaccess def} executeonly def' % words[1], '/%s {noaccess put} executeonly def' % words[2]]
    options = ['/BlueValues [ -15 0 450 460 700 715 ] def', '/BlueValues[-15 0 450 460]|-', '/OtherBlues [-220 -200] ND', '/FamilyBlues [-14 0 660 670] def', '/BlueScale 0.04379 def', '/BlueShift 7 def', '/BlueFuzz 0 def', '/StdHW [50] def', '/StdHW [ 33.5 ] def',
               '/StdVW [80] def', '/StemSnapH [30 50.25 62] def', '/StemSnapV [ 80 95 ] def', '/ForceBold true def', '/ForceBold false def', '/LanguageGroup 1 def', '/ExpansionFactor 0.06 def', '/password 5839 def', '/MinFeature{16 16} ND', '/UniqueID 5000000 def',
               '/StemSnapH [30\n 50 60\n 70] def', '/FamilyOtherBlues [-240 -200] def']
    private += [x for x in options if r.random() < .4]
    if skip != 4:
        private.append('/lenIV %d def' % skip)
    body = '\n'.join(private).encode()
    body += b'\n/Subrs %d array\n' % len(subrs)
    for i, s in enumerate(subrs):
        s = wrapped(code(s))
        body += b'dup %d %d %s ' % (i, len(s), words[0].encode()) + s + b' %s\n' % words[2].encode()
    body += b'%s\n2 index /CharStrings %d dict dup begin\n' % (words[1].encode(), len(glyphs))
    for n, s in glyphs.items():
        s = wrapped(code(s))
        body += b'/%s %d %s ' % (n.encode(), len(s), words[0].encode()) + s + b' %s\n' % words[1].encode()
    body += b'end\nend\nreadonly put\nnoaccess put\ndup/FontName get exch definefont pop\nmark currentfile closefile\n'
    em = r.choice((None, None, '0.00048828125', '0.0005', '0.004'))
    info = ['/version (001.%d) readonly def' % r.randrange(9), '/Notice (Copyright \\(c\\) 2020 \\251 \\101) readonly def', '/FullName (Made %s) readonly def' % r.choice(('Font', 'Font Bold', '(x) y')), '/FamilyName (Made) readonly def', '/Weight (%s) readonly def' % r.choice(('Bold', 'Regular', 'DemiBold', 'heavy')),
            '/ItalicAngle %s def' % r.choice(('0', '-12', '-9.46', '14.0400')), '/isFixedPitch false def', '/UnderlinePosition %s def' % r.choice(('-100', '-133', '-75.5')), '/UnderlineThickness %s def' % r.choice(('50', '49.123456')), '/ascent 800 def', '/FSType %d def' % r.choice((0, 2, 4, 8))]
    head = '%!PS-AdobeFont-1.0: Made-Font 1.0\n11 dict begin\n/FontInfo 12 dict dup begin\n' + ''.join(x + '\n' for x in info if r.random() < .6) + 'end readonly def\n/FontName /Made-Font def\n'
    head += r.choice(('/Encoding StandardEncoding def\n', '/Encoding 256 array\n0 1 255 {1 index exch /.notdef put} for\ndup 65 /A put\ndup 1 /B put\ndup 2 /x put\nreadonly def\n'))
    head += '/PaintType %d def\n/FontType 1 def\n' % r.choice((0,) * 9 + (2,)) + ('/StrokeWidth 20 def\n' if r.random() < .1 else '')
    head += '/FontMatrix [%s 0 %s %s 0 0]readonly def\n' % (em or '0.001', '0' if r.random() < .9 else '0.0002', em or '0.001') + '/FontBBox {-30 -200 1000 800} readonly def\ncurrentdict end\ncurrentfile eexec\n'
    body = ciphered(b'abcd' + body, 55665)
    tail = b'0' * 64 + b'\n'
    tail = tail * 8 + b'cleartomark\n'
    head = head.encode()
    shape = r.randrange(3)
    if shape == 0:
        return b''.join(b'\x80' + bytes([k]) + len(x).to_bytes(4, 'little') + x for k, x in ((1, head), (2, body), (1, tail))) + b'\x80\x03'
    if shape == 1:
        text = body.hex().encode()
        return head + b'\n'.join(text[i:i + 64] for i in range(0, len(text), 64)) + b'\n' + tail
    return head + body + b'\n' + tail


def case(kind, path, seed):
    r = random.Random(seed)
    files = {}
    if path:
        with open(path, 'rb') as f:
            data = f.read()
        count = glyph_count(data)
    else:
        # after an accented glyph with its parts the release reads memory that isn't its own
        kind = r.choice(('compact', 'compact', 'plain'))
        data = made_font(r, kind != 'plain')
        path = 'made.pfb'
        files[path] = data
        count = 24
    f, _ = luatex_fonts.font(r, path, count, {}, 0, False)
    f['format'] = 'type1'
    if kind == 'plain':
        # places after the last glyph make the release read what isn't there
        count = min(count, glyph_count(data))
        used = sorted(r.sample(range(count), min(count, r.choice((1, 5, 40)))))
    else:
        used = range(count)
    f['characters'] = {200 + i: {'width': r.randrange(600000), 'height': 400000, 'depth': 0, 'index': i} for i in used}
    if kind == 'compact' and files:
        f['embedding'] = 'subset'
    drawn = kind == 'compact' and r.random() < .1
    if drawn:
        f['streamprovider'] = 1
    settings = ['compresslevel0'] + (['omitcidset1'] if r.random() < .1 else [])
    tex, lua = luatex_fonts.document([(f, [200 + i for i in used])], settings)
    files['x.tex'] = tex
    files['x.lua'] = ('pdf.settypeonewidemode(1)\n' if kind == 'plain' else '') + (luatex_fonts.PROVIDER if drawn else '') + lua
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--bin', default='new')
    ap.add_argument('-j', type=int, default=8)
    ap.add_argument('--step', type=int, default=20)
    ap.add_argument('--odd', type=int, default=300, help='how many made-up fonts')
    ap.add_argument('--lines', type=int, default=8)
    ap.add_argument('--keep', help='a directory for the files of cases that differ')
    luatex.engine_option(ap)
    o = ap.parse_args()
    luatex.use_engine(o.engine)
    found = sorted(glob.glob(luatex_fonts.FONTS + 'type1/**/*.pf[ab]', recursive=True))[::o.step]
    todo = [('%s-%d-%s' % (kind, i, os.path.basename(p)[:-4]), kind, p, i) for i, p in enumerate(found) for kind in ('compact', 'plain')] + [('odd-%d' % i, 'odd', None, i) for i in range(o.odd)]
    todo = [c for c in todo if o.k in c[0]]
    args = ['-recorder', '-interaction=nonstopmode', 'x.tex']

    def one(c):
        files = case(*c[1:])
        return c[0], files, *(luatex.run(b, 'luatex', files, args, formats=os.path.join(top, n) + ':') for n, b in bins.items())
    bad = crashed = empty = 0
    bins = {'release': luatex.RELEASE, 'new': os.path.join(luatex.BIN, o.bin)}
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(o.j) as pool:
        for n, b in bins.items():
            luatex.make_formats(b, os.path.join(top, n))
        for name, files, want, got in pool.map(one, todo):
            if luatex.ended_by_signal(want):
                crashed += 1
                if not luatex.ended_by_signal(got):
                    continue
            empty += 'x.pdf' not in want
            if luatex.compare(o, name, want, got):
                bad += 1
                if o.keep:
                    os.makedirs(os.path.join(o.keep, name), exist_ok=True)
                    for n, b in [*files.items(), *(('release.' + k, v) for k, v in want.items()), *(('new.' + k, v) for k, v in got.items())]:
                        with open(os.path.join(o.keep, name, os.path.basename(n)), 'wb') as f:
                            f.write(b if isinstance(b, bytes) else b.encode())
            sys.stdout.flush()
    print('%d cases, %d differ, the release crashes in %d and makes no PDF file in %d' % (len(todo), bad, crashed, empty))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
