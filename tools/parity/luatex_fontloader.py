#!/usr/bin/env python3
"""fontloader in LuaTeX against the release.

`python3 tools/parity/luatex_fontloader.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--step N] [--mac] [--damaged N] [--random N] [--seed N]`
`tree-`: every 20th font of the tree (`--step`), as a table, field by field and with info. `mac-`: the fonts of macOS too.
`made-`: files that luatex_fontfiles.py makes. `damaged-`: damaged Type 1 fonts. `errors-`: wrong arguments and fields that aren't there.
`features-`: the feature files in luatex-fontloader applied to several fonts. `random-`: made-up feature files.
Cases in which the release ends by a signal are counted and left out, and so are those in which it only shows memory that it never wrote or had freed.
Other seeds of `--damaged` also find glyphs of which the release makes the outline from unwritten places of its stack without a word.
Each run may use 4 GB: a damaged font can lead either program into endless tables.
"""
import argparse, collections, glob, os, random, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
import fonts, luatex, luatex_fontfiles

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, 'luatex-fontloader')
LIMITED = [os.path.join(luatex.ROOT, 'tools/limited'), '-m', '4', '-f', '1', '-o', '900']
ODD = re.compile(rb'(?<!\\)(?:\\\\)*\\\d|[\x00-\x08]')
INCLUDED = {'inc/a.fea': '@X=[b];\ninclude(sub/b.fea)\n\n@Y=[c];', 'inc/a2.fea': '@X=[b];\ninclude(sub/b2.fea)\n\n@Y=[c];', 'inc/rules.fea': 'sub @Y by @Z;\n', 'inc/str.fea': '3 1 0x409\n',
            'inc/sub/b.fea': '# b\n@Z=[d]; $\n', 'inc/sub/b2.fea': '# b\n@Z=[d];\n', 'loop.fea': 'include(loop.fea);\n'}
BASES = ('opentype/public/lm/lmroman10-regular.otf', 'type1/public/amsfonts/cm/cmr10.pfb', 'type1/urw/times/utmr8a.pfb', 'truetype/public/marvosym/marvosym.ttf', 'truetype/public/dejavu/DejaVuSans.ttf')


