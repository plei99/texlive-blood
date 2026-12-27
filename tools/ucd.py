#!/usr/bin/env python3
"""Writes the tables of lib/ucd, lib/shape and lib/lines from the Unicode data in the ICU and HarfBuzz sources of vendor/.

usage: tools/ucd.py

lib/ucd/tables.blood gets character properties, case, decomposition and composition as three-stage tables, and
ICU's compiled line and grapheme break rules. lib/shape/tables.blood gets what the OpenType shapers want to know of
characters, the syllable machines and the language tags of HarfBuzz. lib/lines/lists.blood gets ICU's lists of words, and
lib/lines/NOTICE.txt what their authors want to be told with them.
"""
import os, re, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS = os.path.join(ROOT, 'vendor/texlive-20260301-source/libs')
ICU = os.path.join(LIBS, 'icu/icu-src/source')
HB = os.path.join(LIBS, 'harfbuzz/harfbuzz-src/src')
MAX = 0x110000


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


# ---- writing Blood

def array(name, values, doc=None, signed=False):
    """A constant array of the narrowest type that holds the values."""
    lo, hi = min(values), max(values)
    if signed:
        kind = 'i32'
    else:
        kind = 'u8' if hi < 256 else 'u16' if hi < 65536 else 'u32'
    text = '/// %s\n' % doc if doc else ''
    if kind == 'u8':
        body = ''.join('\\x%02x' % v for v in values)
        return '%sconst %s: [u8; %d] = b"%s"\n' % (text, name, len(values), body), len(values), kind
    body = ','.join(map(str, values))
    return '%sconst %s: [%s; %d] = [%s]\n' % (text, name, kind, len(values), body), len(values) * int(kind[1:]) // 8, kind


def blocks(values, size):
    """Splits values into blocks and keeps each distinct block once, overlapped with its neighbour if it can be."""
    out, at, index = [], {}, []
    for i in range(0, len(values), size):
        b = tuple(values[i:i + size])
        if len(b) < size:
            b += (b[-1],) * (size - len(b))
        if b not in at:
            at[b] = len(at)
            out.extend(b)
        index.append(at[b])
    return index, out


def width(v):
    return 1 if max(v) < 256 else 2 if max(v) < 65536 else 4


class Out:
    def __init__(self, namespace, doc):
        self.text = ['/// %s\n/// Written by tools/ucd.py: do not edit.\nnamespace %s\n\n' % (doc, namespace)]
        self.size = 0

    def array(self, name, values, doc=None, signed=False):
        t, n, kind = array(name, values, doc, signed)
        self.text.append(t)
        self.size += n
        return kind

    def string(self, name, text, doc):
        self.text.append('/// %s\nconst %s: str = "%s"\n' % (doc, name, text))
        self.size += len(text)

    def trie(self, name, fn, values, doc, limit=MAX):
        """A three-stage table of values[0:limit], and the function that reads it."""
        best = None
        for low in (3, 4, 5, 6):
            index, data = blocks(values, 1 << low)
            for mid in (3, 4, 5, 6):
                top, middle = blocks(index, 1 << mid)
                size = len(data) * width(data) + len(top) * width(top) + len(middle) * width(middle)
                if not best or size < best[0]:
                    best = size, low, mid, top, middle, data
        size, low, mid, top, middle, data = best
        while len(top) > 1 and top[-1] == top[-2]:
            top.pop()
        self.array(name + '_TOP', top, doc)
        self.array(name + '_MID', middle)
        kind = self.array(name + '_LOW', data)
        self.text.append('''
@inline fn %s(c: u32) -> %s {
    let top = (c >> %d).to_u64()
    let block = %s_TOP[if top < %d { top } else { %d }].to_u64()
    let leaf = %s_MID[block << %d | (c >> %d & %d).to_u64()].to_u64()
    %s_LOW[leaf << %d | (c & %d).to_u64()]
}

''' % (fn, kind, low + mid, name, len(top), len(top) - 1, name, mid, low, (1 << mid) - 1, name, low, (1 << low) - 1))
        print('  %-10s %6d bytes, %d+%d bits' % (name, size, low, mid))

    def save(self, path):
        with open(os.path.join(ROOT, path), 'w', encoding='utf-8') as f:
            f.write(''.join(self.text))
        print('%s: %d bytes of tables' % (path, self.size))


# ---- the Unicode character database, as ICU keeps it

def enum_of(header, prefix):
    """{short name: number} of an enum in ICU's uchar.h, whose entries carry the short names as comments."""
    names, n = {}, 0
    for m in re.finditer(r'^\s*%s(\w+)\s*(?:=\s*(\d+))?\s*,\s*/\*\[(\w+)\]\*/' % prefix, header, re.M):
        n = int(m[2]) if m[2] else n
        names[m[3]] = n
        n += 1
    return names


