"""Compares lib/ucd and lib/shape with ICU and HarfBuzz as TeX Live bundles them.

    python3 tools/parity/shape.py text            properties, normalisation, bidi, breaks
    python3 tools/parity/shape.py shape [FONT…]   shaping, by script
    python3 tools/parity/shape.py glyphs [FONT…]  names, metrics and outlines of glyphs, measures and MATH tables of fonts

The variables EACH (cases for each font and script), SCRIPTS, CUT (tables to take out of the fonts first), SEED, SHOW (differences to print for each font) and
WORST change what `shape` does. Both sides read a file of commands and print one line for each: the driver cmd/shape_cmd, built to
build/agents/shape/shape, and the native build/agents/shape/oracle (oracle.cpp, build_oracle.sh).
"""
import collections
import json
import os
import random
import re
import struct
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.path.join(ROOT, 'build/agents/shape')
ICU = os.path.join(ROOT, 'vendor/texlive-20260301-source/libs/icu/icu-src/source')


def run(tool, commands, env=None):
    """The answers of a tool, a line per command; None for the commands from the one where it died."""
    path = os.path.join(WORK, 'cmd-%d.txt' % os.getpid())
    with open(path, 'w') as f:
        f.write('\n'.join(commands) + '\n')
    p = subprocess.run([os.path.join(WORK, tool), path], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       env=dict(os.environ, **(env or {})))
    os.unlink(path)
    lines = p.stdout.decode('latin-1').split('\n')[:-1]
    if p.returncode:
        print('  %s stopped with %d after %d lines: %s' % (tool, p.returncode, len(lines), p.stderr.decode()[-300:]))
    return lines


def compare(name, commands, show=5, same=lambda a, b: a == b):
    ours, theirs = run('shape', commands), run('oracle', commands)
    asked = [c for c in commands if c[0] not in 'FU'] if len(theirs) <= len(commands) else ['U'] * len(theirs)
    bad = 0
    for i, want in enumerate(theirs):
        got = ours[i] if i < len(ours) else None
        if got is not None and same(got, want):
            continue
        bad += 1
        if bad <= show:
            print('   ', asked[i][:300], '\n      want', want[:400], '\n      got ', str(got)[:400])
    print('%-28s %8d cases, %d differ' % (name, len(theirs), bad))
    return bad


# ---- text

