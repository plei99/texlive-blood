"""Documents for Aleph that are about files: real metric files, broken ones, and text files in other encodings.

    cases(n, seed) gives names, documents and the other files they need: every real metric file, then `n` random cases.
"""
import glob
import os
import random

import aleph_random

ROOT = aleph_random.ROOT
SOURCE = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk')
HEAD = '\\tracingonline=1 \\showboxbreadth=9999 \\showboxdepth=9999 \\hbadness=10000 \\vbadness=10000 \\hsize=300pt\n'
SPECIAL = set(b'\\{}$&#^_%~\x7f')
MODES = ['onebyte', 'ebcdic', 'twobyte', 'twobyteLE']


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def real_fonts():
    """The metric files among the tests of the source, by name and without doubles."""
    found = {}
    for d in ('dvipsk/testdata', 'web2c/tests', 'web2c/omegafonts/tests', 'web2c/omegaware/tests', 'dvisvgm/dvisvgm-src/tests/data'):
        for path in sorted(glob.glob(os.path.join(SOURCE, d, '*.ofm'))):
            data = read(path)
            if data not in found.values():
                name = os.path.basename(path)[:-4]
                found[name + ('b' if name in found else '')] = data
    return found


def range_of(data):
    """The first and last character of a metric file of any kind."""
    if data[:2] == b'\0\0':
        n = 8 if data[4:8] in (b'\0\0\0\0', b'\0\0\0\1') else 4
        at = 16 if n == 8 else 12
        return tuple(int.from_bytes(data[k:k + 4], 'big') for k in (at, at + 4))
    return data[4] * 256 + data[5], data[6] * 256 + data[7]


def font_document(r, name, data):
    bc, ec = range_of(data)
    if not 0 <= bc <= ec <= 65535:
        bc, ec = 0, 127
    codes = sorted({bc, ec} | {r.randrange(bc, ec + 1) for _ in range(120)} - {65535})
    out = [HEAD]
    size = r.choice(['', ' at 12pt', ' scaled 1440', ' at 1800pt', ' naturaldir RTR', ' naturaldir TRT', ' offset "100'])
    out.append('\\font\\x=%s%s \\x \\showthe\\font \\message{\\fontname\\x}\n' % (name, size))
    out.append(''.join('\\message{%s=\\the\\fontdimen%d\\x}' % (k, k) for k in range(1, 8)) + '\n')
    for c in codes:
        out.append('\\char"%X ' % c)
        if r.random() < .15:
            out.append('\n')
        if r.random() < .05:
            out.append('\\par\n')
    for c in codes[:40]:
        out.append('\\iffontchar\\x"%X \\message{%X:\\the\\fontcharwd\\x"%X /\\the\\fontcharht\\x"%X /\\the\\fontchardp\\x"%X /\\the\\fontcharic\\x"%X}\\fi\n' % ((c,) * 6))
    out.append('\\setbox1\\hbox{%s}\\showbox1\n' % ''.join('^^^^%04x' % c if c > 32 and c not in SPECIAL else '\\char%d ' % c for c in codes[:60]))
    for d in r.sample(aleph_random.USUAL, 3):
        out.append('\\setbox1\\hbox dir %s{\\x %s}\\showbox1 \\box1\n' % (d, ''.join('\\char"%X ' % c for c in r.sample(codes, min(12, len(codes))))))
    out.append('\\textfont5\\x \\scriptfont5\\x \\scriptscriptfont5\\x \n$')
    for c in r.sample(codes, min(12, len(codes))):
        out.append(r.choice(['\\omathchar"%X05%04X ', '\\omathchar"%X05%04X ^{\\omathchar"%X05%04X }', '\\omathaccent"%X05%04X{x}']).replace('%X05%04X', '%X05%04X' % (r.randrange(0, 7), c)))
    c = r.choice(codes)
    out.append('\\left\\odelimiter"005%04X 05%04X x\\over y\\right.\\oradical"05%04X 05%04X {xy}$\n' % (c & 0xFFF, c, c, c))
    out.append('\\end\n')
    return ''.join(out)


def broken(r, data, words=True):
    """The file with a few bytes changed, or its end cut off or longer."""
    data = bytearray(data)
    for _ in range(r.choice([0, 1, 1, 2, 5])):
        at = r.randrange(0, min(len(data), r.choice([40, 200, 100000])))
        data[at] = r.choice([0, 1, 255, r.randrange(256), data[at] ^ 1 << r.randrange(8)])
    k = r.random()
    if k < .15:
        data = data[:r.randrange(0, len(data))]
    elif k < .25:
        data += bytes(r.randrange(1, 9))
    return bytes(data)