class Features:
    """Made-up feature files. With `bad`, words are lost, repeated or put in."""
    GLYPHS = 'a b c d e f A B C D V W T o x y z one two three f_i f_l acute grave dieresis zork uni0062 alpha uni0391 aacute'.split()
    MARKS = ['[acute grave]', '[dieresis]', 'acute', '[grave acute]', '@M']

    def __init__(self, seed):
        self.r = random.Random(seed)
        self.classes = []

    def some(self, choices):
        return self.r.choice(choices)

    def words(self, least, most, word):
        return ' '.join(word() for _ in range(self.r.randint(least, most)))

    def glyph(self):
        return self.some(self.GLYPHS)

    def glyph_class(self):
        if self.classes and self.r.random() < .35:
            return self.some(self.classes)
        return '[%s]' % self.words(1, 4, lambda: self.some([self.glyph(), self.glyph(), self.glyph(), 'a-d', 'A-D', self.some(self.classes or ['a'])]))

    def glyphs(self):
        return self.glyph() if self.r.random() < .6 else self.glyph_class()

    def number(self):
        return str(self.r.randint(-200, 200))

    def amount(self):
        n = self.number
        return self.some([n(), '<%s>' % n(), '<%s %s %s %s>' % (n(), n(), n(), n()), '<0 0 %s 0>' % n(), '<0 0 0 %s>' % n(), '<0 0 0 0>'])

    def anchor(self):
        return '<anchor %s %s%s>' % (self.number(), self.number(), self.some(['', '', ' 7']))

    def substitution(self):
        g, c = self.glyph, self.glyph_class
        return self.some([lambda: 'sub %s by %s;' % (g(), g()), lambda: 'sub %s by %s;' % (c(), g()), lambda: 'sub [a b c] by [%s %s %s];' % (g(), g(), g()), lambda: 'sub %s by %s %s;' % (g(), g(), g()),
                          lambda: 'sub %s from %s;' % (g(), c()), lambda: 'sub %s by %s;' % (self.words(2, 3, self.glyphs), g()), lambda: self.context('sub')])()

    def context(self, verb):
        if self.r.random() < .2:
            rule = lambda: self.words(1, 3, lambda: self.glyphs() + self.some(['', "'"]))
            return 'ignore %s %s;' % (verb, ', '.join(rule() for _ in range(self.r.randint(1, 2))))
        g, v = self.glyphs, self.amount
        if verb == 'pos':
            middle, end = self.some([lambda: "%s' %s" % (g(), v()), lambda: "%s' %s %s' %s" % (g(), v(), g(), self.some(['', v()])), lambda: '%s\' %s %s" %s' % (g(), v(), g(), v()), lambda: "%s' <lookup PL>" % g()])(), ''
        else:
            middle, end = self.some([lambda: ("%s'" % g(), ' by ' + self.glyph()), lambda: ("%s' %s'" % (g(), g()), ' by ' + self.glyph()), lambda: ('%s\' %s"' % (g(), g()), ' by <lookup SL> <lookup SL>'),
                                     lambda: ("%s' %s %s'" % (g(), g(), g()), ' by %s <lookup SL>' % self.glyph())])()
        return '%s %s %s %s%s;' % (verb, self.words(0, 2, g), middle, self.words(0, 2, g), end)

    def pair(self):
        g, v = self.glyphs, self.amount
        return self.some(['pos ', 'pos ', 'enum pos ']) + self.some([lambda: '%s %s %s;' % (g(), g(), v()), lambda: '%s %s %s;' % (g(), v(), g()), lambda: '%s %s %s %s;' % (g(), v(), g(), v())])()

    def mark(self):
        a, m = self.anchor, self.some(self.MARKS)
        return self.some([lambda: 'mark %s %s;' % (m, a())] * 3 + [lambda: 'pos %s %s mark %s;' % (self.glyphs(), a(), m)] * 4
                         + [lambda: 'pos mark %s %s mark %s;' % (self.glyphs(), a(), m), lambda: 'pos f_i %s %s mark %s;' % (a(), a(), m)])()

    def rules(self, most):
        rule = self.some([self.substitution, self.pair, self.pair, lambda: 'pos %s %s;' % (self.glyphs(), self.amount()), self.mark, lambda: self.context('pos'), lambda: self.context('sub')])
        out = []
        for _ in range(self.r.randint(1, most)):
            what = self.r.random()
            if what < .1:
                out.append('subtable;')
            elif what < .2:
                out.append('lookupflag %s;' % self.some(['RightToLeft', 'IgnoreMarks, IgnoreLigatures', '5', '1', '0']))
            elif what < .25:
                out.append('@L%d=%s;' % (self.r.randint(0, 3), self.glyph_class()))
            else:
                out.append(rule())
        return out

    def file(self, bad=False):
        r, self.classes = self.r, []
        out = ['languagesystem %s %s;' % (self.some(['DFLT', 'latn', 'cyrl']), self.some(['dflt', 'TRK', 'DEU'])) for _ in range(r.randint(0, 3))] + ['@M=[acute grave dieresis];']
        for k in range(4):
            out.append('@L%d=%s;' % (k, self.glyph_class()))
            self.classes.append('@L%d' % k)
        out += ['lookup SL { sub a by b; } SL;', 'lookup PL { pos a 5; } PL;']
        lookups = ['SL', 'PL']
        for k in range(r.randint(0, 2)):
            out += ['lookup K%d {' % k] + self.rules(4) + ['} K%d;' % k]
            lookups.append('K%d' % k)
        for k in range(r.randint(1, 3)):
            tag = self.some(['liga', 'kern', 'mkmk', 'calt', 'test', 'vkrn', 'aalt'])
            out.append('feature %s {' % tag)
            for n in range(r.randint(1, 4)):
                what = r.random()
                if what < .2:
                    out.append('lookup %s;' % self.some(lookups))
                elif what < .35:
                    out.append(self.some(['script latn;', 'script cyrl;', 'language DEU;', 'language TRK exclude_dflt;', 'language dflt;', 'languagesystem grek dflt;']))
                elif what < .5:
                    out += ['lookup N%d%d {' % (k, n)] + self.rules(3) + ['} N%d%d;' % (k, n)]
                else:
                    out += self.rules(4)
            out.append('} %s;' % tag)
        if r.random() < .2:
            out.append('table GDEF { GlyphClassDef %s %s [acute] %s; LigatureCaret f_i %s; } GDEF;' % (self.glyph_class(), self.glyph_class(), self.glyph_class(), self.number()))
        if r.random() < .15:
            out.append('table hhea { Ascender %s; LineGap %s; } hhea;' % (self.number(), self.number()))
        text = '\n'.join(out) + '\n'
        if bad:
            words = text.split(' ')
            for _ in range(r.randint(1, 2)):
                at, what = r.randrange(len(words)), r.random()
                if what < .4:
                    del words[at]
                elif what < .7:
                    words[at] = self.some(words)
                else:
                    words.insert(at, self.some([';', '{', '}', '<', '>', '[', ']', '@L1', '5', 'lookup', 'mark', 'NULL', "'", '=', 'by', '-']))
            text = ' '.join(words)
        return text


