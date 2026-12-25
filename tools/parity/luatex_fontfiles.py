"""Font files that no font in the tree is like, for tools/parity/luatex_fontloader.py.

Bare CFF tables, CID-keyed Type 1 fonts and those with several masters, TrueType fonts in PostScript code (Type 42), Mac resource forks (also in MacBinary and BinHex files), sfnt files with
Type 1 fonts or with FontForge's own tables, and damaged Type 1 fonts. They are made from fonts of the tree.
"""
import glob, os, random, re
from struct import pack, unpack
import fonts
from luatex_type1 import ciphered, code, deciphered

CM = 'type1/public/amsfonts/cm/%s.pfb'


def tree(name):
    with open(os.path.join(fonts.DIST, name), 'rb') as f:
        return f.read()


def segments(data):
    """The kinds and contents of the parts of a pfb file."""
    out, at = [], 0
    while data[at] == 0x80 and data[at + 1] != 3:
        size = int.from_bytes(data[at + 2:at + 6], 'little')
        out.append((data[at + 1], data[at + 6:at + 6 + size]))
        at += 6 + size
    return out


def tables(data):
    out = {}
    for k in range(unpack('>H', data[4:6])[0]):
        tag, _, at, size = unpack('>4sLLL', data[12 + 16 * k:28 + 16 * k])
        out[tag] = data[at:at + size]
    return out


def sfnt(kind, parts):
    head, body, start = kind + pack('>HHHH', len(parts), 0, 0, 0), b'', 12 + 16 * len(parts)
    for tag in sorted(parts):
        head += pack('>4sLLL', tag, 0, start + len(body), len(parts[tag]))
        body += parts[tag] + bytes(-len(parts[tag]) % 4)
    return head + body


# ---- bare CFF tables, also between PostScript code

def compact(step):
    out = {}
    paths = sorted(glob.glob(os.path.join(fonts.DIST, 'opentype/**/*.otf'), recursive=True))
    for i, path in enumerate(paths[::step]):
        cff = tables(tree(path)).get(b'CFF ')
        if not cff:
            continue
        name = 'cff%03d' % i
        out[name + '.cff'] = cff
        if i % 4 == 0:
            head = b'%!PS-Adobe-3.0 Resource-FontSet\n%%Title: (x)\n/ProcSet /FontSetInit findresource begin\n'
            start = b'/Set1 %d StartData ' % len(cff)
            out[name + '.pfa'] = head + b'%%%%BeginData: %d Binary Bytes\n' % (len(start) + len(cff)) + start + cff + b'\n%%EndData\n'
            if len(cff) < 60000:
                start = b'(Hex) %d StartData ' % len(cff)
                out[name + '.ps'] = head + b'%%%%BeginData: %d ASCII Bytes\n' % len(start) + start + cff.hex().encode() + b'>\n%%EndData\n'
    return out


# ---- CID-keyed Type 1 fonts

def charstrings(name):
    """The subroutines, by number, and the glyphs of a font of the tree."""
    text = deciphered(segments(tree(CM % name))[1][1], 55665)[4:]
    found = lambda pattern: [(m[1], text[m.end():m.end() + int(m[2])]) for m in re.finditer(pattern, text)]
    return {int(k): v for k, v in found(rb'dup (\d+) (\d+) (?:RD|-\|) ')}, [v for _, v in found(rb'/([^ ]+) (\d+) (?:RD|-\|) ')]


