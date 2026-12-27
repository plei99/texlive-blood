#!/usr/bin/env python3
"""xetex and xelatex against the release: the XDV or PDF file, log, terminal and all other files.

`python3 tools/parity/xetex.py [-k SUBSTRING] [-v] [--bin DIR]` runs plain documents once and LaTeX documents twice,
and ignores the one number that may differ, "words of memory out of". The documents are in xetex-plain.txt and
xetex-latex.txt, each after a line `%%% NAME`; those of pdftex-latex.txt and the cases of tex.py run too.
Fonts of macOS are used, so both programs must run on the same machine.
"""
import random, argparse, difflib, gzip, os, re, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from run import launch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tex as texcases

ROOT = os.path.dirname(os.path.dirname(HERE))
BIN = os.path.realpath(os.path.join(ROOT, 'texlive-release/bin'))  # as the programs see their own place
RELEASE = os.path.join(BIN, 'universal-darwin')
WEB2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')
FORMATS = os.path.join(tempfile.gettempdir(), 'xetex-formats')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'C', 'TEXFORMATS': FORMATS + '$SELFAUTOLOC', 'max_print_line': '2000', 'VARTEXFONTS': './made'}


def read(*path):
    with open(os.path.join(*path), 'rb') as f:
        return f.read()


def documents(name):
    parts = re.split(r'(?m)^%%% (.*)\n', read(HERE, name).decode())
    return dict(zip(parts[1::2], parts[2::2]))


def make_formats(bin_dir):
    d = FORMATS + bin_dir
    os.makedirs(d, exist_ok=True)
    for name in ('xetex', 'xelatex'):
        out = os.path.join(d, name + '.fmt')
        if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(os.path.join(bin_dir, 'xetex')):
            subprocess.run([os.path.join(bin_dir, 'xetex'), '-ini', '-interaction=batchmode', '-jobname=' + name, '-progname=' + name, '*%s.ini' % name],
                           cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True, env=dict(os.environ, SOURCE_DATE_EPOCH='1700000000', FORCE_SOURCE_DATE='1'))


def make_dfont(paths):
    """Wrap one or more SFNT files in a Mac resource fork (.dfont)."""
    data_off = 256
    data_blob = bytearray()
    refs = bytearray()
    for idx, p in enumerate(paths):
        blob = read(p)
        rel = len(data_blob)
        data_blob += struct.pack('>I', len(blob)) + blob
        refs += struct.pack('>HhII', 128 + idx, -1, rel & 0xFFFFFF, 0)
    map_off = data_off + len(data_blob)
    typelist = struct.pack('>H4sHH', 0, b'sfnt', len(paths) - 1, 10) + refs
    rmap = bytearray(24) + struct.pack('>HH', 28, 28 + len(typelist)) + typelist
    hdr = struct.pack('>IIII', data_off, map_off, len(data_blob), len(rmap))
    return hdr + bytes(data_off - 16) + bytes(data_blob) + bytes(rmap)