def text_tests():
    rnd = random.Random(1)
    data = os.path.join(ICU, 'test/testdata/')

    def rows(path):
        for line in open(path, encoding='utf-8'):
            line = line.split('#')[0].strip()
            if line:
                yield line

    def sets(line):  # the scripts of an extension are a set
        f = line.split(' ')
        s = f[2].split(',')
        f[2] = ','.join(s[:1] + sorted(s[1:]))
        return f

    compare('properties', ['U'], same=lambda a, b: a == b or sets(a) == sets(b))

    # characters of every kind: one or more for each distinct line of properties
    kinds = collections.defaultdict(list)
    for line in run('oracle', ['U']):
        f = line.split(' ')
        kinds[(f[1], f[2].split(',')[0], f[3], f[4], f[7], f[8], f[9])].append(f[0])
    kinds = list(kinds.values())
    marks = [c for k in kinds for c in k[:40] if len(k) < 3000][:4000]

    def words(n, most, pool=None):
        for _ in range(n):
            few = [rnd.choice(rnd.choice(pool or kinds)) for _ in range(rnd.randint(1, 6))]
            yield ' '.join(rnd.choice(few) if rnd.random() < .6 else rnd.choice(rnd.choice(pool or kinds))
                           for _ in range(rnd.randint(1, most)))

    out = ['N ' + x for r in rows(os.path.join(ICU, 'data/unidata/NormalizationTest.txt')) if r[0] != '@'
           for x in r.split(';')[:5]]
    compare('NormalizationTest', out)
    compare('normalisation, random', ['N ' + w for w in words(60000, 24)] +
            ['N ' + ' '.join(rnd.choice(marks) for _ in range(rnd.randint(2, 40))) for _ in range(20000)])

    def direction(a, b):
        # ICU calls some texts mixed although all their visual runs go one way
        x, y = a.split(' '), b.split(' ')
        return y[1] == '2' and x[:1] + x[2:] == y[:1] + y[2:]

    out = []
    for r in rows(data + 'BidiCharacterTest.txt'):
        f = r.split(';')
        out.append('B %s %s' % ({'0': 0, '1': 1, '2': 254}[f[1]], f[0]))
    compare('BidiCharacterTest', out, same=lambda a, b: a == b or direction(a, b))
    stands = dict(L='61', R='5D0', EN='30', ES='2B', ET='24', AN='661', CS='2C', B='2029', S='9', WS='20', ON='26',
                  LRE='202A', LRO='202D', AL='627', RLE='202B', RLO='202E', PDF='202C', NSM='300', BN='AD',
                  FSI='2068', LRI='2066', RLI='2067', PDI='2069')
    out = []
    for r in rows(data + 'BidiTest.txt'):
        if r[0] == '@':
            continue
        f = r.split(';')
        t = ' '.join(stands[x] for x in f[0].split())
        out += ['B %d %s' % (level, t) for bit, level in ((1, 254), (2, 0), (4, 1)) if int(f[1]) & bit]
    compare('BidiTest', out, same=lambda a, b: a == b or direction(a, b))
    signs = [[v] for v in stands.values()] + [['28', '29', '5B', '5D', '2329', '3009'], ['61', '5D0', '627', '31', '662'], ['A', 'D', '2029']]
    compare('bidi, random', ['B %d %s' % (rnd.choice((0, 1, 254, 255)), w)
                             for w in list(words(60000, 40, signs)) + list(words(30000, 30))],
            same=lambda a, b: a == b or direction(a, b))

    def broken(name, letter):
        out = []
        for r in rows(data + name + 'BreakTest.txt'):
            t = ' '.join(re.findall('[0-9A-F]{4,}', r))
            out.append('%s - %s' % (letter, t))
        return out
    compare('GraphemeBreakTest', broken('Grapheme', 'C'))
    compare('graphemes, random', ['C - ' + w for w in words(60000, 30)])
    compare('LineBreakTest', broken('Line', 'L'))
    # Thai, Lao, Khmer and Burmese words need the dictionaries
    known = [k for k in kinds if not any(0xE00 <= int(c, 16) < 0xF00 or 0x1000 <= int(c, 16) < 0x10A0 or 0x1780 <= int(c, 16) < 0x1800
                                         or 0xA9E0 <= int(c, 16) < 0xAA00 or 0xAA60 <= int(c, 16) < 0xAA80 or 0x19E0 <= int(c, 16) < 0x1A00
                                         or 0x1950 <= int(c, 16) < 0x19E0 or 0x116D0 <= int(c, 16) < 0x116E4 or 0x11700 <= int(c, 16) < 0x11750 or 0x1A20 <= int(c, 16) < 0x1AB0 for c in k)]
    for locale in ['-', 'en', 'fi', 'sv', 'de', 'ja', 'zh', 'zh_Hant', 'ko', 'th', 'xx', 'ja_JP'] + \
            [a + '@lb=' + b for a in ('en', 'ja', 'zh', 'ko', 'fi') for b in ('strict', 'normal', 'loose')] + \
            ['ja@lw=phrase', 'ko@lw=phrase', 'ja@lb=loose;lw=phrase']:
        compare('lines, random, ' + locale, ['L %s %s' % (locale, w) for w in words(12000, 30, known)], 2)


# ---- shaping

DAT = os.path.join(ICU, 'data/in/icudt78l.dat')


def scripts():
    """The script of each character."""
    cache = os.path.join(WORK, 'scripts.json')
    if not os.path.exists(cache):
        t = {}
        for line in run('oracle', ['U']):
            f = line.split(' ', 3)
            t[int(f[0], 16)] = f[2].split(',')[0]
        json.dump(t, open(cache, 'w'))
    return {int(k): v for k, v in json.load(open(cache)).items() if v != 'Zzzz'}