def encoded(r, text, mode):
    """`text` as a file in this mode, with one of the possible line ends."""
    end = r.choice(['\n', '\n', '\r\n'])
    if r.random() < .1:
        text = text[:-1]
    text = text.replace('\n', end)
    if mode == 'ebcdic':
        return text.replace(end, '\x25').encode('cp037', 'replace').replace(b'\x05', b'\x25')
    if mode.startswith('twobyte'):
        return text.encode('utf-16-be' if mode == 'twobyte' else 'utf-16-le')
    return text.encode('latin-1', 'replace') if r.random() < .5 else text.encode('utf-8')


def file_document(r):
    """A document that reads and writes files with modes and translations."""
    files, names = {}, []
    out = [HEAD, '\\font\\w=wt \\w \\catcode"E9=11 \\catcode"E6=11 \\catcode"153=11 \\catcode"3B1=11\n']
    files['wt.ofm'] = aleph_random.ofm(r, r.choice([0, 1]), set(range(33, 127)) | {0xE9, 0xE6, 0x153, 0x3B1})
    files['utf.ocp'] = read(os.path.join(SOURCE, 'web2c/alephdir/tests/inutf8.ocp'))
    files['lat.ocp'] = read(os.path.join(SOURCE, 'web2c/otps/uni2lat.ocp'))
    ocps = ['utf', 'lat']
    for k in range(r.randrange(0, 3)):
        got = aleph_random.compiled(aleph_random.otp(r))
        if got:
            files['p%d.ocp' % k] = got
            ocps.append('p%d' % k)
    for k, n in enumerate(ocps):
        out.append('\\ocp\\o%s=%s \n' % ('abcdefg'[k], n))
    macros = ['\\o' + 'abcdefg'[k] for k in range(len(ocps))] + ['\\nullocp']
    words = ['caf\xe9', '\xe6on', 'c\u0153ur', '\u03b1\u03b1', 'ffi', 'fij', 'plain', 'text\\par', '{group}', '^^41', '^^^^00e9', '1+1', '$x$', '\\relax', '  ', 'end.']
    for k in range(r.randrange(1, 5)):
        mode = r.choice(MODES)
        lines = [' '.join(r.choice(words) for _ in range(r.randrange(0, 8))) for _ in range(r.randrange(1, 6))]
        lines[0] = r.choice(['%', '\\relax ', '', 'l']) + lines[0]
        files['f%d.tex' % k] = encoded(r, '\n'.join(lines) + '\n', mode)
        names.append(('f%d' % k, mode))

    def where(output=False):
        return r.choice(['currentfile', '1', '3', '16', '-1', '7'] if not output else ['1', '3', '16', '-1', 'currentfile', '7'])

    def setting():
        k = r.randrange(0, 14)
        m, o = r.choice(MODES), r.choice(macros)
        return ['\\InputTranslation %s %s ' % (where(), o), '\\OutputTranslation %s %s ' % (where(True), o), '\\InputMode %s %s ' % (where(), m),
                '\\OutputMode %s %s ' % (where(True), m), '\\DefaultInputMode %s ' % m, '\\DefaultOutputMode %s ' % m, '\\DefaultInputTranslation %s %s ' % (m, o),
                '\\DefaultOutputTranslation %s %s ' % (m, o), '\\noInputTranslation %s ' % where(), '\\noOutputTranslation %s ' % where(True),
                '\\noDefaultInputMode ', '\\noDefaultOutputMode ', '\\noDefaultInputTranslation %s ' % m, '\\InputMode %s bad ' % where()][k]
    for _ in range(r.randrange(4, 22)):
        k = r.random()
        f, mode = r.choice(names)
        if k < .35:
            out.append(setting())
        elif k < .45:
            out.append('\\DefaultInputMode %s \\DefaultInputTranslation %s %s ' % (mode, mode, r.choice(macros)))
        elif k < .65:
            out.append('\\input %s ' % f)
        elif k < .78:
            n = r.choice([1, 3])
            out.append('\\openin%d=%s \\InputMode %d %s ' % (n, f, n, mode if r.random() < .8 else r.choice(MODES)))
            if r.random() < .5:
                out.append('\\InputTranslation %d %s ' % (n, r.choice(macros)))
            for _ in range(r.randrange(1, 5)):
                out.append('\\ifeof%d \\else\\read%d to\\z \\message{<\\meaning\\z>}\\fi ' % (n, n))
        elif k < .95:
            n = r.choice([1, 3])
            out.append('\\immediate\\openout%d=g%d.out ' % (n, n))
            if r.random() < .7:
                out.append('\\OutputMode %d %s ' % (n, r.choice(MODES)))
            if r.random() < .6:
                out.append('\\OutputTranslation %d %s ' % (n, r.choice(macros)))
            for _ in range(r.randrange(1, 4)):
                text = ''.join('^^^^%04x' % ord(c) if ord(c) > 126 else c for c in r.choice(words) + r.choice(words)).replace('\\par', '').replace('\\relax', '')
                out.append('%s\\write%d{%s}' % (r.choice(['\\immediate', '\\immediate', '']), n, text))
            out.append('\\immediate\\closeout%d ' % n)
        else:
            out.append('\\begingroup' + setting() + '\\endgroup ')
        if r.random() < .5:
            out.append('\n')
    out.append('\n\\end\n')
    return ''.join(out), files


