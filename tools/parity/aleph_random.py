"""Random documents for Aleph, with metric files of both levels and translation processes of their own.

    document(seed) gives a document for plain.fmt and the other files it needs, by name.
"""
import os
import random
import struct
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('TEXLIVE_BLOOD', os.path.dirname(os.path.dirname(HERE)))
OTP2OCP = os.path.join(ROOT, 'texlive-release/bin/new/otp2ocp')
DIRECTIONS = [p + s + t for p in 'TLBR' for s in 'TLBR' for t in 'TLBR' if 'TLBR'.index(p) % 2 != 'TLBR'.index(s) % 2]
# those that text is really set in
USUAL = ['TLT', 'TRT', 'RTT', 'LTL', 'RTR', 'BLB', 'TLB', 'LTT', 'BRB', 'LBL', 'RBR']


def fix(x):
    return int(x * (1 << 20)) & 0xFFFFFFFF


def ofm(r, level=0, codes=None, only_kerns=False):
    """A metric file: random sizes, kerns and recipes for `codes`, and unless `only_kerns` ligatures and larger characters."""
    codes = sorted(codes or set(range(33, 127)) | set(range(0x100, 0x100 + r.randrange(1, 80))) | ({0xFFFF} if r.random() < .1 else set()))
    bc, ec = codes[0], codes[-1]
    widths = [0] + [fix(r.uniform(.2, 1.1)) for _ in range(r.randrange(3, 30))]
    heights = [0] + [fix(r.uniform(0, .9)) for _ in range(r.randrange(1, 12))]
    depths = [0] + [fix(r.uniform(-.1, .4)) for _ in range(r.randrange(1, 8))]
    italics = [0] + [fix(r.uniform(0, .2)) for _ in range(r.randrange(1, 8))]
    kerns = [fix(r.uniform(-.2, .3)) for _ in range(r.randrange(1, 9))]
    exts = [[r.choice([0, r.choice(codes)]) for _ in range(3)] + [r.choice(codes)] for _ in range(r.randrange(0, 4))]
    params = [fix(r.choice([0, .1]))] + [fix(r.uniform(.05, 1)) for _ in range(r.choice([3, 6, 6, 21, 21, 12]))]
    tables = None
    attrs = 0
    if level == 1:
        attrs = r.randrange(0, 4)
        kinds = [r.randrange(0, 3) for _ in range(6)]
        rows = [[r.randrange(1, 4) for _ in range(k)] for k in kinds]
        # the numbers of words: a rule takes three, glue four
        size = [1, 1, 1, 3, 4, 1]
        tables = [(kinds[k], rows[k], [r.randrange(0, 1 << 18) for _ in range(sum(rows[k]) * size[k])]) for k in range(6)]
    # programs of steps; each ends with a stop
    steps, labels = [], []
    if r.random() < .2:
        steps.append([255, r.choice(codes), 0, 0])
    for _ in range(r.randrange(0, 12)):
        labels.append(len(steps))
        n = r.randrange(1, 6)
        for i in range(n):
            skip = 128 if i == n - 1 else 0 if r.random() < .9 else min(1, n - 2 - i)
            if r.random() < .55 or only_kerns:
                steps.append([skip, r.choice(codes), 128, r.randrange(len(kerns))])
            else:
                steps.append([skip, r.choice(codes), r.choice([0, 1, 2, 3, 5, 6, 7, 11]), r.choice(codes)])
            if level == 1 and r.random() < .2:
                steps[-1] = [skip | 256, r.randrange(0, 50), r.choice([17, 18, 19, 20]), 0]
    if steps and r.random() < .15:
        steps.append([255, 0, 0, r.choice(labels) if labels else 0])
    info = {}
    for i, c in enumerate(codes):
        tag, rest = 0, 0
        x = r.random()
        if x < .4 and labels:
            tag, rest = 1, r.choice(labels)
        elif x < .55 and i + 1 < len(codes) and not only_kerns:
            tag, rest = 2, codes[r.randrange(i + 1, min(len(codes), i + 5))]
        elif x < .6 and exts:
            tag, rest = 3, r.randrange(len(exts))
        info[c] = (r.randrange(1, len(widths)), r.randrange(len(heights)) << 8 | r.randrange(len(depths)), r.randrange(len(italics)) << 8 | tag, rest)
    body = b''
    c = bc
    words = 0
    while c <= ec:
        q = info.get(c, (0, 0, 0, 0))
        body += struct.pack('>4H', *q)
        if level == 1:
            repeat = 0
            while c + repeat + 1 <= ec and info.get(c + repeat + 1, (0, 0, 0, 0)) == q and q[2] & 3 == 0 and repeat < 60000:
                repeat += 1
            if q[2] & 3 == 0 and q[0] and r.random() < .1:
                more = r.randrange(0, 4)
                repeat = max(repeat, min(more, ec - c))
            body += struct.pack('>%dH' % (attrs + 1), repeat, *[r.randrange(0, 4) for _ in range(attrs)])
            body += b'\0' * ((12 + 2 * attrs) // 4 * 4 - (10 + 2 * attrs))
            c += repeat
        c += 1
    words = len(body) // 4
    lh = r.choice([2, 2, 12, 18])
    header = struct.pack('>II', r.randrange(1 << 32), 10 << 20) + bytes(4 * (lh - 2))
    rest = b''.join(struct.pack('>I', x) for t in (widths, heights, depths, italics) for x in t)
    rest += b''.join(struct.pack('>4H', *s) for s in steps) + b''.join(struct.pack('>I', x) for x in kerns)
    rest += b''.join(struct.pack('>4H', *s) for s in exts) + b''.join(struct.pack('>I', x) for x in params)
    counts = [len(widths), len(heights), len(depths), len(italics), len(steps), len(kerns), len(exts), len(params)]
    if level == 1:
        numbers = [x for n, _, w in tables for x in (n, len(w))]
        middle = b''.join(struct.pack('>I', x) for _, row, _ in tables for x in row) + b''.join(struct.pack('>I', x) for _, _, w in tables for x in w)
        head = [0, words, attrs] + numbers
        head[0] = 29 + lh + len(middle) // 4
    else:
        head, middle = [], b''
    lf = 14 + len(head) + lh + len(middle) // 4 + words + len(rest) // 4
    out = struct.pack('>HH', 0, level) + struct.pack('>4I', lf, lh, bc, ec) + struct.pack('>8I', *counts) + struct.pack('>I', r.randrange(0, 4))
    return out + b''.join(struct.pack('>I', x) for x in head) + header + middle + body + rest


def otp(r, narrow=False):
    """The source of a translation process that comes to an end, whatever it reads."""
    states = ['s%d' % i for i in range(r.choice([0, 0, 1, 2, 3]))]
    tables = {'t%d' % i: [r.choice([r.randrange(33, 127), r.randrange(0x100, 0x140), r.randrange(97, 123)]) for _ in range(26)] for i in range(r.randrange(0, 3))}
    out = ''
    if narrow:
        out += 'input: 1;\noutput: 1;\n'
        tables = {k: [x & 127 for x in v] for k, v in tables.items()}
    if tables:
        out += 'tables:\n' + ''.join('%s[%d] = { %s };\n' % (k, len(v), ', '.join(map(str, v))) for k, v in tables.items())
    if states:
        out += 'states: %s;\n' % ', '.join(states)
    out += 'aliases:\nLOW = (`a\'-`z\');\nVOWEL = (`a\' | `e\' | `i\' | `o\' | `u\');\n'

    def single(depth=0):
        x = r.random()
        if x < .3:
            return "`%s'" % r.choice('abcdefghijklmnopqrstuvwxyz')
        if x < .5:
            a = r.randrange(97, 118)
            return "`%s'-`%s'" % (chr(a), chr(a + r.randrange(1, 5)))
        if x < .6:
            return '.'
        if x < .75:
            return r.choice(['{LOW}', '{VOWEL}'])
        if x < .85 and depth < 2:
            return '^(' + ' | '.join(single(depth + 1) for _ in range(r.randrange(1, 3))) + ')'
        if depth < 2:
            return '(' + ' | '.join(single(depth + 1) for _ in range(r.randrange(1, 4))) + ')'
        return "`x'"

    def value(n, depth=0):
        x = r.random()
        if x < .4:
            return '\\%d' % r.randrange(1, n + 1)
        if x < .5:
            return '\\$'
        if x < .7 or depth > 1:
            return str(r.randrange(1, 90))
        if x < .8 and tables and depth == 0:
            return '(%s[(%s) mod: 26])' % (r.choice(sorted(tables)), value(n, depth + 2) + ' + 7')
        return '(%s %s %s)' % (value(n, depth + 1), r.choice(['+', '-', '*', 'div:', 'mod:']), str(r.randrange(1, 40)))

    out += 'expressions:\n'
    for _ in range(r.randrange(1, 9)):
        n = r.choice([1, 1, 1, 2, 2, 3])
        left = [single() for _ in range(n)]
        if r.random() < .25:
            k = r.randrange(n)
            left[k] += r.choice(['<1,3>', '<2>', '<1,>', '<2,4>', '<0,2>' if n > 1 else '<1,2>'])
        rule = ('beg: ' if r.random() < .08 else '') + ' '.join(left) + (' end:' if r.random() < .08 else '')
        right = []
        for _ in range(r.choice([0, 1, 1, 2, 2, 3])):
            right.append(r.choice([
                lambda: '\\%d' % r.randrange(1, n + 1), lambda: '\\$', lambda: '"%s"' % r.choice(['AB', 'x', 'Zz']), lambda: '\\*',
                lambda: '\\(*+%d)' % r.randrange(0, 2), lambda: '\\(*-%d)' % r.randrange(0, 2), lambda: str(r.randrange(65, 91)),
                lambda: '\\($-%d)' % r.randrange(0, n), lambda: '#(%s)' % value(n) if r.random() < .9 else '#%s' % '\\1',
                lambda: '@"%X' % (r.randrange(0x100, 0x140) if not narrow else 0x41)])())
        # what is pushed back is shorter than what was read, so that this ends
        back = ''
        if n > 1 and r.random() < .3:
            back = ' <= ' + r.choice(['\\1', '\\$', "`q'", '\\(*-%d)' % (n - 1) if '<' not in rule else '\\1'])
        state = ''
        before = ''
        if states:
            before = '<%s> ' % r.choice(states) if r.random() < .5 else ''
            state = r.choice(['', '', ' <%s>' % r.choice(states), ' <push: %s>' % r.choice(states), ' <pop:>'])
        out += before + rule + ' => ' + ' '.join(right) + back + state + ';\n'
    if r.random() < .5:
        out += '. => \\1;\n'
    return out


def compiled(source):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, 'p.otp'), 'w') as f:
            f.write(source)
        p = subprocess.run([OTP2OCP, 'p.otp', 'p.ocp'], cwd=d, capture_output=True)
        try:
            with open(os.path.join(d, 'p.ocp'), 'rb') as f:
                return None if p.returncode or p.stderr else f.read()
        except FileNotFoundError:
            return None