def cid_font(names, random_bytes=4, order=b'Japan1', cid_type=0, font_type=1, part_size=1, matrix=None, paint=0, in_hex=False):
    loaded = [charstrings(n) for n in names]
    if random_bytes == 4:
        code = lambda c: c
    elif random_bytes < 0:
        code = lambda c: deciphered(c, 4330)[4:]
    else:
        code = lambda c: ciphered(bytes(random_bytes) + deciphered(c, 4330)[4:], 4330)
    count = min(120, sum(len(glyphs) for _, glyphs in loaded))
    sizes = [max(subroutines) + 1 for subroutines, _ in loaded]
    place_size = 4 - max(part_size, 1) if part_size else 2
    map_size = (count + 1) * (part_size + place_size)
    start, body, starts = map_size + sum(4 * (n + 1) for n in sizes), b'', []
    for (subroutines, _), n in zip(loaded, sizes):
        places = []
        for k in range(n):
            places.append(start + len(body))
            body += code(subroutines.get(k, b''))
        starts.append(places + [start + len(body)])
    where = b''
    for i in range(count + 1):
        part = i % len(loaded) if i < count else 0
        where += part.to_bytes(part_size, 'big') + (start + len(body)).to_bytes(place_size, 'big')
        if i < count and i % 11 != 7:
            body += code(loaded[part][1][i // len(loaded)])
    data, offsets = where, []
    for places in starts:
        offsets.append(len(data))
        data += b''.join(pack('>L', p) for p in places)
    data += body

    out = (b'%!PS-Adobe-3.0 Resource-CIDFont\n%%DocumentNeededResources: ProcSet (CIDInit)\n%%BeginResource: CIDFont (Test-CID)\n%%Title: (Test-CID Adobe ' + order + b' 0)\n%%Version: 1\n'
           b'/CIDInit /ProcSet findresource begin\n20 dict begin\n/CIDFontName /Test-CID def\n/CIDFontVersion 1.5 def\n/CIDFontType %d def\n' % cid_type
           + b'/CIDSystemInfo 3 dict dup begin\n  /Registry (Adobe) def\n  /Ordering (' + order + b') def\n  /Supplement 2 def\nend def\n/FontBBox [-10 -200 1000 800] def\n/UIDBase 1000 def\n/XUID [1 11 555] def\n')
    if matrix:
        out += b'/FontMatrix [' + matrix + b'] def\n'
    out += (b'/FontInfo 5 dict dup begin\n  /Notice (Some notice) def\n  /FullName (Test CID) def\n  /FamilyName (Test) def\n  /Weight (Medium) def\n  /FSType 4 def\nend def\n'
            b'/CIDMapOffset 0 def\n/FDBytes %d def\n/GDBytes %d def\n/CIDCount %d def\n/FDArray %d array\n' % (part_size, place_size, count, len(loaded)))
    for k, offset in enumerate(offsets):
        out += (b'dup %d\n%%ADOBeginFontDict\n14 dict begin\n/FontName /Test-CID-%d def\n/FontType %d def\n/FontMatrix [%s] def\n/PaintType %d def\n%%ADOBeginPrivateDict\n'
                % (k, k, font_type, b'1 0 0 1 0 0' if matrix else b'0.001 0 0 0.001 0 0', paint))
        out += (b'/Private 18 dict dup begin\n/MinFeature {16 16} def\n/password 5839 def\n/BlueValues [-12 0 500 510] def\n/StdHW [30] def\n/lenIV %d def\n/SubrMapOffset %d def\n/SDBytes 4 def\n'
                b'/SubrCount %d def\nend def\n%%ADOEndPrivateDict\ncurrentdict end\n%%ADOEndFontDict\nput\n' % (random_bytes, offset, sizes[k]))
    start = (b'(Hex) %d StartData ' if in_hex else b'(Binary) %d StartData ') % len(data)
    out += b'def\n%%%%BeginData: %d Binary Bytes\n' % (len(start) + len(data)) + start + (data.hex().encode() + b'>' if in_hex else data)
    return out + b'\n%%EndData\n%%EndResource\n%%EOF\n'


def cid_keyed():
    return {'one.cid': cid_font(['cmr10']), 'two.cid': cid_font(['cmr10', 'cmbx12']), 'three.ps': cid_font(['cmr10', 'cmmi10', 'cmsy10'], random_bytes=0, order=b'Korea1'),
            'plain.cid': cid_font(['cmr10', 'cmsy10'], random_bytes=-1, order=b'CNS1'), 'matrix.cid': cid_font(['cmr10', 'cmti10'], matrix=b'0.001 0 0 0.001 0 0', order=b'Identity'),
            'slanted.cid': cid_font(['cmr10', 'cmsl10'], matrix=b'0.001 0 0.0002 0.0008 0 0'), 'nopart.cid': cid_font(['cmr10'], part_size=0), 'hex.cid': cid_font(['cmr10', 'cmsl10'], in_hex=True)}


# ---- Type 1 fonts with several masters

def masters_font(weights, axes, places, designs, r, info='', font=''):
    """A font whose glyphs have numbers with differences for each master."""
    count = len(weights.split())
    numbers = lambda k, size: '%s %s %d %d callothersubr %s' % (' '.join(str(r.randrange(-size, size)) for _ in range(k)), ' '.join(str(r.randrange(-40, 40)) for _ in range(k * (count - 1))), k * count, 13 + k if k < 5 else 18, 'pop ' * k)
    glyphs = {'.notdef': '0 250 hsbw endchar'}
    for name in 'A B C a b c one two'.split():
        out = [numbers(1, 50) + '600 hsbw'] if r.random() < .5 else ['40 ' + numbers(1, 500) + 'hsbw']
        for _ in range(r.randrange(1, 4)):
            out.append(r.choice(('0 20 hstem', numbers(2, 100) + 'vstem', numbers(2, 100) + 'hstem')))
            out.append(numbers(2, 300) + 'rmoveto')
            for _ in range(r.randrange(1, 6)):
                out.append(r.choice((numbers(2, 200) + 'rlineto', numbers(1, 200) + 'hlineto', numbers(6, 90) + 'rrcurveto', numbers(4, 90) + 'vhcurveto', numbers(3, 90) + '10 hvcurveto')))
            out.append('closepath')
        glyphs[name] = ' '.join(out + ['endchar'])
    coded = lambda text: ciphered(bytes(4) + code(text), 4330)
    inner = b'dup /Private 12 dict dup begin\n/RD {string currentfile exch readstring pop} executeonly def\n/ND {noaccess def} executeonly def\n/NP {noaccess put} executeonly def\n/BlueValues [-12 0 500 510] def\n/password 5839 def\n/MinFeature {16 16} def\n'
    inner += b'/Subrs 4 array\n' + b''.join(b'dup %d %d RD %s NP\n' % (i, len(c), c) for i, c in enumerate(map(coded, ('3 0 callothersubr pop pop setcurrentpoint return', '0 1 callothersubr return', '0 2 callothersubr return', 'return')))) + b'ND\n'
    inner += b'2 index /CharStrings %d dict dup begin\n' % len(glyphs) + b''.join(b'/%s %d RD %s ND\n' % (n.encode(), len(c), c) for n, c in ((n, coded(t)) for n, t in glyphs.items())) + b'end\nend\nreadonly put\nnoaccess put\ndup /FontName get exch definefont pop\nmark currentfile closefile\n'
    head = ('%%!PS-AdobeFont-1.0: TestMM 001.001\n10 dict begin\n/FontInfo 14 dict dup begin\n/version (001.001) readonly def\n/FullName (Test MM) readonly def\n/FamilyName (Test MM) readonly def\n/Weight (All) readonly def\n/ItalicAngle 0 def\n'
            '/isFixedPitch false def\n/UnderlinePosition -100 def\n/UnderlineThickness 50 def\n%s%s%s%send readonly def\n/FontName /TestMM def\n/Encoding StandardEncoding def\n/PaintType 0 def\n/FontType 1 def\n'
            '/WeightVector [%s ] def\n/$Blend {0.1 mul exch 0.45 mul add add } bind def\n/FontMatrix [0.001 0 0 0.001 0 0] def\n/FontBBox {-100 -250 1100 900} readonly def\n%s'
            '/Blend 3 dict dup begin\n/FontBBox [{-1 -2}{-250 -240}{1100 1000}{900 910}] def\n/Private 14 dict def\nend def\n'
            % (places and '/BlendDesignPositions %s def\n' % places, designs and '/BlendDesignMap %s def\n' % designs, axes and '/BlendAxisTypes [%s ] def\n' % axes, info, weights, font))
    return (head + 'currentfile eexec\n').encode() + ciphered(bytes(4) + inner, 55665).hex().encode() + b'\n' + (b'0' * 64 + b'\n') * 8 + b'cleartomark\n'


def blended():
    r = random.Random(8)
    square, both = '[[0 0] [1 0] [0 1] [1 1]]', '[[[200 0][800 1]][[50 0][400 0.4][1450 1]]]'
    vectors = '/NormalizeDesignVector {exch 200 sub 600 div exch 50 sub 1400 div} bind def\n/ConvertDesignVector {1 index 1 index mul 4 1 roll} bind def\n'
    make = lambda *a, **k: masters_font(*a, r=r, **k)
    return {'mm-one.pfa': make('0.5 0.5', '/Weight', '[[0] [1]]', '[[[200 0] [900 1]]]'), 'mm-two.pfa': make('0.17 0.08 0.52 0.23', '/Weight /Width', square, both, font=vectors),
            'mm-three.pfa': make('1 0 0 0 0 0 0 0', '/Weight /Width /OpticalSize', '[[0 0 0][1 0 0][0 1 0][1 1 0][0 0 1][1 0 1][0 1 1][1 1 1]]', '[[[2 0][9 1]][[1 0][5 1]][[6 0][72 1]]]', font=vectors),
            'mm-few.pfa': make('0.4 0.6', '/Weight /Width', '[[0 0] [1 0 7] [1 1]]', '[[[200 -1][800 2]][[50 0]]]'), 'mm-many.pfa': make('0.1 0.2 0.7', '/Weight', '[[0][1.5][0.5]]', '[[[1 0][2 .1][3 .2][4 .3][5 .4][6 .5][7 .6][8 .7][9 .8][10 .85][11 .9][12 .95][13 1]]]'),
            'mm-axes.pfa': make('1.5 -0.5', '/Weight /Width /OpticalSize /Slant', '[[0 0 0 0][1 1 1 1]]', '[[[2 0][9 1]][[1 0][5 1]][[6 0][72 1]][[-9 0][9 1]]]')}


# ---- resource forks

def fork(kinds, cleared=False):
    """A resource fork with [(kind, [(number, name, contents)…])…]."""
    data = lists = names = b''
    head = pack('>H', len(kinds) - 1)
    for kind, items in kinds:
        head += kind + pack('>HH', len(items) - 1, 2 + 8 * len(kinds) + len(lists))
        for number, name, contents in items:
            lists += pack('>HHL', number, 0xFFFF if name is None else len(names), len(data)) + bytes(4)
            if name is not None:
                names += bytes([len(name)]) + name
            data += pack('>L', len(contents)) + contents
    lists = head + lists
    top = pack('>LLLL', 256, 256 + len(data), len(data), 28 + len(lists) + len(names))
    return top + bytes(240) + data + (bytes(16) if cleared else top) + bytes(8) + pack('>HH', 28, 28 + len(lists)) + lists + names


def post_pieces(name, size=0x7FE):
    """A Type 1 font as POST resources, the last one first."""
    out = [bytes([kind, 0]) + part[k:k + size] for kind, part in segments(tree(name)) for k in range(0, len(part), size)]
    return [(501 + k, None, piece) for k, piece in enumerate(out + [b'\5\0'])][::-1]


def mac_binary(name, data, resources):
    head = bytearray(128)
    head[1] = len(name)
    head[2:2 + len(name)] = name
    head[65:73] = b'FFILDMOV'
    head[83:91] = pack('>LL', len(data), len(resources))
    return bytes(head) + b''.join(part + bytes(-len(part) % 128) for part in (data, resources))


def bin_hex(name, data, resources):
    digits = '!"#$%&\'()*+,-012345689@ABCDEFGHIJKLMNPQRSTUVXYZ[`abcdefhijklmpqr'
    plain = bytes([len(name)]) + name + b'\0FFILDMOV' + pack('>HLL', 0, len(data), len(resources)) + b'\0\0' + data + b'\0\0' + resources + b'\0\0'
    # a byte that comes more than three times is written once and counted
    short = re.sub(rb'(.)\1{0,254}', lambda m: (m[1] if m[1] != b'\x90' else b'\x90\0') + b'\x90' + bytes([len(m[0])]) if len(m[0]) > 3 else m[0].replace(b'\x90', b'\x90\0'), plain, flags=re.S)
    bits = int.from_bytes(short + bytes(-len(short) % 3), 'big')
    room = (len(short) + 2) // 3 * 4
    text = ''.join(digits[bits >> 6 * (room - 1 - k) & 63] for k in range(room))[:(8 * len(short) + 5) // 6]
    return ('(This file must be converted with BinHex 4.0)\n:' + '\n'.join(text[k:k + 64] for k in range(0, len(text), 64)) + ':\n').encode()


def mac():
    symbols, chess = tree('truetype/public/marvosym/marvosym.ttf'), tree('truetype/public/mpchess/mpchessfont.ttf')
    open_type, roman = tree('opentype/public/tex-gyre/texgyrebonum-regular.otf'), post_pieces(CM % 'cmr10')
    two = fork([(b'sfnt', [(1, b'one', symbols), (2, None, chess)])], cleared=True)
    post = fork([(b'POST', roman)])
    return {'one.dfont': fork([(b'sfnt', [(1, b'one', symbols)])]), 'two.dfont': two, 'open.dfont': fork([(b'vers', [(1, None, b'x')]), (b'sfnt', [(1, None, open_type)])]),
            'nameless.dfont': fork([(b'sfnt', [(1, None, symbols.replace(b'name', b'nbme', 1)), (2, None, chess)])]), 'post.dfont': post,
            'small.dfont': fork([(b'FOND', [(1, b'fond', bytes(60))]), (b'POST', post_pieces('type1/urw/palatino/uplr8a.pfb', 500))]),
            'both.dfont': fork([(b'sfnt', [(1, None, b'garbage here')]), (b'POST', roman)]), 'fork': post, 'fork.rsrc': two, 'raw.bin': two,
            'empty.dfont': fork([(b'vers', [(1, None, b'x')])]), 'bad.dfont': b'\0\0\1\0' + bytes(300),
            'two.bin': mac_binary(b'Suit', b'', two), 'data.bin': mac_binary(b'Suit', symbols, b''), 'open.bin': mac_binary(b'ab', open_type, b''), 'post.BIN': mac_binary(b'x', b'hello', post), 'none.bin': b'abc',
            'two.hqx': bin_hex(b'Suit', b'', two), 'data.hqx': bin_hex(b'Suit', symbols, b''), 'post.hqx': bin_hex(b'Some name', b'xyz', post), 'long.hqx': bin_hex(b'Some name', b'x' * 70000, post),
            'bad.hqx': b': !!!~~:', 'short.hqx': b':!!!!!!:', 'none.hqx': b'plain: text :', 'text.ttf': b'this is no font at all, but text' * 5, 'empty.ttf': b'', 'empty.pfb': b'', 'short.otf': b'\0\1\0\0',
            'two.x': b'\x80', 'text.cff': b'nothing', 'empty.cff': b'', 'text.txt': b'abc'}


# ---- FontForge's own tables

def group(parts):
    head, body, start = pack('>LL', 0x10000, len(parts)), b'', 8 + 8 * len(parts)
    for tag, part in parts:
        head += pack('>4sL', tag, start + len(body))
        body += part + bytes(-len(part) % 4)
    return head + body


def text_part(text, kind=1):
    return pack('>HH', kind, len(text)) + (text if kind else b''.join(pack('>H', c) for c in text))


def comment_part(first, texts, kind=1, crossed=False):
    """Comments on glyphs, in UTF-8 or (kind 0) UTF-16."""
    texts = [t if kind else t.decode().encode('utf-16-be') for t in texts]
    places = [12 + 4 * (len(texts) + 1) + sum(map(len, texts[:k])) for k in range(len(texts) + 1)]
    if crossed:
        places[1] = places[2] + 4
    return pack('>HHHHL', kind, 1, first, first + len(texts) - 1, 12) + b''.join(pack('>L', p) for p in places) + b''.join(texts)


def name_part(lookups):
    """Names of lookups: [(name, [(name of a subtable, [anchor class…])…])…]."""
    start, body, head = 4 + 4 * len(lookups), b'', pack('>HH', 0, len(lookups))

    def put(part):
        nonlocal body
        body += part
        return start + len(body) - len(part)
    put_name = lambda name: put(name + b'\0') if name else 0
    for name, subtables in lookups:
        head += pack('>H', put_name(name))
        if subtables is None:
            head += b'\0\0'
            continue
        records = b''
        for subtable, anchors in subtables:
            records += pack('>H', put_name(subtable))
            if anchors is None:
                records += b'\0\0'
            else:
                places = [put_name(a) for a in anchors]
                records += pack('>H', put(pack('>H', len(places)) + b''.join(pack('>H', p) for p in places)))
        head += pack('>H', put(pack('>H', len(subtables)) + records))
    return head + body


def tex_part(count, tags):
    return pack('>HH', 0, count) + b''.join(tags[4 * k:4 * k + 4] + pack('>l', 100 * k - 300) for k in range(count))


TEX_TAGS = ((22, b'SlntSpacStreShnkXHgtQuadMtSpNum1Num2Num3Dnm1Dnm2Sup1Sup2Sup3Sub1Sub2SpDpSbDpDlm1Dlm2AxHt'),
            (13, b'SlntSpacStreShnkXHgtQuadMtSpRlTkBOS1BOS2BOS3BOS4BOS5'), (8, b'SlntSpacStreShnkXHgtQuadExSpQqqq'), (3, b'SlntSpacStreShnkXHgtQuadExSpQqqq'))


def own():
    out = {}
    lookups = [(b'First lookup', [(b'its subtable', None), (None, None)]), (None, [(b'x', None)] * 9), ('third ä'.encode(), None), (b'4', [(b'sub4', [b'A1', None, b'A3'])]), (b'5', [(b'sub5', [b'B1', b'B2'])])]
    full = group([(b'fcmt', text_part('Kömment'.encode())), (b'flog', text_part(b'log\nof changes')), (b'cmnt', comment_part(1, [b'one', b'', b'three', 'vier ä'.encode()])),
                  (b'colr', pack('>HHHHL', 0, 1, 1, 4, 0xFF0000)), (b'GSUB', name_part(lookups)), (b'GPOS', name_part(lookups)), (b'abcd', b'1234')])
    wide = group([(b'fcmt', text_part(b'K\xf6mment')), (b'flog', text_part(b'x\xf6y', 0)), (b'fcmt', text_part(b'xy', 0)), (b'cmnt', comment_part(3, ['ä€😀'.encode(), b'abc', b'x'], 0))])
    odd = group([(b'fcmt', text_part(b'x', 3)), (b'flog', text_part(b'xx', 0)), (b'cmnt', comment_part(3, [b'a1', b'abc', b'x'], 1, True)), (b'cmnt', pack('>HHHHL', 1, 1, 60000, 60001, 3)),
                 (b'GPOS', name_part([(b'z', None)] * 60))])
    boxes = pack('>HH', 0, 20) + b''.join(pack('>hh', 7 * i, -i) for i in range(20))
    slants = pack('>HH', 0, 30) + b''.join(pack('>h', i - 5) for i in range(30))
    for kind, path in (('otf', 'opentype/public/tex-gyre/texgyrebonum-regular.otf'), ('ttf', 'truetype/public/marvosym/marvosym.ttf')):
        data = tree(path)
        make = lambda **more: sfnt(data[:4], {**tables(data), **{k.ljust(4).encode(): v for k, v in more.items()}})
        out.update({'full.' + kind: make(PfEd=full), 'wide.' + kind: make(PfEd=wide), 'odd.' + kind: make(PfEd=odd), 'version.' + kind: make(PfEd=b'\0\0\0\1' + full[4:], TeX=b'\0\1\0\0')})
        for count, tags in TEX_TAGS:
            out['tex%d.%s' % (count, kind)] = make(TeX=group([(b'ftpm', tex_part(count, tags)), (b'htdp', boxes), (b'itlc', slants), (b'sbsp', b'')]))
    # Type 1 fonts in sfnt files
    shell = {k: v for k, v in tables(tree('truetype/public/marvosym/marvosym.ttf')).items() if k in (b'name', b'head', b'hhea', b'OS/2', b'cmap', b'post', b'maxp', b'hmtx')}
    some = lambda *keys: {k: shell[k] for k in keys if k in shell}
    for i, path in enumerate((CM % 'cmr10', CM % 'cmsy10', 'type1/urw/palatino/uplr8a.pfb')):
        data = b''.join(part for _, part in segments(tree(path)))
        out['typ1-%d.otf' % i] = sfnt(b'typ1', {**shell, b'TYP1': bytes(range(1, 23)) + data})
        out['otto-%d.otf' % i] = sfnt(b'OTTO', {**some(b'name', b'head'), b'TYP1': bytes(24) + data})
        out['bare-%d.otf' % i] = sfnt(b'typ1', {**some(b'name', b'head', b'OS/2'), b'TYP1': data})
    return out


# ---- Type 42 fonts

def wrapped():
    out = {}
    for name, path, glyphs, more in (('symbols', 'truetype/public/marvosym/marvosym.ttf', '/.notdef 0 def\n/a 5 def\n/b 6 def /c 7 def\n/zork 300 def\n/again 5 def\n/minus -4 def\n', ''),
                                     ('names', 'truetype/public/yinshui/YinshuiHei-Bold.ttf', '/.notdef 0 def\n/A 36 def\n/Aring 37 def\n/one.alt 38 def\n', '/FontInfo 9 dict dup begin\n/version (3.5) def\n/FullName (Some F\\351 Name) def\n/FamilyName (Some) def\n/Weight (Heavy) def\n/Notice (Mine) def\n/ItalicAngle -5 def\nend def\n/XUID [1 2 3] def\n/UniqueID 77 def\n'),
                                     ('chess', 'truetype/public/mpchess/mpchessfont.ttf', '', '')):
        data = tree(path)
        lines = ['<' + '\n'.join(re.findall('.{1,76}', data[k:k + 65000].hex())) + '00>\n' for k in range(0, len(data), 65000)]
        text = ('%!PS-TrueTypeFont-1.0\n11 dict begin\n/FontName /Wrapped-' + name + ' def\n/FontType 42 def\n/FontMatrix [1 0 0 1 0 0] def\n/PaintType 0 def\n/FontBBox [0 0 1 1] def\n/Encoding StandardEncoding def\n' + more
                + '/sfnts [\n' + ''.join(lines) + '] def\n')
        out['t42-%s.pfa' % name] = (text + '/CharStrings 9 dict dup begin\n' + glyphs + 'end readonly def\nFontName currentdict end definefont pop\n').encode()
    return out


# ---- damaged Type 1 fonts

def damage(r, data, times):
    data = bytearray(data)
    for _ in range(times):
        at, what = r.randrange(len(data)), r.randrange(5)
        if what == 0:
            data[at] = r.randrange(32, 127)
        elif what == 1:
            del data[at:at + r.randrange(1, 6)]
        elif what == 2:
            start = r.randrange(len(data))
            data[at:at] = data[start:start + r.randrange(1, 30)]
        elif what == 3:
            data[at] = r.choice(b'0123456789 /()[]{}\n-')
        else:
            data[at] ^= 1 << r.randrange(5)
    return bytes(data)


def damage_glyphs(r, text, times):
    """Other codes in glyphs and subroutines."""
    text, places = bytearray(text), list(re.finditer(rb' (\d+) (RD|-\|) ', text))
    for _ in range(times):
        m = r.choice(places)
        size, start = int(m[1]), m.end()
        if size >= 6:
            code = bytearray(deciphered(text[start:start + size], 4330))
            code[r.randrange(4, size)] = r.choice([r.randrange(32), r.randrange(256), 12, 10, 11, 139, 140])
            text[start:start + size] = ciphered(code, 4330)
    return bytes(text)


def damaged(count, seed):
    r, out = random.Random(seed), {}
    paths = sorted(p for p in glob.glob(os.path.join(fonts.DIST, 'type1/**/*.pfb'), recursive=True) if os.path.getsize(p) < 40000)
    for i in range(count):
        parts = segments(tree(r.choice(paths)))
        if len(parts) < 2:
            continue
        head, text, end = parts[0][1], deciphered(parts[1][1], 55665), parts[2][1] if len(parts) > 2 else b''
        what = r.randrange(6)
        if what in (0, 5):
            head = damage(r, head, r.randrange(1, 8))
        if what == 1:
            text = damage(r, text[:3000], r.randrange(1, 8)) + text[3000:]
        elif what == 2:
            text = damage_glyphs(r, text, r.randrange(1, 20))
        elif what == 3:
            text = damage(r, text, r.randrange(1, 8))
        elif what == 4:                     # not only cut off: the release would go on with what is in its memory
            text = text[:text.find(b'\n', r.randrange(len(text))) + 1] + b' ' * 5000 + b'\n'
        elif what == 5:
            text = damage_glyphs(r, damage(r, text, 2), 5)
        if re.search(rb'/Encoding *\[', head):     # the release reads on after the end of each line of a list
            continue
        text, form = ciphered(text, 55665), r.randrange(4)
        if form == 0:
            out['damaged%03d.pfa' % i] = head + text.hex().upper().encode() + b'\n' + end
        elif form == 1:
            out['damaged%03d.pfa' % i] = head + text + end
        else:
            out['damaged%03d.pfb' % i] = b''.join(bytes([0x80, kind]) + pack('<L', len(part)) + part for kind, part in ((1, head), (2, text), (1, end))) + b'\x80\x03'
    return out