def split(name):
    with open(os.path.join(SCRIPTS, name), encoding='utf-8') as f:
        return re.split(r'\n\*\*\*.*\n', f.read())


def cases(o):
    """(name, mode, a font of the system or None, {file: contents}): made fonts are the first file."""
    three = lambda name, path, files: ((name + '-' + mode, mode, path, files) for mode in ('table', 'index', 'info'))
    tree = sorted(p for kind in ('opentype/**/*.otf', 'truetype/**/*.tt[fc]', 'type1/**/*.pfb') for p in glob.glob(os.path.join(fonts.DIST, kind), recursive=True))
    for path in tree[::o.step]:
        yield from three('tree-' + os.path.basename(path), path, {})
    if o.mac:
        for path in sorted(p for kind in ('*.[to]t[fc]', '*.dfont', 'Supplemental/*.[to]t[fc]', 'Supplemental/*.dfont') for p in glob.glob('/System/Library/Fonts/' + kind)):
            if 'DecoTypeNastaleeqUrdu' not in path:         # both programs write down 1.4 thousand million pairs of it
                yield from three('mac-' + os.path.basename(path), path, {})
    cid = luatex_fontfiles.cid_keyed()
    for name, data in {**luatex_fontfiles.compact(8), **cid, **luatex_fontfiles.blended(), **luatex_fontfiles.wrapped(), **luatex_fontfiles.mac(), **luatex_fontfiles.own()}.items():
        yield from three('made-' + name, None, {name: data})
    for name, data in luatex_fontfiles.damaged(o.damaged, o.seed).items():
        yield 'damaged-%s' % name, 'damaged', None, {name: data}
    bases = [os.path.join(fonts.DIST, b) for b in BASES]
    bases = [b for b in bases if os.path.exists(b)]
    for path in bases:
        yield 'errors-' + os.path.basename(path), 'errors', path, {}
        for i, text in enumerate(split('features.txt')):
            yield 'features-%s-%d' % (os.path.basename(path), i), 'features', path, {'x.fea': text + '\n', **INCLUDED}
    for i, text in enumerate(split('cid-features.txt')):
        yield 'features-one.cid-%d' % i, 'features', None, {'one.cid': cid['one.cid'], 'x.fea': text + '\n'}
    made = Features(o.seed)
    for i in range(o.random):
        path = bases[i % len(bases)]
        yield 'random-%d-%s' % (i, os.path.basename(path)), 'features', path, {'x.fea': made.file(bad=i % 3 == 0)}