GC = 'Cn Lu Ll Lt Lm Lo Mn Me Mc Nd Nl No Zs Zl Zp Cc Cf Co Cs Pd Ps Pe Pc Po Sm Sc Sk So Pi Pf'.split()
BC = 'L R EN ES ET AN CS B S WS ON LRE LRO AL RLE RLO PDF NSM BN FSI LRI RLI PDI'.split()
JT = 'U C D L R T'.split()
INCB = 'None Consonant Extend Linker'.split()
STRINGS = 'bmg bpb cf dm lc slc stc suc tc uc scf scx'.split()


def load_ucd():
    default, block, props = {}, {}, [None] * MAX
    binary = set()
    for line in read(os.path.join(ICU, 'data/unidata/ppucd.txt')).splitlines():
        f = line.split(';')
        if f[0] == 'property' and f[1] == 'Binary':
            binary.update(f[2:])
        if f[0] not in ('defaults', 'block', 'cp', 'unassigned'):
            continue
        a, _, b = f[1].partition('..')
        a, b = int(a, 16), int(b or a, 16)
        p = dict(block if f[0] == 'cp' else default)
        for x in f[2:]:
            k, eq, v = x.partition('=')
            if eq:
                p[k] = v
            elif k.startswith('-'):
                p.pop(k[1:], None)
            else:
                p[k] = True
        if f[0] == 'defaults':
            default = p
            props = [p] * MAX
        elif f[0] == 'block':
            block = p
        if f[0] != 'defaults':
            # the line of a block holds for the characters without lines of their own
            props[a:b + 1] = [p] * (b + 1 - a)
    return props


def points(v):
    return [int(x, 16) for x in v.split()]


def simple(p, key, c):
    v = p.get(key)
    return c if v is None or v.startswith('<') else int(v, 16)