def corpus(script_of):
    """Words by script, from the texts in ICU's locale data: names of months, countries, units and so on."""
    cache = os.path.join(WORK, 'words.json')
    if os.path.exists(cache):
        return json.load(open(cache))
    data = open(DAT, 'rb').read()
    found = collections.defaultdict(set)
    for odd in (0, 1):
        text = data[odd:odd + (len(data) - odd) // 2 * 2].decode('utf-16-le', 'surrogatepass')
        for m in re.finditer('[\u0080-\ud7ff\uf900-\uffef A-z\u200c\u200d.,\\-]{3,80}', text):
            kinds = collections.Counter(script_of.get(ord(c), 'Zzzz') for c in m[0])
            if 'Zzzz' in kinds:
                continue
            kinds = {k: n for k, n in kinds.items() if k not in ('Zyyy', 'Zinh')}
            if len(kinds) == 1 and list(kinds.values())[0] >= 2:
                found[list(kinds)[0]].add(m[0].strip())
    found = {k: sorted(v) for k, v in found.items()}
    json.dump(found, open(cache, 'w'))
    return found


def tables(path):
    """The fonts of a file: the number, and where each table is."""
    d = open(path, 'rb').read()
    starts = [0]
    if d[:4] == b'ttcf':
        starts = struct.unpack_from('>%dI' % struct.unpack_from('>I', d, 8)[0], d, 12)
    if d[:4] not in (b'ttcf', b'\0\1\0\0', b'OTTO', b'true'):
        return
    for i, at in enumerate(starts):
        n = struct.unpack_from('>H', d, at + 4)[0]
        yield i, d, {d[p:p + 4].decode('latin-1'): struct.unpack_from('>II', d, p + 8) for p in range(at + 12, at + 12 + 16 * n, 16)}


def characters(d, t):
    if 'cmap' not in t:
        return set()
    base = t['cmap'][0]
    out = set()
    for k in range(struct.unpack_from('>H', d, base + 2)[0]):
        pid, enc, off = struct.unpack_from('>HHI', d, base + 4 + 8 * k)
        at = base + off
        kind = struct.unpack_from('>H', d, at)[0]
        if kind == 4:
            n = struct.unpack_from('>H', d, at + 6)[0] // 2
            ends = struct.unpack_from('>%dH' % n, d, at + 14)
            begins = struct.unpack_from('>%dH' % n, d, at + 16 + 2 * n)
            for a, b in zip(begins, ends):
                out.update(range(a, min(b, 0xFFFE) + 1))
        elif kind == 12:
            for j in range(struct.unpack_from('>I', d, at + 12)[0]):
                a, b, _ = struct.unpack_from('>III', d, at + 16 + 12 * j)
                out.update(range(a, min(b, 0x10FFFF) + 1))
    return out


def tags(d, t):
    """Scripts, languages and features that GSUB and GPOS name."""
    scr, lang, feat = set(), set(), set()
    for name in ('GSUB', 'GPOS'):
        if name not in t or t[name][1] < 10:
            continue
        g = t[name][0]
        s, f = struct.unpack_from('>HH', d, g + 4)
        for i in range(struct.unpack_from('>H', d, g + s)[0]):
            tag, o = struct.unpack_from('>4sH', d, g + s + 2 + 6 * i)
            scr.add(tag.decode('latin-1'))
            for j in range(struct.unpack_from('>H', d, g + s + o + 2)[0]):
                lang.add(d[g + s + o + 4 + 6 * j:][:4].decode('latin-1'))
        for i in range(struct.unpack_from('>H', d, g + f)[0]):
            feat.add(d[g + f + 2 + 6 * i:][:4].decode('latin-1'))
    return scr, sorted(lang), sorted(f for f in feat if re.fullmatch('[ -Z^-~]{4}', f) and not set(f) & set(' ,|=[]'))


def all_fonts():
    for top in (os.path.join(ROOT, 'texlive-release/texmf-dist/fonts'), '/System/Library/Fonts', '/Library/Fonts',
                os.path.expanduser('~/Library/Fonts')):
        for where, _, names in sorted(os.walk(top)):
            for n in sorted(names):
                if n.lower().endswith(('.otf', '.ttf', '.ttc')):
                    yield os.path.join(where, n)


LANGUAGES = {'Latn': ['en', 'de', 'nl', 'tr', 'ro', 'pl', 'vi', 'ca', 'az', 'mt'], 'Cyrl': ['ru', 'sr', 'bg', 'mk', 'uk', 'ba'],
             'Grek': ['el', 'el-polyton'], 'Arab': ['ar', 'fa', 'ur', 'sd', 'ks', 'ku'], 'Hebr': ['he', 'yi'],
             'Hani': ['zh-Hans', 'zh-Hant', 'ja', 'ko', 'zh-HK'], 'Hang': ['ko'], 'Deva': ['hi', 'mr', 'ne', 'sa'],
             'Beng': ['bn', 'as'], 'Mymr': ['my', 'ksw', 'mnw', 'shn'], 'Thai': ['th'], 'Khmr': ['km'], 'Laoo': ['lo']}
JOINERS = [0x200C, 0x200D, 0x200D, 0x25CC, 0x20, 0x34F, 0x301, 0x323, 0xFE0F, 0xFE00, 0xAD, 0x2044, 0x31, 0x2D]


def syllables(rnd, chars, halants):
    """Something like the syllables of an Indic script."""
    letters = [c for c in chars if unicodedata.category(chr(c)) == 'Lo'] or chars
    marks = [c for c in chars if unicodedata.category(chr(c)) in ('Mn', 'Mc')]
    few = [rnd.choice(letters) for _ in range(4)]
    text = []
    for _ in range(rnd.randint(1, 3)):
        text.append(rnd.choice(few))
        while rnd.random() < .5:
            text += [rnd.choice(halants), rnd.choice(few)]
            if rnd.random() < .15:
                text.insert(-1, rnd.choice((0x200C, 0x200D)))
        while rnd.random() < .5:
            text.append(rnd.choice(marks))
    return text


def without(path, index, d, t, cut):
    """Writes a copy of a font without some tables, to see what is done for simpler fonts."""
    at = struct.unpack('>I', d[12 + 4 * index:][:4])[0] if d[:4] == b'ttcf' else 0
    n = struct.unpack('>H', d[at + 4:at + 6])[0]
    entries = [d[at + 12 + 16 * i:at + 28 + 16 * i] for i in range(n)]
    kept = [e for e in entries if e[:4].decode('latin-1') not in cut]
    d = d[:at + 4] + struct.pack('>H', len(kept)) + d[at + 6:at + 12] + b''.join(kept) + bytes(16 * (n - len(kept))) + d[at + 12 + 16 * n:]
    new = os.path.join(WORK, 'cut-%d-%s' % (index, os.path.basename(path)))
    open(new, 'wb').write(d)
    return new, d, {k: v for k, v in t.items() if k not in cut}


def shape_tests(paths, only=None, each=60, seed=1):
    script_of = scripts()
    words = corpus(script_of)
    total, wrong, broken = collections.Counter(), collections.Counter(), collections.Counter()
    fonts = 0
    for name in paths:
        for index, d, t in tables(name):
            path = name
            rnd = random.Random('%s %d %d' % (path, index, seed))
            if CUT:
                if not set(CUT) & set(t) or len(d) > 30_000_000:
                    continue
                path, d, t = without(path, index, d, t, CUT)
            have = characters(d, t)
            by = collections.defaultdict(list)
            for c in have:
                s = script_of.get(c)
                if s and s not in ('Zyyy', 'Zinh'):
                    by[s].append(c)
            _, langs, feats = tags(d, t)
            axes = rnd.choice(places(d, t, rnd)) if 'fvar' in t and rnd.random() < .7 else '-'
            commands, kinds = ['F %d %s %s' % (index, axes, path)], []
            # Fonts with Apple's tables are told apart
            apple = '+' if 'morx' in t or 'kerx' in t or 'mort' in t else ''
            for s, chars in sorted(by.items()):
                if only and s not in only or len(chars) < 3:
                    continue
                chars.sort()
                good = [w for w in words.get(s, []) if len(set(map(ord, w)) - have) == 0]
                halants = [c for c in chars if unicodedata.combining(chr(c)) == 9]
                extra = [c for c in JOINERS if c in have or c in (0x200C, 0x200D, 0x34F, 0xFE0F)]
                for k in range(each):
                    if good and k % 3:
                        text = [ord(c) for c in rnd.choice(good)]
                        if k % 6 == 1:
                            text += [32] + [ord(c) for c in rnd.choice(good)]
                    elif halants and rnd.random() < .5:
                        text = syllables(rnd, chars, halants)
                    else:
                        some = [rnd.choice(chars) for _ in range(rnd.randint(1, 5))]
                        near = chars[max(0, chars.index(some[0]) - 20):][:40]
                        text = [rnd.choice(rnd.choice((some, near, extra, chars))) for _ in range(rnd.randint(1, 14))]
                    lang = rnd.choice(LANGUAGES.get(s, ['-'])) if rnd.random() < .5 else '-'
                    if langs and rnd.random() < .1:
                        lang = 'x-hbot-' + rnd.choice(langs).encode('latin-1').hex()
                    level = rnd.choice((0, 0, 0, 1, 2, 3))
                    flags = rnd.choice((0, 0, 3, 64, 64, 128, 4, 8, 16))
                    way = rnd.choice('------lrtb')
                    f = []
                    while feats and rnd.random() < .35:
                        x = rnd.choice(feats)
                        f.append(rnd.choice((x, x, '-' + x, x + '=2', '%s[%d:%d]' % (x, rnd.randint(0, 5), rnd.randint(3, 12)))))
                    line = 'S %d %d %s %s %s %s|%s' % (flags, level, s if rnd.random() < .5 else '-', lang, way, ','.join(f) or '-',
                                                       ' '.join('%X' % c for c in text))
                    if rnd.random() < .15:
                        line += '|%s|%s' % tuple(' '.join('%X' % rnd.choice(chars) for _ in range(rnd.randint(0, 3))) for _ in 'ab')
                    commands.append(line)
                    kinds.append(s + apple)
            if not kinds:
                if CUT:
                    os.remove(path)
                continue
            fonts += 1
            ours, theirs = run('shape', commands), run('oracle', commands)
            if CUT and ours == theirs:
                os.remove(path)
            shown = 0
            for i, (kind, want) in enumerate(zip(kinds, theirs)):
                total[kind] += 1
                got = ours[i] if i < len(ours) else 'nothing'
                if got != want:
                    wrong[kind] += 1
                    broken[path, index] += 1
                    if shown < SHOW:
                        shown += 1
                        print('    F %d - %s\n   %s\n      want %s\n      got  %s' % (index, path, commands[i + 1][:300], want[:600], got[:600]))
    print('%d fonts; + marks fonts with tables for AAT' % fonts)
    for kind, n in sorted(total.items(), key=lambda x: (x[0][4:], -x[1])):
        print('  %-6s %7d cases, %6d differ  %5.1f%%' % (kind, n, wrong[kind], 100 - 100 * wrong[kind] / n))
    print('  all    %7d cases, %6d differ' % (sum(total.values()), sum(wrong.values())))
    for (path, index), n in broken.most_common(WORST):
        print('  %5d %s %d' % (n, path, index))


def places(d, t, rnd):
    """A few places on the axes of a variable font, as the drivers take them."""
    if 'fvar' not in t:
        return ['-']
    o = t['fvar'][0]
    first, _, n, size = struct.unpack('>4H', d[o + 4:o + 12])
    axes = [struct.unpack('>4s3i', d[o + first + i * size:][:16]) for i in range(n)]
    out = ['-']
    for _ in range(3):
        out.append(','.join('%s=%.1f' % (a.decode('latin-1'), rnd.choice((lo, hi, rnd.uniform(lo, hi))) / 65536) for a, lo, _, hi in axes))
    return out


def glyph_tests(paths):
    """Compares single glyphs; the lines of the drivers have the same form.

    After the name comes the glyph found by that name. If a font gives several glyphs the same name, HarfBuzz
    takes the one that its sorting happens to leave in the middle and we take the first; these are counted apart."""
    lines = fonts = bad = twice = 0
    for path in paths:
        for index, d, t in tables(path):
            rnd = random.Random(path)
            n = struct.unpack('>H', d[t['maxp'][0] + 4:][:2])[0] if 'maxp' in t else 1
            for place in places(d, t, rnd):
                commands = ['F %d %s %s' % (index, place, path), 'O %d' % (n // 700 + 1), 'M', 'T']
                ours, theirs = run('shape', commands), run('oracle', commands)
                fonts += 1
                lines += len(theirs)
                wrong = [(a, b) for a, b in zip(ours + ['nothing'] * (len(theirs) - len(ours)), theirs) if a != b]
                other = [(a, b) for a, b in wrong if re.sub(r'(?<= n)(\S+)=\d+', r'\1', a) != re.sub(r'(?<= n)(\S+)=\d+', r'\1', b)]
                twice += len(wrong) - len(other)
                wrong = other
                bad += len(wrong)
                if wrong:
                    print('%5d of %d differ: %s %d %s' % (len(wrong), len(theirs), path, index, place))
                for a, b in wrong[:SHOW]:
                    print('      want %s\n      got  %s' % (b[:500], a[:500]))
    print('%d fonts and places on axes, %d lines, %d differ; %d names of several glyphs find another one' % (fonts, lines, bad, twice))


SHOW = int(os.environ.get('SHOW', 0))
CUT = os.environ.get('CUT', '').split()
WORST = int(os.environ.get('WORST', 15))

if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'text'
    if what == 'text':
        text_tests()
    elif what == 'shape':
        only = os.environ.get('SCRIPTS')
        shape_tests(sys.argv[2:] or all_fonts(), only and only.split(), int(os.environ.get('EACH', 60)), int(os.environ.get('SEED', 1)))
    elif what == 'glyphs':
        glyph_tests(sys.argv[2:] or all_fonts())
    else:
        sys.exit(__doc__)