def cases():
    """Name, files, arguments, more of the environment, what is typed."""
    images = {'a.jpg': read(WEB2C, 'tests/1-4.jpg'), 'a.png': read(WEB2C, 'luatexdir/luasocket/test/luasocket.png'), 'a.pdf': read(WEB2C, 'pdftexdir/tests/test-13.pdf'),
              'pair.dfont': make_dfont(['/System/Library/Fonts/Supplemental/Georgia.ttf', '/System/Library/Fonts/Supplemental/Georgia Bold.ttf'])}
    # what is left of files that end too early
    broken = {'cut.png': images['a.png'][:200], 'cut.pdf': images['a.pdf'][:-300], 'cut.otf': read(ROOT, 'texlive-release/texmf-dist/fonts/opentype/public/lm/lmroman10-regular.otf')[:40000]}
    images.update({'j.jpg': images['a.jpg'], 'p.png': images['a.png'], 'x.pdf': images['a.pdf']})
    plain, latex, other = documents('xetex-plain.txt'), documents('xetex-latex.txt'), documents('pdftex-latex.txt')
    for start, docs, fmt in (('plain', plain, 'xetex'), ('latex', latex, 'xelatex'), ('latex-pdftex', other, 'xelatex')):
        files = dict(images, **{n + '.tex': docs[n] for n in ('para', 'story', 'text') if n in docs})
        for name, text in docs.items():
            yield '%s-%s' % (start, name), dict(files, **{name + '.tex': text}, **(broken if name == 'wrong' else {})), ['-fmt=' + fmt, '-interaction=nonstopmode', '-no-pdf', name + '.tex'], {}, b''
        if start == 'latex-pdftex':
            continue
        for name in ('words', 'fonts', 'pictures', 'formulas', 'cjk', 'dfont', 'symbols', 'type1') if start == 'plain' else ('fonts', 'math', 'hyper'):
            if name in docs:
                yield '%s-pdf-%s' % (start, name), dict(files, **{name + '.tex': docs[name]}), ['-fmt=' + fmt, '-interaction=nonstopmode', name + '.tex'], {}, b''
        name = 'words' if start == 'plain' else 'fonts'
        for args in (['-jobname=other'], ['-jobname=two words'], ['-output-directory=out'], ['-recorder'], ['-halt-on-error'], ['-synctex=1'], ['-synctex=-1'], ['-interaction=batchmode'], ['-papersize=a5'],
                     ['-output-driver=xdvipdfmx -vv -q -E'], ['-output-driver=cat >/dev/null; false'], ['-8bit'], ['-output-comment=mine'], ['-etex'], ['-file-line-error']):
            for no_pdf in ([], ['-no-pdf']):
                yield '%s-option%s%s' % (start, ' '.join(args), ''.join(no_pdf)), dict(files, **{name + '.tex': docs[name], 'out': None}), ['-fmt=' + fmt, '-interaction=nonstopmode'] + args + no_pdf + [name + '.tex'], {}, b''
    # the box of each glyph; \XeTeXglyphbounds has points
    # curves of some fonts have places between whole units
    public, full = (os.path.join(ROOT, t, 'texmf-dist/fonts/opentype/public') for t in ('texlive-release', 'vendor/texlive-full'))
    boxes = [os.path.join(public, 'lm', x) for x in sorted(os.listdir(os.path.join(public, 'lm')))[::9]] + [os.path.join(public, x) for x in ('lm-math/latinmodern-math.otf', 'tex-gyre/texgyretermes-italic.otf', 'fontawesome5/FontAwesome5Free-Solid-900.otf')]
    if os.path.isdir(os.path.join(full, 'libertine')): boxes += [os.path.join(full, 'libertine', x) for x in sorted(os.listdir(os.path.join(full, 'libertine')))]
    for f in boxes:
        text = r'\font\f="[f.otf]" at 1000pt \f \count1=0 \loop\ifnum\count1<\XeTeXcountglyphs\f \immediate\write-1{\the\count1: \the\XeTeXglyphbounds1 \count1, \the\XeTeXglyphbounds2 \count1, \the\XeTeXglyphbounds3 \count1, \the\XeTeXglyphbounds4 \count1}\advance\count1 by 1 \repeat\bye'
        yield 'bounds-%s' % os.path.basename(f), {'b.tex': text, 'f.otf': read(f)}, ['-fmt=xetex', '-interaction=nonstopmode', '-no-pdf', 'b.tex'], {}, b''
    yield from line_cases()
    for c in texcases.full_cases():
        if c.get('two_step') or c['prog'] == 'pdftex':
            continue
        args = [a for a in c['args'] if not a.startswith(('-fmt', '-progname', '&'))]
        fmt = [] if '-ini' in args else ['-fmt=xelatex' if c.get('fmt') == 'latex' else '-fmt=xetex']
        yield 'tex-' + c['name'], c['files'], fmt + ['-no-pdf'] + args, c.get('env', {}), c.get('stdin', b'')