def run(bin_dir, mode, path, files):
    with tempfile.TemporaryDirectory() as d:
        for name, data in files.items():
            p = os.path.join(d, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                f.write(data.encode() if isinstance(data, str) else data)
        script = ['errors.lua'] if mode == 'errors' else ['tell.lua', mode]
        args = [os.path.join(SCRIPTS, script[0])] + script[1:] + [path or next(iter(files))] + (['x.fea'] if mode == 'features' else [])
        r = subprocess.run(LIMITED + ['timeout', '150'] + luatex.command(bin_dir, 'luatex') + ['--luaonly'] + args, cwd=d, env=dict(os.environ, **luatex.ENV), stdin=subprocess.DEVNULL, capture_output=True)
        # the last number of the font's own xuid is random, and a font without times has that of now
        out = re.sub(rb'"\[1021 \d+ \d+ \d+\]"', b'XUID', r.stdout)
        out = re.sub(rb'(creation|modification)time = (\d+)', lambda m: m[0] if int(m[2]) < start else m[1] + b'time = NOW', out)
        return r.returncode, out + r.stderr[-2000:].replace(bin_dir.encode(), b'BIN')


def odd_line(line):
    """Whether a line has bytes that no name has: control characters, which Lua writes as numbers, or bytes that are no UTF-8."""
    try:
        line.decode()
    except UnicodeDecodeError:
        return True
    return ODD.search(line) is not None


def unwritten(want, got):
    """Whether the release has only odd lines where the other has something proper."""
    if b'free a feat_item' in want[:4000]:
        return True
    w, g = ([l.strip() for l in t.split(b'\n')] for t in (want, got))
    odd = [l for l in w if odd_line(l)]
    mine = set(g)
    if all(l in mine for l in odd):
        return False
    plain, whole = collections.Counter(l for l in w if not odd_line(l)), collections.Counter(g)
    return not plain - whole and sum((whole - plain).values()) <= 2 * len(odd)


def main():
    global start
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--bin', default='new')
    ap.add_argument('-j', type=int, default=8)
    ap.add_argument('--step', type=int, default=20)
    ap.add_argument('--mac', action='store_true')
    ap.add_argument('--damaged', type=int, default=60)
    ap.add_argument('--random', type=int, default=100)
    ap.add_argument('--seed', type=int, default=1)
    luatex.engine_option(ap)
    o = ap.parse_args()
    luatex.use_engine(o.engine)
    start = int(time.time()) - 5
    mine, release = os.path.join(luatex.BIN, o.bin), luatex.RELEASE
    todo = [c for c in cases(o) if o.k in c[0]]
    count = collections.Counter()
    with ThreadPoolExecutor(o.j) as pool:
        for (name, *_), want, got in pool.map(lambda c: (c, run(release, *c[1:]), run(mine, *c[1:])), todo):
            if want == got:
                count['same'] += 1
            elif want[0] in (133, 134, 138, 139) and got[0] == 0:
                count['release crashed'] += 1
            elif want[0] == got[0] == 0 and unwritten(want[1], got[1]):
                count['release showed unwritten memory'] += 1
            else:
                count['DIFFERENT'] += 1
                print('DIFF %s (%s, %s)' % (name, want[0], got[0]))
                w, g = want[1].split(b'\n'), got[1].split(b'\n')
                at = next((i for i, (x, y) in enumerate(zip(w, g)) if x != y), min(len(w), len(g)))
                for lines, mark in ((w, '<'), (g, '>')):
                    for l in lines[max(0, at - 2):at + (40 if o.v else 4)]:
                        print('   %s %s' % (mark, l[:300 if o.v else 160].decode('latin-1')))
    print('%d cases: %s' % (len(todo), ', '.join('%d %s' % (n, k) for k, n in count.most_common())))
    sys.exit(count['DIFFERENT'] > 0)


if __name__ == '__main__':
    main()