def make_ucd(props):
    header = read(os.path.join(ICU, 'common/unicode/uchar.h'))
    lb, gcb = enum_of(header, 'U_LB_'), enum_of(header, 'U_GCB_')
    ea = enum_of(header, 'U_EA_')
    gcb['EB'], gcb['EM'] = 13, 15
    o = Out('ucd', 'Character properties of Unicode %s.' % '17.0.0')
    # scripts, in alphabetical order
    scripts = sorted({p['sc'] for p in {id(p): p for p in props}.values()})
    sets = sorted({p['scx'] for p in {id(p): p for p in props}.values() if not p['scx'].startswith('<')})
    data, set_at = [], {}
    for s in sets:
        set_at[s] = len(data) + 1
        names = sorted(s.split(), key=lambda n: scripts.index(n) if n in scripts else 999)
        data += [len(names)] + [scripts.index(n) for n in names]
    # one record for each distinct combination of properties
    records, record_of, seen = {}, [], {}
    for c, p in enumerate(props):
        r = seen.get(id(p))
        if r is None:
            x = 0 if p['scx'].startswith('<') else set_at[p['scx']]
            flags = (1 if p.get('Bidi_M') else 0) | (2 if p.get('DI') else 0) | (4 if p.get('ExtPict') else 0)
            key = (GC.index(p['gc']), scripts.index(p['sc']), x, int(p.get('ccc', 0)), BC.index(p['bc']), lb[p['lb']],
                   ea[p['ea']], gcb[p['GCB']] | INCB.index(p['InCB']) << 5, JT.index(p['jt']) << 3 | flags)
            r = seen[id(p)] = records.setdefault(key, len(records))
        record_of.append(r)
    # the most used records first, so that they get short numbers
    print('  %d records, %d scripts, %d script sets' % (len(records), len(scripts), len(sets)))
    o.trie('RECORD', 'record', record_of, 'Which of the records below describes a character.')
    keys = sorted(records, key=records.get)
    for i, (n, d) in enumerate((('GC', 'General category.'), ('SC', 'Script, a place in SCRIPTS.'), ('SCX', 'Script extensions: 1 + a place in SCRIPT_SETS, or 0.'),
                                ('CCC', 'Combining class.'), ('BC', 'Bidi class.'), ('LB', 'Line break class.'), ('EA', 'East Asian width.'),
                                ('GCB', 'Grapheme break class; Indic conjunct break in the bits from 5.'),
                                ('BITS', 'Mirrored 1, default ignorable 2, pictographic 4; joining type in the bits from 3.'))):
        o.array('R_' + n, [k[i] for k in keys], d)
    o.array('SCRIPTS', [int.from_bytes(s.encode(), 'big') for s in scripts], 'ISO 15924 tags of the scripts.')
    o.array('SCRIPT_SETS', data, 'Sets of scripts: a count, then the scripts.')
    # case
    full, cases, case_of = [], {}, []
    special = {}
    for line in read(os.path.join(ICU, 'data/unidata/SpecialCasing.txt')).splitlines():
        f = [x.strip() for x in line.split('#')[0].split(';')]
        if len(f) == 5 and not f[4] and len(f[0]):
            special[int(f[0], 16)] = [points(f[i]) for i in (1, 2, 3)]
    for c, p in enumerate(props):
        lo, up, ti, fo = (simple(p, k, c) - c for k in ('slc', 'suc', 'stc', 'scf'))
        x = 0
        cf = points(p['cf']) if not p['cf'].startswith('<') else [c]
        if c in special or len(cf) > 1:
            m = special.get(c, [[c + lo], [c + ti], [c + up]])
            row = [cf if len(cf) > 1 else []] + [v if len(v) > 1 else [] for v in m]
            if any(row):
                x = len(full) + 1
                full += [len(row[0]) | len(row[1]) << 2 | len(row[2]) << 4 | len(row[3]) << 6]
                for v in row:
                    full += v
        case_of.append(cases.setdefault((lo, up, ti, fo, x), len(cases)))
    o.trie('CASE', 'case_record', case_of, 'Which of the case records below a character has.')
    ck = sorted(cases, key=cases.get)
    for i, n in enumerate(('LOWER', 'UPPER', 'TITLE', 'FOLD')):
        o.array('C_' + n, [k[i] for k in ck], 'Distance to the other case.', signed=True)
    o.array('C_FULL', [k[4] for k in ck], '1 + a place in FULL_CASE, or 0.')
    o.array('FULL_CASE', full, 'Mappings to several characters: two bits of length each for fold, lower, title and upper, then the characters.')
    # mirror images
    mirror = sorted((c, simple(p, 'bmg', c)) for c, p in enumerate(props) if 'bmg' in p and simple(p, 'bmg', c) != c)
    o.array('MIRROR_FROM', [a for a, _ in mirror], 'Characters with a mirror image, and the images.')
    o.array('MIRROR_TO', [b for _, b in mirror])
    pairs = sorted((c, simple(p, 'bpb', c), p['bpt']) for c, p in enumerate(props) if p.get('bpt', 'n') != 'n')
    o.array('BRACKET', [c for c, _, _ in pairs], 'Paired brackets, their partners, and whether they open.')
    o.array('BRACKET_PAIR', [b for _, b, _ in pairs])
    o.array('BRACKET_OPENS', [1 if t == 'o' else 0 for _, _, t in pairs])
    # decompositions
    texts, text_at, deco = [], {}, [0] * MAX
    for c, p in enumerate(props):
        dm = p.get('dm', '<')
        if dm.startswith('<') or p.get('dt', 'None') == 'None' or 0xAC00 <= c < 0xD7A4:
            continue
        key = (p['dt'] == 'Can', tuple(points(dm)))
        if key not in text_at:
            text_at[key] = len(texts) + 1
            units = []
            for u in key[1]:
                units += [u] if u < 0x10000 else [0xD7C0 + (u >> 10), 0xDC00 | u & 0x3FF]
            texts += [len(units) | (0x100 if key[0] else 0)] + units
        deco[c] = text_at[key]
    o.trie('DECO', 'decomposition', deco, '1 + the place of a decomposition in DECO_TEXT, or 0. Hangul syllables are computed.')
    o.array('DECO_TEXT', texts, 'One step of decomposition: its length in UTF-16 units, 256 more if canonical, and the units.')
    comp = sorted(tuple(points(p['dm'])) + (c,) for c, p in enumerate(props)
                  if p.get('dt') == 'Can' and len(p['dm'].split()) == 2 and not p.get('Comp_Ex') and not 0xAC00 <= c < 0xD7A4)
    for i, n in enumerate(('FIRST', 'SECOND', 'WHOLE')):
        o.array('COMPOSE_' + n, [t[i] for t in comp], 'Canonical compositions, sorted.' if not i else None)
    qc = {}
    qc_of = [qc.setdefault(tuple('YNM'.index(p[k + '_QC']) for k in ('NFC', 'NFD', 'NFKC', 'NFKD')), len(qc)) for p in props]
    o.trie('QUICK', 'quick', [sum(v << 2 * i for i, v in enumerate(sorted(qc, key=qc.get)[q])) for q in qc_of],
           'Quick check: two bits each for NFC, NFD, NFKC and NFKD; 0 if the character stays, 1 if not, 2 maybe.')
    return o


# ---- ICU's break rules

def icu_data():
    d = open(os.path.join(ICU, 'data/in/icudt78l.dat'), 'rb').read()
    base = struct.unpack_from('<H', d, 0)[0]
    n = struct.unpack_from('<I', d, base)[0]
    toc = [struct.unpack_from('<II', d, base + 4 + 8 * i) for i in range(n)]
    ends = [t[1] for t in toc[1:]] + [len(d) - base]
    return {d[base + a:d.index(b'\0', base + a)].decode().split('/', 1)[1]: d[base + o:base + e] for (a, o), e in zip(toc, ends)}