def line_cases():
    """Where lines may end by the rules of a locale: words of the lists of ICU, letters that make no words, and other text among them."""
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import ucd
    scripts = {'thai': ('th', 0xE00, [range(0xE01, 0xE3B), range(0xE40, 0xE5C)]), 'lao': ('lo', 0xE80, [range(0xE81, 0xEE0)]),
               'khmer': ('km', 0x1780, [range(0x1780, 0x17FA)]), 'burmese': ('my', 0x1000, [range(0x1000, 0x10A0), range(0xA9E0, 0xA9FF), range(0xAA60, 0xAA80)])}
    others = [range(0x21, 0x7F), range(0xA0, 0x180), range(0x2010, 0x2060), range(0x20A0, 0x20C0), range(0x3000, 0x3100), range(0x4E00, 0x4F00), range(0xAC00, 0xAD00),
              range(0xFF01, 0xFF70), range(0x5D0, 0x5EB), range(0x620, 0x650), range(0x900, 0x980), range(0x1A20, 0x1A60), range(0x1F300, 0x1F700), range(0x200B, 0x200E)]
    locales = ['en', 'de_DE', 'zh', 'zh_TW', 'ja', 'ja_JP', 'ko', 'en@lb=strict', 'en@lb=normal', 'en@lb=loose', 'zh@lb=strict', 'zh@lb=normal', 'zh@lb=loose', 'ja@lb=strict',
               'ja@lb=normal', 'ja@lb=loose', 'ko@lb=loose', 'xx', 'zh-Hans', 'JA', 'ja@LB=loose', 'fr@lb=mild', 'jpn', 'zh@collation=pinyin;lb=loose', 'th_TH@calendar=buddhist', 'C', 'zh_Hant_HK_POSIX']
    def case(name, locale, lines):
        text = '\\catcode`\\{=12 \\catcode`\\}=12 \\catcode`\\#=12 \\catcode`\\%=12 \\catcode`\\&=12 \\catcode`\\~=12 \\catcode`\\^=12 \\catcode`\\_=12 \\catcode`\\$=12 \\catcode`\\<=1 \\catcode`\\>=2 '
        text += '\\tracinglostchars=0 \\showboxbreadth=1000000 \\showboxdepth=9 \\hbadness=10000 \\hsize=16000pt \\parindent=0pt \\parfillskip=0pt plus 1fil \\font\\f="[lmroman10-regular.otf]" \\f \\XeTeXlinebreaklocale "%s" \\XeTeXlinebreakpenalty=7\n' % locale
        text += ''.join('\\setbox0=\\vbox<%s>\\showbox0\n' % re.sub(r'[\\<> ]', '', l) for l in lines) + '\\end\n'
        return 'lines-' + name, {'l.tex': text}, ['-fmt=xetex', '-interaction=batchmode', '-no-pdf', 'l.tex'], {}, b''
    def pick(r, ranges, n): return ''.join(chr(r.choice(r.choice(ranges))) for _ in range(n))
    for script, (locale, first, letters) in scripts.items():
        words = [''.join(chr(first + c) for c in w) for w in ucd.words_of(script) if max(w) < 0xFD]
        for seed in range(12):
            r, lines = random.Random(script + str(seed)), []
            for _ in range(150):
                line = ''
                for _ in range(r.randrange(1, 14)):
                    k = r.random()
                    if k < .8: line += r.choice(words)
                    elif k < .9: line += pick(r, letters, r.randrange(1, 6))
                    elif k < .93: line += r.choice(words)[:r.randrange(1, 4)]
                    elif k < .96 and script == 'thai': line += r.choice('\u0e2f\u0e46') * r.randrange(1, 3)
                    else: line += pick(r, others, r.randrange(1, 4))
                lines.append(line)
            yield case('%s-%d' % (script, seed), r.choice([locale, locale, r.choice(locales)]), lines)
    for n, locale in enumerate(locales):
        r = random.Random(locale)
        yield case('locale-%s' % locale, locale, [pick(r, [r.choice(others) for _ in range(3)], r.randrange(1, 40)) for _ in range(200)])


def run(bin_dir, files, args, env, typed, times):
    """Everything that comes out of `times` runs one after the other, with the program's and the job's directories hidden."""
    with tempfile.TemporaryDirectory() as top:
        d = os.path.realpath(top)
        for name, data in files.items():
            p = os.path.join(d, name)
            if data is None:
                os.makedirs(p)
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                f.write(data.encode() if isinstance(data, str) else data)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        e.update(ENV, PATH=RELEASE + ':/usr/bin:/bin')
        e.update(env)
        got = {'terminal': b''}
        for _ in range(times):
            try:
                r = launch([os.path.join(bin_dir, 'xetex')] + args, 120, cwd=d, env=e, input=typed)
            except subprocess.TimeoutExpired:
                return {'terminal': b'timeout'}
            got['terminal'] += r.stdout + b'\n-- status %d --\n' % r.returncode + r.stderr
        for base, _, names in os.walk(d):
            for n in names:
                p = os.path.join(base, n)
                rel = os.path.relpath(p, d)
                with open(p, 'rb') as f:
                    got[rel] = f.read()
                if n.endswith('.synctex.gz'):
                    got[rel] = gzip.decompress(got[rel])
        got = {k: v.replace(d.encode(), b'WORK').replace(bin_dir.encode(), b'BIN').replace(RELEASE.encode(), b'BIN') for k, v in got.items() if not k.endswith('.fmt')}
        return {k: re.sub(rb'(still untouched: )\d+', rb'\1N', re.sub(rb'(?m)^ \d+ words of memory out of', b' N words of memory out of', v)) if k.endswith('.log') or k == 'terminal' else v for k, v in got.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    o = ap.parse_args()
    bins = [RELEASE, os.path.join(BIN, o.bin)]
    for d in bins:
        make_formats(d)
    todo = [c for c in cases() if o.k in c[0]]

    def both(c):
        return [run(d, *c[1:], times=2 if c[0].startswith('latex') else 1) for d in bins]
    bad = 0
    with ThreadPoolExecutor(8) as pool:
        for c, (a, b) in zip(todo, pool.map(both, todo)):
            wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
            if not wrong:
                continue
            bad += 1
            print('DIFFERS %s: %s' % (c[0], ', '.join(wrong)))
            for k in wrong:
                x, y = (r.get(k, b'(no file)') for r in (a, b))
                if k.endswith(('.xdv', '.pdf')):
                    at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
                    print('    %s: %d and %d bytes, first difference at %d: %s | %s' % (k, len(x), len(y), at, x[at - 4:at + 24].hex(), y[at - 4:at + 24].hex()))
                    continue
                x, y = (r.decode('utf-8', 'backslashreplace').split('\n') for r in (x, y))
                lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
                print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:12])))
    print('%d cases, %d differ' % (len(todo), bad))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