def broken_document(r):
    """A document with a metric or translation file that is not right."""
    if r.random() < .65:
        reals = real_fonts()
        if r.random() < .5:
            data = reals[r.choice(['check', 'vrepeat0', 'vrepeat1', 'ofontv5', 'ofontr2', 'eu3-lmr10', 'uctt10x'])]
        else:
            data = aleph_random.ofm(r, r.choice([0, 1]))
        data = broken(r, data)
        return HEAD + '\\font\\x=bad%s \\x \\showthe\\font \\setbox1\\hbox{AB fi VA ^^^^0101^^^^0102 x}\\showbox1 \\end\n' % r.choice(['', ' at 12pt', ' offset 3']), {'bad.ofm': data}
    data = None
    while data is None:
        data = aleph_random.compiled(aleph_random.otp(r))
    cut = bytearray(data)
    k = r.random()
    if k < .5:
        cut[r.randrange(0, min(len(cut), 28))] ^= 1 << r.randrange(8)
    elif k < .8:
        cut = cut[:r.randrange(0, len(cut))]
    else:
        cut += bytes(r.randrange(1, 9))
    return HEAD + '\\ocp\\o=bad \\ocplist\\l=\\addbeforeocplist 1 \\o \\nullocplist \\showthe\\font \\end\n', {'bad.ocp': bytes(cut)}


def external_document(r):
    """A document with processes that are programs."""
    programs = {
        'same': '#!/bin/sh\nexec cat\n', 'big': "#!/bin/sh\nexec tr a-z A-Z\n", 'two': "#!/bin/sh\nexec sed 's/./&&/g'\n",
        'none': '#!/bin/sh\nexec cat >/dev/null\n', 'fails': '#!/bin/sh\ncat\nexit 3\n', 'more': "#!/bin/sh\ncat\nprintf 'more \\303\\251'\n",
    }
    names = r.sample(sorted(programs), 3)
    out = [HEAD, '\\externalocp\\p=%s \\externalocp\\q=%s \\externalocp\\s=%s {}\n' % tuple('./' + n + r.choice(['', '', ' {}', ' {-x}']) for n in names)]
    out.append('\\ocplist\\l=\\addbeforeocplist 10 \\p \\addafterocplist %d \\q \\nullocplist \\ocplist\\m=\\addbeforeocplist 5 \\s \\nullocplist\n' % r.choice([10, 20]))
    for _ in range(r.randrange(2, 7)):
        out.append(r.choice(['\\setbox1\\hbox{\\pushocplist\\l some words {in} here}\\showbox1\n', '{\\pushocplist\\m plain text, more\\par}\n',
                             '\\setbox1\\hbox{\\pushocplist\\l\\pushocplist\\m abc def\\char`x y}\\showbox1\n', 'nothing\n', '\\ocptracelevel=1\n']))
    out.append('\\end\n')
    return ''.join(out), dict(programs)


def cases(n, seed):
    for k, (name, data) in enumerate(sorted(real_fonts().items())):
        for i in range(3):
            r = random.Random('%s %d %d' % (name, i, seed))
            yield 'files font %s %d' % (name, i), font_document(r, name, data), {name + '.ofm': data}
    for i in range(seed, seed + n):
        r = random.Random('files %d' % i)
        doc, files = file_document(r) if r.random() < .6 else broken_document(r)
        yield 'files %d' % i, doc, files
        if i % 8 == 0:
            yield 'files external %d' % i, *external_document(r)