class Writer:
    def __init__(self, r, fonts, ocps, lists, math_fonts):
        self.r, self.fonts, self.ocps, self.lists, self.math_fonts = r, fonts, ocps, lists, math_fonts
        self.kinds = r.sample(['dir', 'math', 'ocp', 'local', 'align', 'odd', 'table', 'ghost'], r.randrange(1, 6))

    def has(self, kind, p):
        return kind in self.kinds and self.r.random() < p

    def dimen(self, top=60):
        r = self.r
        return r.choice(['%dpt' % r.randrange(0, top), '-%dpt' % r.randrange(0, 9), '%.3fem' % r.uniform(0, 4), '%.2fmm' % r.uniform(0, 9), '0pt'])

    def glue(self):
        r = self.r
        g = self.dimen(20)
        if r.random() < .5:
            g += ' plus ' + r.choice(['1fi', '1fil', '2fill', '1filll', '3pt', '-1fil', '.5fi', '1em'])
        if r.random() < .4:
            g += ' minus ' + r.choice(['1fi', '1fil', '2pt', '1fill', '1pt'])
        return g + ' '

    def direction(self):
        return self.r.choice(DIRECTIONS if self.r.random() < .3 else USUAL if self.r.random() < .6 else ['TLT', 'TRT', 'RTT'])

    def word(self):
        r = self.r
        w = ''.join(r.choice('abcdefghijklmnopqrstuvwxyzfileAVT-') for _ in range(r.randrange(1, 11)))
        if r.random() < .15:
            w += r.choice([',', '.', '!', "''", '--', 'ffi'])
        if r.random() < .12:
            c = r.randrange(0x100, 0x150)
            w += r.choice(['^^^^%04x' % c, '\\char%d ' % c, '\\char"%X ' % r.choice([c, 65, 200, 0xFFFE])])
        return w

    def words(self, n):
        return ' '.join(self.word() if self.r.random() < .8 else self.horizontal(1) for _ in range(n))

    def box(self, depth):
        r = self.r
        spec = (' dir ' + self.direction() + ' ' if self.has('dir', .5) else '') + (r.choice([' to ', ' spread ']) + self.dimen() + ' ' if r.random() < .4 else '')
        x = r.random()
        if x < .55 or depth > 3:
            return '\\hbox' + spec + '{' + self.words(r.randrange(0, 6)) + '}'
        return r.choice(['\\vbox', '\\vtop']) + spec + '{\\hsize%dpt ' % r.randrange(20, 300) + self.vertical(depth + 1, r.randrange(1, 4)) + '}'

    def rule(self, k):
        return k + ''.join(' %s%s' % (a, self.dimen(30)) for a in ('width', 'height', 'depth') if self.r.random() < .4) + (' dir ' + self.direction() if self.has('dir', .3) else '') + ' '

    def horizontal(self, depth):
        r = self.r
        choices = [
            (3, lambda: '\\%s ' % r.choice(self.fonts)), (3, lambda: '{' + self.words(r.randrange(1, 9 // depth + 1)) + '}'),
            (1, lambda: '\\kern' + self.dimen(10) + ' '), (1, lambda: '\\hskip' + self.glue()), (1, lambda: '\\penalty%d ' % r.choice([0, 50, -50, -10000, 10000])),
            (2, lambda: self.box(depth)), (1, lambda: self.rule('\\vrule')), (1, lambda: '\\discretionary{%s}{%s}{%s}' % (self.word(), self.word(), self.word())),
            (1, lambda: r.choice(['\\raise', '\\lower']) + self.dimen(9) + self.box(depth + 1)), (1, lambda: "\\'e\\accent%d " % r.choice([19, 0x101]) + r.choice(['a', '{b}', '\\%s a' % r.choice(self.fonts)])),
            (1, lambda: r.choice(['\\leaders', '\\cleaders', '\\xleaders']) + r.choice([self.box(depth + 1), self.rule('\\vrule')]) + '\\hskip' + self.glue()),
            (1, lambda: '\\vadjust{' + self.vertical(4, 1) + '}'), (1, lambda: '\\/'), (1, lambda: '\\noboundary '), (1, lambda: '\\hfil\\break '), (1, lambda: '\\insert%d{%s}' % (r.choice([254, 100, 200]), self.vertical(4, 1))),
            (1, lambda: '\\mark{%s}' % r.randrange(100)), (1, lambda: '\\un%s%d ' % (r.choice(['hbox', 'hcopy']), r.randrange(1, 9))), (1, lambda: '\\copy%d ' % r.randrange(1, 9)),
            (1, lambda: '\\lastbox'), (1, lambda: r.choice(['\\unskip ', '\\unkern ', '\\unpenalty '])),
            (1, lambda: self.assignment()),
        ]
        if 'dir' in self.kinds:
            choices += [(5, lambda: '\\textdir ' + self.direction() + ' '), (4, lambda: '{\\textdir ' + self.direction() + ' ' + self.words(r.randrange(1, 9 // depth + 1)) + '}'),
                        (1, lambda: '\\boxdir%d=%s \\copy1 ' % (r.randrange(1, 9), self.direction()))]
        if 'math' in self.kinds:
            choices += [(5, lambda: '$' + self.formula(depth) + '$')]
            if depth == 1:
                choices += [(1, lambda: '$$' + self.formula(1) + r.choice(['', '\\eqno(1)', '\\leqno ' + self.formula(2)]) + '$$ ')]
        if 'ocp' in self.kinds and self.lists:
            choices += [(5, lambda: '{\\pushocplist\\%s ' % r.choice(self.lists) + self.words(r.randrange(1, 9)) + '}'), (1, lambda: '\\pushocplist\\%s ' % r.choice(self.lists)),
                        (2, lambda: '\\popocplist '), (1, lambda: '\\clearocplists '), (1, lambda: '\\ocptracelevel=%d ' % r.randrange(0, 3))]
        if 'local' in self.kinds:
            choices += [(4, lambda: '\\local%sbox{%s}' % (r.choice(['left', 'right']), self.words(r.randrange(0, 2)))), (1, lambda: '\\localinterlinepenalty%d ' % r.randrange(9))]
        if 'ghost' in self.kinds:
            choices += [(4, lambda: r.choice(['\\leftghost ', '\\rightghost ']) + r.choice(['a', '\\char%d ' % r.randrange(256, 300), 'V', 'f']) + self.word())]
        return self.pick(choices)

    def pick(self, choices):
        return self.r.choices([f for _, f in choices], [w for w, _ in choices])[0]()

    def atom(self, depth):
        r = self.r
        return self.pick([
            (6, lambda: r.choice(['x', 'y', 'a', '1', '+', '=', '(', ')', ',', '/', '\\alpha ', '\\sum ', '\\int ', '\\cdot ', '\\to '])),
            (1, lambda: '\\omathchar"%d%02X%04X ' % (r.randrange(0, 8), r.choice([0, 1, 2, 3, 16, 17]), r.randrange(0x41, 0x7A))),
            (1, lambda: '\\mathchar"%04X ' % r.randrange(0, 0x7FFF)),
            (2, lambda: '{' + self.formula(depth + 1) + '}'), (2, lambda: '\\sqrt{' + self.formula(depth + 1) + '}'),
            (2, lambda: r.choice(['\\over', '\\atop', '\\above2pt', '\\atopwithdelims()']).join(['{' + self.atom(depth + 1), self.atom(depth + 1) + '}'])),
            (2, lambda: r.choice(['\\left(', '\\left\\{', '\\left.', '\\left\\odelimiter"0020066030007A ']) + self.formula(depth + 1) + r.choice(['\\right)', '\\right.', '\\right\\rangle '])),
            (1, lambda: r.choice(['\\overline', '\\underline', '\\hat', '\\widetilde', '\\omathaccent"7000013 ']) + '{' + self.formula(depth + 1) + '}'),
            (1, lambda: '\\hbox{' + self.words(2) + '}'), (1, lambda: '\\vcenter{\\hbox{a}\\hbox{b}}'), (1, lambda: '\\oradical"02%04X03%04X{x}' % (r.choice([0x70, 0x41]), r.choice([0x70, 0x42]))),
            (1, lambda: '\\mathchoice{a}{b}{c}{d}'), (1, lambda: r.choice(['\\displaystyle ', '\\scriptstyle ', '\\mkern3mu ', '\\mskip4mu plus 1mu', '\\kern2pt ', '\\nonscript\\,', '\\limits', '\\penalty3 '])),
            (1, lambda: '\\fam%d ' % r.randrange(0, 20)),
            (1 if 'dir' in self.kinds else 0, lambda: '{\\textdir ' + self.direction() + ' x}'),
        ])

    def formula(self, depth):
        r = self.r
        if depth > 4:
            return 'z'
        out = '\\mathdir ' + self.direction() + ' ' if self.has('dir', .3) else ''
        for _ in range(r.randrange(1, 5)):
            out += self.atom(depth)
            if r.random() < .3:
                out += '^{' + self.atom(depth + 1) + '}'
            if r.random() < .3:
                out += '_{' + self.atom(depth + 1) + '}'
        return out

    def assignment(self):
        r = self.r
        f = r.choice(self.fonts)
        n = r.choice([r.randrange(1, 9), r.randrange(1, 9), r.randrange(256, 65536)])
        out = [
            lambda: '\\setbox%d%s' % (n, self.box(2)), lambda: '\\count%d=%d ' % (n, r.randrange(-99, 9999)), lambda: '\\advance\\count%d by %d ' % (n, r.randrange(99)),
            lambda: '\\skip%d=%s\\dimen%d=\\skip%d ' % (n, self.glue(), n, n), lambda: '\\toks%d={%s}\\the\\toks%d ' % (n, self.word(), n), lambda: '\\ocpnumber' if r.random() < .02 else '\\number\\count%d ' % n,
            lambda: '\\setbox9\\hbox{\\ten%s x}\\the\\charwd%d \\charht%d \\chardp%d \\charit%d ' % (r.choice(['rm', 'it', 'bf']), *[r.choice([65, 102, 118]) for _ in range(4)]) if r.random() < .3 else '\\setbox9\\hbox{\\tenit x}\\dimen0=\\charwd %d \\the\\dimen0 ' % r.choice([65, 105, 122]),
            lambda: '\\lccode%d=%d \\uccode%d=%d ' % (r.choice([97, 0x101]), r.randrange(97, 0x110), 0x102, 0x105), lambda: '\\sfcode%d=%d ' % (r.choice([97, 101, 0x101]), r.randrange(0, 3000)),
            lambda: '\\fontdimen%d\\%s=%s ' % (r.randrange(1, 9), f, self.dimen(9)), lambda: '\\hyphenchar\\%s=%d ' % (f, r.choice([45, 45, -1, 0x101])), lambda: '\\skewchar\\%s=%d ' % (f, r.choice([127, 0x102])),
            lambda: '\\textfont%d=\\%s\\scriptfont%d=\\%s\\scriptscriptfont%d=\\%s ' % (n % 256, r.choice(self.math_fonts), n % 256, r.choice(self.math_fonts), n % 256, r.choice(self.math_fonts)), lambda: '\\hyphenation{%s-%s}' % (r.choice(['abc', 'de', 'fgh']), r.choice(['ijk', 'lm', 'nop'])),
            lambda: '\\omathcode%d="%X ' % (r.choice([120, 121, 0x101]), r.choice([0x1000041, 0x7020079, 0x8000000, 0x2110102])), lambda: '\\odelcode%d="%06X "%06X ' % (r.choice([40, 41, 47]), r.choice([0x000028, 0x020066]), r.choice([0, 0x030000, 0x020066])),
            lambda: '\\mathcode%d="%X ' % (r.choice([120, 97]), r.randrange(0x8001)), lambda: '\\immediate\\write-1{%s\\the\\omathcode%d \\the\\odelcode40 \\the\\mathcode65}' % (self.word().replace('\\char', '\\relax'), r.choice([65, 0x101, 43])),
            lambda: '\\write16{%s}' % self.word().replace('\\char', '\\relax'), lambda: '\\showlists ' if r.random() < .3 else '\\relax ', lambda: '\\ifdim\\wd%d>\\ht%d A\\else B\\fi ' % (n, n),
            lambda: '\\fontname\\%s ' % f, lambda: '\\iffontchar\\%s %d Y\\else N\\fi ' % (f, r.choice([65, 0x101, 0x3FF])), lambda: '\\the\\fontcharwd\\%s%d ' % (f, r.choice([65, 0x101])),
        ]
        if 'dir' in self.kinds:
            out += [lambda: '\\pardir ' + self.direction() + ' ', lambda: '\\mathdir ' + self.direction() + ' ', lambda: '\\ifnum1=1\\showthe\\textdir \\fi ', lambda: '\\message{\\the\\pardir\\the\\boxdir%d}' % n, lambda: '\\boxdir%d=%s ' % (n, self.direction())] * 2
        return r.choice(out)()

    def vertical(self, depth, n):
        r = self.r
        out = ''
        for _ in range(n):
            choices = [
                (8, lambda: ('\\noindent ' if r.random() < .3 else '') + self.words(r.randrange(3, 60 if depth == 1 else 12)) + '\\par\n'),
                (2, lambda: self.box(depth) + '\n'), (1, lambda: self.rule('\\hrule')), (1, lambda: '\\vskip' + self.glue()), (1, lambda: '\\kern' + self.dimen(20) + ' '),
                (1, lambda: '\\penalty%d ' % r.choice([0, 100, -100, -10000 if depth == 1 else 5])), (1, lambda: '\\moveright' + self.dimen(20) + self.box(depth + 1)), (1, lambda: '\\un%s%d ' % (r.choice(['vbox', 'vcopy']), r.randrange(1, 9))),
                (1, lambda: r.choice(['\\leaders', '\\cleaders', '\\xleaders']) + r.choice([self.box(depth + 1), self.rule('\\hrule')]) + '\\vskip' + self.glue()),
                (1, lambda: '{\\parshape 2 5pt %d pt 10pt %d pt ' % (r.randrange(50, 200), r.randrange(50, 200)) + self.words(9) + '\\par}\n'),
                (1, lambda: '{\\hangindent%s\\hangafter%d ' % (self.dimen(30), r.randrange(-3, 4)) + self.words(20) + '\\par}\n'),
                (1, lambda: '\\setbox%d\\vbox{%s}\\setbox%d\\vsplit%d to %dpt ' % (3, self.vertical(depth + 1, 2) if depth < 3 else 'abc', 4, 3, r.randrange(0, 60))),
                (4, lambda: self.assignment() + '\n'), (1, lambda: '\\insert%d{%s}' % (r.choice([254, 100]), self.word())), (1, lambda: '\\mark{%d}' % r.randrange(100)),
                (1, lambda: '{\\%s=%s ' % (r.choice(['leftskip', 'rightskip', 'parfillskip', 'baselineskip', 'lineskip', 'parskip', 'spaceskip', 'xspaceskip']), self.glue()) + self.words(20) + '\\par}\n'),
                (1, lambda: '{\\%s ' % r.choice(['lastlinefit=700', 'looseness=1', 'interlinepenalties 2 5 7', 'clubpenalties 1 500', 'pretolerance=-1', 'emergencystretch=9pt', 'uchyph=1', 'savingvdiscards=1', 'predisplaydirection=1']) + self.words(30) + '\\par}\n'),
                (1, lambda: '\\copy%d ' % r.randrange(1, 9)), (1, lambda: '\\showbox%d ' % r.randrange(1, 9)),
            ]
            if 'align' in self.kinds:
                spec = lambda: (' dir ' + self.direction() + ' ' if self.has('dir', .5) else '') + r.choice(['', ' to 200pt', ' spread 9pt'])
                choices += [(4, lambda: '\\halign' + spec() + '{#%s&\\hfil#%s\\cr %s&%s\\cr\\noalign{\\kern1pt\\hrule}\\multispan2 %s\\cr\\omit %s&%s\\cr}\n' % (self.glue_text(), self.glue_text(), self.words(2), self.words(3), self.words(3), self.word(), self.words(1))),
                            (2, lambda: '\\hbox%s{\\valign{\\vfil#\\vfil&#\\cr %s&%s\\cr\\noalign{\\vrule}%s\\cr}}\n' % (' dir ' + self.direction() if self.has('dir', .5) else '', self.word(), self.box(3), self.word()))]
            if 'dir' in self.kinds:
                choices += [(3, lambda: '{\\pardir ' + self.direction() + ' \\textdir ' + self.direction() + ' ' + self.words(r.randrange(5, 30)) + '\\par}\n'), (1, lambda: '\\pardir ' + self.direction() + ' ')]
            if 'odd' in self.kinds:
                choices += [(1, lambda: r.choice(['\\textdir Q', '\\boxdir 5 ', '\\char70000 ', '\\count65536=1 ', '\\localleftbox', '\\odelcode1=-1 "FFFFFFF ', '\\omathcode5="8000001 ', '\\ocp\\x=nofile ', '\\font\\q=cmr10 offset -3 ', '\\popocplist',
                                                  '\\addbeforeocplist 5 ', '\\ocplist\\Q=\\nullocplist ', '\\leftghost\\relax ', '\\vbox dir X{a}', '\\hbox dirTRT{b}', '^^^^fffe^^^^0100', '\\omathchar"9000000 ', '\\mathchar"8000 ', '\\left', '\\showthe\\Alephversion ',
                                                  '\\sfcode97=40000 ', '\\insert255{}', '\\marks300{a}', '\\pushocplist\\relax ', '\\ocptracelevel=-3 ', '\\charwd300=\\relax ', '\\showtokens{^^^^0100a}', '\\meaning^^^^0101 ', '\\numexpr1+2\\relax']) + '\n')]
            out += self.pick(choices)
        return out

    def glue_text(self):
        return self.r.choice(['', '\\hfil', '\\ ', '\\tabskip3pt plus1fil'])


def document(seed):
    r = random.Random(seed)
    files = {}
    head = '\\hsize=%dpt \\vsize=%dpt \\tolerance=%d \\hbadness=%d \\vbadness=10000 \\showboxbreadth=1000 \\showboxdepth=1000 \\hfuzz=%dpt\n' % (r.randrange(80, 500), r.randrange(80, 600), r.choice([200, 1000, 10000]), r.choice([1000, 10000]), r.choice([0, 1000]))
    fonts = ['tenrm', 'tenbf', 'tenit', 'teni']
    text_only = []
    for i in range(r.randrange(0, 4)):
        shift = r.choice([0, 0, 0, 256, 3])
        # Aleph forgets the offset in ligatures of hyphenated words and of formulas and in the numbers of larger
        # characters, and then looks for characters far from the tables of the font
        plain = shift != 0 and r.random() < .5
        files['wf%d.ofm' % i] = ofm(r, r.choice([0, 0, 1]), only_kerns=plain)
        fonts.append('wf' + 'abcd'[i])
        if shift and not plain:
            head += '\\lefthyphenmin=62 \\righthyphenmin=62 \n'
            text_only.append(fonts[-1])
        head += '\\font\\%s=wf%d%s%s%s\n' % (fonts[-1], i, r.choice(['', '', ' scaled 1200', ' at 7pt']), ' offset %d' % shift if shift else '', r.choice(['', '', '', ' naturaldir TRT', ' naturaldir RTT']))
    if len(fonts) > 4 and r.random() < .5:
        fonts = fonts[4:] + ['tenrm']
    ocps, lists = [], []
    if r.random() < .6:
        for i in range(r.randrange(1, 4)):
            source = otp(r)
            data = compiled(source)
            if data is None:
                continue
            files['wo%d.ocp' % i] = data
            files['wo%d.otp' % i] = source
            ocps.append('wo' + 'abcd'[i])
            head += '\\ocp\\%s=wo%d \n' % (ocps[-1], i)
        for i in range(r.randrange(1, 4) if ocps else 0):
            spec = ''
            for _ in range(r.randrange(1, 4)):
                spec += r.choice(['\\addbeforeocplist %d \\%s ', '\\addafterocplist %d \\%s ']) % (r.randrange(1, 9) * 100, r.choice(ocps)) if r.random() < .85 else '\\remove%socplist %d ' % (r.choice(['before', 'after']), r.randrange(1, 9) * 100)
            head += '\\ocplist\\wl%s=%s%s\n' % ('abcd'[i], spec, r.choice(['\\nullocplist'] + ['\\' + x for x in lists]))
            lists.append('wl' + 'abcd'[i])
    w = Writer(r, fonts, ocps, lists, [f for f in fonts if f not in text_only] or ['tenrm'])
    if lists and 'ocp' not in w.kinds:
        w.kinds.append('ocp')
    if 'dir' in w.kinds and r.random() < .4:
        head += '\\bodydir %s \\pagedir %s \n' % (w.direction(), w.direction())
        if r.random() < .5:
            head += '\\pagewidth=%dpt \\pageheight=%dpt \\pagerightoffset=%dpt \\pagebottomoffset=%dpt \n' % tuple(r.randrange(0, 700) for _ in range(4))
    for p, s in ((.3, '\\tracingparagraphs=1'), (.3, '\\tracingoutput=1'), (.2, '\\tracingpages=1'), (.15, '\\tracingcommands=2'), (.1, '\\tracingassigns=1'), (.1, '\\tracingrestores=1'), (.1, '\\tracinggroups=1'), (.2, '\\tracinglostchars=0'), (.2, '\\tracingonline=1')):
        if r.random() < p:
            head += s + ' '
    if r.random() < .5:
        head += '\\%s ' % r.choice(fonts)
    return head + '\n' + w.vertical(1, r.randrange(2, 14)) + '\\par\\vfill\\eject\\end\n', files