def code_point_trie(t):
    """All values of a serialized UCPTrie."""
    sig, opt, index_len, data_len, _, _, _ = struct.unpack_from('<IHHHHHH', t, 0)
    data_len |= (opt & 0xF000) << 4
    fast, bits = (opt >> 6) & 3, opt & 7
    index = struct.unpack_from('<%dH' % index_len, t, 16)
    data = struct.unpack_from('<%d%s' % (data_len, 'HIB'[bits]), t, 16 + 2 * index_len)
    high = struct.unpack_from('<H', t, 14)[0] << 9
    out = []
    for c in range(MAX):
        if c < (0x10000 if fast == 0 else 0x1000):
            i = index[c >> 6] + (c & 63)
        elif c >= high:
            i = data_len - 2
        else:
            i1 = (c >> 14) + (1020 if fast == 0 else 64)
            i3b = index[index[i1] + (c >> 9 & 31)]
            i3 = c >> 4 & 31
            if not i3b & 0x8000:
                b = index[i3b + i3]
            else:
                i3b = (i3b & 0x7FFF) + (i3 & ~7) + (i3 >> 3)
                i3 &= 7
                b = (index[i3b] << (2 + 2 * i3)) & 0x30000 | index[i3b + 1 + i3]
            i = b + (c & 15)
        out.append(data[i])
    return out


RULES = ['line', 'line_cj', 'line_normal', 'line_normal_cj', 'line_loose', 'line_loose_cj',
         'line_phrase_cj', 'line_normal_phrase_cj', 'line_loose_phrase_cj', 'char']


def make_breaks(o):
    files = icu_data()
    cats, tables = [], []
    for name in RULES:
        d = files['brkitr/%s.brk' % name]
        d = d[struct.unpack_from('<H', d, 0)[0]:]
        h = struct.unpack_from('<14I', d, 0)
        states, row, dictionary, looks, flags = struct.unpack_from('<5I', d, h[4])
        assert not flags & 2, 'rules that want the beginning of the text'
        eight = flags & 4
        rows = [struct.unpack_from('<%d%s' % (3 + h[3], 'B' if eight else 'H'), d, h[4] + 20 + row * i) for i in range(states)]
        status = struct.unpack_from('<%dI' % (h[13] // 4), d, h[12])
        cats.append(code_point_trie(d[h[8]:h[8] + h[9]]))
        tables.append((rows, h[3], dictionary, looks, status))
    classes = {}
    class_of = [classes.setdefault(t, len(classes)) for t in zip(*cats)]
    print('  %d break classes, %s states' % (len(classes), [len(t[0]) for t in tables]))
    o.trie('BREAK', 'break_class', class_of, 'The class of a character for the break rules.')
    ordered = sorted(classes, key=classes.get)
    # Columns that are the same in a table become one; rows are cut in chunks, and equal chunks stored once.
    start, columns, chunk_at, chunks, index, accept, look, tag = [], [], {}, [], [], [], [], []
    ends, dict_from = [], []
    CH = 8
    for k, (rows, ncat, dictionary, looks, status) in enumerate(tables):
        col, number, reps = {}, [], []
        for c in range(ncat):
            sig = tuple(r[3 + c] for r in rows)
            if sig not in col:
                col[sig] = len(col)
                reps.append(c)
            number.append(col[sig])
        columns += [number[t[k]] | (128 if t[k] >= dictionary else 0) for t in ordered]
        ends.append(number[1])
        wide = (len(reps) + CH - 1) // CH
        start.append((len(index), wide, len(accept)))
        for r in rows:
            line = [r[3 + c] for c in reps]
            line += [0] * (wide * CH - len(line))
            for i in range(0, len(line), CH):
                t = tuple(line[i:i + CH])
                if t not in chunk_at:
                    chunk_at[t] = len(chunk_at)
                    chunks += t
                index.append(chunk_at[t])
            accept.append(r[0]); look.append(r[1]); tag.append(r[2])
        # a tag stands for a set of statuses, the last being the largest: 100 is a mandatory break
        tag[start[-1][2]:] = [max(status[s + 1:s + 1 + status[s]]) for s in tag[start[-1][2]:]]
    o.array('B_COLUMN', columns, 'For each rule set in turn, the column of a class; 128 more if the class wants a dictionary.')
    o.array('B_START', [x for t in start for x in t], 'Of each rule set: where its rows start in B_INDEX, chunks in a row, its first state.')
    o.array('B_END', ends, 'The column that stands for the end of the text.')
    o.array('B_INDEX', index, 'The chunks that make up the rows.')
    o.array('B_CHUNK', chunks, 'Next states, %d in a chunk.' % CH)
    o.array('B_ACCEPT', accept, 'Of each state: 1 if a break may follow, more if a break seen earlier holds.')
    o.array('B_LOOK', look, 'Of each state: the number under which to remember this place.')
    o.array('B_TAG', tag, 'Of each state: 100 for a mandatory break.')
    o.text.append('const BREAK_CLASSES: u64 = %d\n' % len(classes))


# ---- the lists of words

def words_of(name):
    """All words of a dictionary of ICU, a BytesTrie; each letter as its distance from the first of the script."""
    d = icu_data()['brkitr/%sdict.dict' % name]
    d = d[struct.unpack_from('<H', d, 0)[0]:]
    t, out = d[struct.unpack_from('<I', d, 0)[0]:], []

    def number(p, lead, starts):
        """The number at p, whose first byte is `lead`, and where it ends; `starts` are the least first bytes of 1, 2, 3... bytes."""
        size = max(i for i, s in enumerate(starts) if lead >= s)
        return (lead - starts[size] << 8 * size) + int.from_bytes(t[p + 1:p + 1 + size], 'big'), p + 1 + size

    def value(p):
        return (t[p] & 1,) + number(p, t[p] >> 1, (0x10, 0x51, 0x6C, 0x7E, 0x7F))

    def jump(p):
        v, p = number(p, t[p], (0, 0xC0, 0xF0, 0xFE, 0xFF))
        return p, p + v

    def node(p, w):
        l = t[p]
        if l >= 0x20:
            final, _, p = value(p)
            out.append(w)
            if not final:
                node(p, w)
        elif l >= 0x10:
            n = l - 0xF
            node(p + 1 + n, w + t[p + 1:p + 1 + n])
        else:
            if l == 0:
                p += 1
                l = t[p]
            branch(p + 1, l + 1, w)

    def branch(p, n, w):
        while n > 5:
            p, less = jump(p + 1)
            branch(less, n >> 1, w)
            n -= n >> 1
        for _ in range(n - 1):
            letter = t[p:p + 1]
            final, v, p = value(p + 1)
            if final:
                out.append(w + letter)
            else:
                node(p + v, w + letter)
        node(p + 1, w + t[p:p + 1])

    node(0, b'')
    return sorted(out)


def make_words(o):
    for name in 'thai lao khmer burmese'.split():
        words = words_of(name)
        shared, letters, last = bytearray(), bytearray(), b''
        for w in words:
            k = 0
            while w[:k + 1] == last[:k + 1]:
                k += 1
            shared.append(k)
            letters += w[k:] + b'\xfc'
            last = w
        data = zlib.compress(struct.pack('<I', len(words)) + shared + letters, 9)
        print('  %s: %d words, %d bytes' % (name, len(words), len(data)))
        o.array(name.upper() + '_WORDS', data)
    notice = read(os.path.join(ICU, '../LICENSE'))
    parts = re.split(r'\n-{70}\n', notice)
    wanted = [parts[0]] + [p for p in parts if re.search(r'^(Lao|Burmese) Word Break', p.strip())]
    assert len(wanted) == 3
    with open(os.path.join(ROOT, 'lib/lines/NOTICE.txt'), 'w', encoding='utf-8') as f:
        f.write('The rules for lines and the lists of words here are from ICU 78, and come with these notices.\n\n' + ('\n' + '-' * 70 + '\n').join(wanted) + '\n')


# ---- what the shapers of HarfBuzz know

TAG = r"HB_TAG\s*\('(.)','(.)','(.)','(.)'\)"


def between(text, start, end='\n}'):
    a = text.index(start)
    return text[a:text.index(end, a)]


def script_tags():
    """The four letters of each HB_SCRIPT_ name."""
    text = read(os.path.join(HB, 'hb-script-list.h'))
    return {m[0]: ''.join(m[1:]) for m in re.findall(r"(HB_SCRIPT_\w+)\s*=\s*" + TAG, text)}


def make_languages(o):
    text = read(os.path.join(HB, 'hb-ot-tag-table.hh'))
    for digits in '23':
        part = between(text, 'ot_languages%s[]' % digits, '\n};')
        words = []
        for line in part.split('\n')[1:]:
            tags = [''.join(t) for t in re.findall(TAG, line)]
            if tags:
                words.append(tags[0][:int(digits)] + (tags[1] if len(tags) > 1 else '----'))
        o.string('LANGUAGES%s' % digits, ''.join(words), 'Languages of %s letters with their OpenType tags; dashes stand for no tag.' % digits)
    rules = []
    first = ''
    test = ''
    body = between(text, 'hb_ot_tags_from_complex_language')
    for block in re.split(r'return true;', body):
        for m in re.finditer(r"case '(.)':", block):
            first = m[1]
        if 'if (' not in block:
            continue
        tags = ''.join(''.join(t) for t in re.findall(TAG, block))
        test = block[block.rindex('if ('):]
        start = re.search(r'strncmp \(&lang_str\[1\], "([^"]*)"', test)
        sub = re.search(r'subtag_matches \(\w+, limit, "([^"]*)"', test)
        whole = re.search(r'lang_matches \(&lang_str\[1\], limit, "([^"]*)"', test)
        all_of = re.search(r'strcmp \(&lang_str\[1\], "([^"]*)"', test)
        if all_of:
            rules.append('%s ! %s' % (first + all_of[1], tags))
        elif whole:
            rules.append('%s = %s' % (first + whole[1], tags))
        elif start:
            rules.append('%s %s %s' % (first + start[1], sub[1], tags))
        else:
            rules.append('* %s %s' % (sub[1], tags))
    assert len(rules) > 80 and all(len(r.split(' ', 2)[2]) % 4 == 0 for r in rules)
    o.string('LANGUAGE_RULES', '\\n'.join(rules) + '\\n', 'Languages with more parts: how the name starts, what else is in it (= for nothing), the tags.')


def make_scripts(o):
    names = script_tags()
    text = read(os.path.join(HB, 'hb-common.cc'))
    part = between(text, 'hb_script_get_horizontal_direction (')
    a, b = part.split('return HB_DIRECTION_RTL;')
    pick = lambda t: ''.join(names[n] for n in re.findall(r'case (HB_SCRIPT_\w+)', t))
    o.string('RTL_SCRIPTS', pick(a), 'Scripts that run from right to left.')
    o.string('EITHER_WAY_SCRIPTS', pick(b.split('return HB_DIRECTION_INVALID;')[0]), 'Scripts that run either way.')
    text = read(os.path.join(HB, 'hb-ot-shaper.hh'))
    part = between(text, 'hb_ot_shaper_categorize (')
    o.string('USE_SCRIPTS', pick(part[part.index('HB_SCRIPT_MYANMAR_ZAWGYI:') if 'HB_SCRIPT_MYANMAR_ZAWGYI:' in part else 0:].split('hb_ot_shaper_myanmar_zawgyi;')[-1]), 'Scripts for the universal shaper.')


def make_names(o):
    names = re.findall(r'HB_STR\("([^"]*)"\)', read(os.path.join(HB, 'hb-ot-cff1-std-str.hh')))
    assert len(names) == 391
    o.string('CFF_NAMES', ' '.join(names) + ' ', 'The glyph names that every CFF font knows.')
    text = read(os.path.join(HB, 'hb-ot-cff1-table.cc'))
    for c, name, doc in (('standard_encoding_to_sid', 'STANDARD_NAMES', 'Which of these names the characters of the standard encoding have.'),
                         ('expert_charset_to_sid', 'EXPERT_NAMES', 'The names of the glyphs of fonts with the expert set.'),
                         ('expert_subset_charset_to_sid', 'EXPERT_SUBSET_NAMES', 'The same for the expert subset.')):
        part = between(text, c + ' []')
        o.array(name, [int(n) for n in re.findall(r'\d+', part[part.index('{'):])], doc)


def make_apple(o):
    header = read(os.path.join(HB, 'hb-aat-layout.h'))
    number = {n: int(v, 0) for n, v in re.findall(r'(HB_AAT_LAYOUT_FEATURE_\w+)\s*=\s*(\d+)', header)}
    out = []
    text = re.sub(r'\(hb_aat_layout_feature_\w+_t\)', '', read(os.path.join(HB, 'hb-aat-layout.cc')))
    value = lambda n: number[n] if n in number else int(n)
    for tag, kind, on, off in re.findall(r"\{HB_TAG \((.*?)\),\s*(\w+),\s*(\w+),\s*(\w+)\}", text):
        out += [int.from_bytes(''.join(re.findall(r"'(.)'", tag)).encode(), 'big'), value(kind) << 16 | value(on) << 8 | value(off)]
    assert len(out) == 156
    o.array('APPLE_FEATURES', out, "Feature tags, each with Apple's number for the feature and the settings for on and off.")


# ---- the shapers of single scripts

def parse(rule, names):
    """An expression of Ragel as a tree: numbers, ('.', a, b), ('|', a, b), ('*', a), and None for nothing."""
    tokens = re.findall(r'\w+|[()|*?+]', rule)

    def union():
        a = concat()
        while tokens and tokens[0] == '|':
            tokens.pop(0)
            a = ('|', a, concat())
        return a

    def concat():
        a = item()
        while tokens and tokens[0] not in ')|':
            a = ('.', a, item())
        return a

    def item():
        t = tokens.pop(0)
        if t == '(':
            a = union()
            tokens.pop(0)
        else:
            a = names[t]
        while tokens and tokens[0] in '*?+':
            t = tokens.pop(0)
            a = ('*', a) if t == '*' else ('|', a, None) if t == '?' else ('.', a, ('*', a))
        return a
    return union()


def machine(o, name, path, width):
    """The syllables of a script as a table of states. The longest match counts, and of equal ones the first rule."""
    text = re.sub(r'#.*', '', read(path))
    names = {n: int(v) for n, v in re.findall(r'export (\w+)\s*= (\d+);', text)}
    numbers = dict(names)
    body = text[text.rindex('export'):]
    body = body[body.index(';') + 1:]
    for n, rule in re.findall(r'(\w+)\s*=\s*([^;]*);', body[:body.index('main :=')]):
        names[n] = 'any' if rule.strip() == 'any' else parse(rule, names)
    kinds = re.search(r'enum \w+ \{(.*?)\}', text, re.S).group(1).replace(',', ' ').split()
    rules = [(parse(rule, names), kinds.index(kind)) for rule, kind in
             re.findall(r'\s*(.*?)\s*=>\s*\{ found_syllable \((\w+)\)', body[body.index('main := |*') + 10:])]
    steps, empty = [], []

    def state():
        steps.append({})
        empty.append(set())
        return len(steps) - 1

    def build(e, a, z):
        if e is None:
            empty[a].add(z)
        elif isinstance(e, int):
            steps[a].setdefault(e, set()).add(z)
        elif e == 'any':
            for c in range(width):
                steps[a].setdefault(c, set()).add(z)
        elif e[0] == '.':
            m = state()
            build(e[1], a, m)
            build(e[2], m, z)
        elif e[0] == '|':
            build(e[1], a, z)
            build(e[2], a, z)
        else:
            m = state()
            empty[a].add(m)
            empty[m].add(z)
            build(e[1], m, m)

    def close(states):
        out, work = set(states), list(states)
        while work:
            for n in empty[work.pop()] - out:
                out.add(n)
                work.append(n)
        return frozenset(out)
    start = state()
    ends = {}
    for i, (e, kind) in enumerate(rules):
        z = state()
        ends[z] = i
        build(e, start, z)
    first = close([start])
    known, order, table = {first: 0}, [first], []
    for s in order:
        row = []
        for c in range(width):
            t = close({n for a in s for n in steps[a].get(c, ())})
            if t and t not in known:
                known[t] = len(order)
                order.append(t)
            row.append(known[t] if t else -1)
        table.append(row)
    accept = [rules[min(ends[z] for z in s if z in ends)][1] + 1 if any(z in ends for z in s) else 0 for s in order]
    # Join the states that behave alike.
    group = accept[:]
    while True:
        keys = [(group[i], tuple(group[t] if t >= 0 else -1 for t in table[i])) for i in range(len(table))]
        index = {}
        new = [index.setdefault(k, len(index)) for k in keys]
        if len(index) == len(set(group)):
            break
        group = new
    rows = {}
    for i, g in enumerate(new):
        rows.setdefault(g, [accept[i]] + [new[t] + 1 if t >= 0 else 0 for t in table[i]])
    rows = [[0] * (width + 1)] + [rows[g] for g in range(len(rows))]
    columns = list(zip(*rows))
    distinct = [columns[0]] + sorted(set(columns[1:]))
    o.array(name + '_COLUMNS', [distinct.index(c, 1) for c in columns[1:]], 'The columns of the kinds of characters in the next table.')
    o.array(name + '_STATES', [r[distinct.index(c)] if 0 else c[i] for i in range(len(rows)) for c in distinct],
            'For each state what ends in it, plus one, and the next states. State 0 ends the syllable.')
    o.text.append('const %s_WIDTH: u64 = %d\n' % (name, len(distinct)))
    print('  %s: %d states, %d columns' % (name, len(rows), len(distinct)))
    return numbers


def packed(path, fn, call, limit):
    """Evaluates a table that packTab wrote as C: `fn` names its helper functions, `call` the one to use."""
    text = read(path)
    if '#else' in text:
        text = text[:text.index('#else')]
    env = {}
    for n, v in re.findall(r'(?:static const \w+|^)\s*(\w+)\s*\[\d+\]\s*=\s*\{(.*?)\}', text, re.S | re.M):
        env[n] = eval('[' + re.sub(r'/\*.*?\*/', '', v) + ']', {}, fn)
    for n, args, e in re.findall(r'(\w+) \((.*?)\)\s*\{\s*return ([^;]*);', text):
        names = [a.split()[-1].strip('*') for a in args.split(',')]
        e = re.sub(r'\b(\d+)u\b', r'\1', e)
        e = re.sub(r'\b(\d+)\+(\w+_u8)\b', r'\2[\1:]', e)
        if '?' in e:
            c, rest = e.split('?')
            a, b = rest.rsplit(':', 1)
            e = '(%s) if (%s) else (%s)' % (a, c, b)
        env[n] = eval('lambda %s: %s' % (','.join(names), e.replace('\n', ' ')), env)
    return [env[call](u) for u in range(limit)]


def make_shapers(o):
    rl = lambda s: os.path.join(HB, 'hb-ot-shaper-%s-machine.rl' % s)
    kinds = {'I': machine(o, 'INDIC', rl('indic'), 58), 'K': machine(o, 'KHMER', rl('khmer'), 58), 'M': machine(o, 'MYANMAR', rl('myanmar'), 58)}
    use = machine(o, 'USE', rl('use'), 57)

    text = read(os.path.join(HB, 'hb-ot-shaper-indic-table.cc'))
    position = {n: int(v) for n, v in re.findall(r'(POS_\w+) = (\d+)', read(os.path.join(HB, 'hb-ot-shaper-indic.hh')))}
    number = {n: kinds[k][v] for n, k, v in re.findall(r'#define (OT_\w+) ([IKM])_Cat\((\w+)\)', text)}
    short = {n: number.get(v, position.get(v)) for n, v in re.findall(r'#define (_\w+)\s+((?:OT|POS)_\w+)', text)}
    entry = lambda a, b: short['_OT_' + a] | short['_POS_' + b] << 8
    values = [entry('X', 'X')] * 0x12000
    part = text[text.index('indic_table[] = {'):]
    flat = [entry(a, b) for a, b in re.findall(r'_\((\w+), *(\w+)\)', re.sub(r'/\*.*?\*/', '', part[:part.index('};')], flags=re.S))]
    offset = {n: int(v) for n, v in re.findall(r'#define (indic_offset_\w+) (\d+)', text)}
    for a, b, at in re.findall(r'\(u, (0x\w+)u, (0x\w+)u\)\) return indic_table\[u - 0x\w+u \+ (\w+)\]', part):
        for u in range(int(a, 16), int(b, 16) + 1):
            values[u] = flat[offset[at] + u - int(a, 16)]
    for u, a, b in re.findall(r'u == (0x\w+)u\)\) return _\((\w+), *(\w+)\)', part):
        values[int(u, 16)] = entry(a, b)
    o.trie('INDIC_KIND', 'indic_kind', values, 'What a character is in the scripts of India, Khmer and Myanmar, and its position in a syllable in the upper half.', 0x12000)

    path = os.path.join(HB, 'hb-ot-shaper-use-table.hh')
    o.trie('USE_KIND', 'use_kind', packed(path, use, 'hb_use_get_category', 0x20000) , 'What a character is for the universal shaper.', 0x20000)

    text = read(os.path.join(HB, 'hb-ot-shaper-vowel-constraints.cc'))
    pairs = []
    body = text[text.index('switch ((unsigned)'):]
    # Letters stand in front of an inner switch or a comparison, several of them on a line at times.
    for m in re.finditer(r'((?:case 0x\w+u:\s*)+)(switch \(buffer->cur \(1\)\.codepoint\)\s*\{(.*?)\}|matched = (0x\w+)u ==|if \(0x094Du)', body, re.S):
        letters = [int(x, 16) for x in re.findall(r'0x\w+(?=u)', m[1])]
        signs = [int(x, 16) for x in re.findall(r'0x\w+(?=u)', m[3])] if m[3] else [int(m[4], 16)] if m[4] else []
        assert signs or letters == [0x930]
        pairs += [a << 11 | b - a + 1024 for a in letters for b in signs]
    # Tamil has only one, written in another way.
    for a, b in re.findall(r'if \(0x(\w+)u == buffer->cur \(\)\.codepoint &&\s*0x(\w+)u ==', body): pairs.append(int(a, 16) << 11 | int(b, 16) - int(a, 16) + 1024)
    seen = {x >> 11 for x in pairs} | {(x >> 11) + (x & 2047) - 1024 for x in pairs}
    assert {int(x, 16) for x in re.findall(r'0x\w+(?=u)', body)} - seen <= {0x930, 0x94D, 0x907}, [hex(int(x, 16)) for x in re.findall(r'0x\w+(?=u)', body) if int(x, 16) not in seen]
    o.array('BAD_VOWELS', sorted(pairs), 'Letters and vowel signs that look like another letter together, so that a circle goes between them: the letter, and in 11 bits how far the sign is from it.')

    text = read(os.path.join(HB, 'hb-ot-shaper-arabic-table.hh'))
    part = text[text.index('shaping_table['):text.index('#define SHAPING_TABLE_FIRST')]
    forms = [int(n, 16) for r in re.findall(r'\{(0x\w+u, *0x\w+u, *0x\w+u, *0x\w+u)\}', part) for n in re.findall(r'0x(\w+)u', r)]
    assert len(forms) == 4 * (0x6D3 - 0x621 + 1)
    o.array('ARABIC_FORMS', forms, 'The initial, medial, final and isolated forms of the characters from U+0621 on.')
    for name, c in (('ARABIC_LIGATURES3', 'ligature_3_table'), ('ARABIC_LIGATURES', 'ligature_table'), ('ARABIC_MARK_LIGATURES', 'ligature_mark_table')):
        part = text[text.index('} %s[] =' % c):]
        out = []
        for first, rest in re.findall(r'\{ (0x\w+)u, \{\n(.*?)\n  \}\}', part[:part.index('\n};')], re.S):
            for a, b in re.findall(r'\{ *\{(.*?)\}, *(0x\w+)u *\}', rest):
                out += [int(b, 16), int(first, 16)] + [int(n, 16) for n in re.findall(r'(0x\w+)u', a)]
        o.array(name, out, 'Ligatures: the character, then its parts.')
    path = os.path.join(HB, 'hb-ot-shaper-arabic-pua.hh')
    for name, c in (('SIMPLIFIED', 'simp'), ('TRADITIONAL', 'trad')):
        values = packed(path, {}, '_hb_arabic_pua_%s_map' % c, 0x10000)
        o.trie(name + '_ARABIC', name.lower() + '_arabic', values, 'Where old symbol fonts have Arabic letters.', 0x10000)


if __name__ == '__main__':
    props = load_ucd()
    out = make_ucd(props)
    make_breaks(out)
    out.save('lib/ucd/tables.blood')
    out = Out('shape', 'What the shapers know of scripts, languages and characters.')
    make_scripts(out)
    make_languages(out)
    make_names(out)
    make_apple(out)
    make_shapers(out)
    out.save('lib/shape/tables.blood')
    out = Out('lines', 'The lists of words of ICU, for scripts without spaces between words: see NOTICE.txt.')
    make_words(out)
    out.save('lib/lines/lists.blood')
