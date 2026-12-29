#!/usr/bin/env python3
"""CPU cycles of the small programs on large inputs, against the release or, for programs it lacks, a native build.

usage: large.py [--bin DIR] [-n RUNS] [PROGRAM...]

The cases of the parity suites mostly are so small that starting the process is all that counts (see sweep.py). Here the
same programs get documents of hundreds of pages: bench.py's corpus and what the release makes of it. Also says whether
both sides write the same.
"""
import argparse, hashlib, os, random, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bench
import sweep

IN = os.path.join(bench.WORK, 'in')
REF = os.path.join(sweep.ROOT, 'texlive-release/bin/ref')
OLD = os.path.join(sweep.ROOT, 'texlive-release/bin/universal-darwin')
TYPE1 = os.path.join(bench.REL, 'texmf-dist/fonts/type1/public/amsfonts/cm/cmr10.pfb')

# file: program, arguments and, if the program prints it, True
MADE = {
    'plain.ps': ('dvips', ['-q', 'plain.dvi', '-o', 'plain.ps'], False),
    'plain.dtl': ('dv2dt', ['plain.dvi', 'plain.dtl'], False),
    'article.synctex.gz': ('pdftex', ['-fmt=pdflatex', '-synctex=1', '-interaction=batchmode', 'article'], False),
    'cmr10.pk': ('gftopk', ['cmr10.gf', 'cmr10.pk'], False),
    'cmr10.pfa': ('t1ascii', [TYPE1, 'cmr10.pfa'], False),
    'cmr10.pfb': ('t1binary', ['cmr10.pfa', 'cmr10.pfb'], False),
    'cmr10.dis': ('t1disasm', ['cmr10.pfb', 'cmr10.dis'], False),
}
CASES = [
    ('dvi2tty', ['plain.dvi'], ['plain.dvi']),
    ('dv2dt', ['plain.dvi'], ['plain.dvi', 'out.dtl']),
    ('dt2dv', ['plain.dtl'], ['plain.dtl', 'out.dvi']),
    ('dviselect', ['plain.dvi'], ['-s', '10:200', 'plain.dvi', 'out.dvi']),
    ('dvibook', ['plain.dvi'], ['-q', 'plain.dvi', 'out.dvi']),
    ('dviconcat', ['plain.dvi'], ['-o', 'out.dvi', 'plain.dvi', 'plain.dvi']),
    ('dvispc', ['plain.dvi'], ['-s', 'plain.dvi', 'out.dvi']),
    ('dvitodvi', ['plain.dvi'], ['-q', '2:0+1(0.5w,0)', 'plain.dvi', 'out.dvi']),
    ('dvidvi', ['plain.dvi'], ['-q', '-m', '2:0,1(14.85cm,0cm)', 'plain.dvi', 'out.dvi']),
    ('dvipos', ['plain.dvi'], ['-o', 'out.pos', 'plain.dvi']),
    ('disdvi', ['plain.dvi'], ['plain.dvi']),
    ('dvitype', ['plain.dvi'], ['-output-level=2', 'plain.dvi']),
    ('chkdvifont', ['plain.dvi'], ['plain.dvi']),
    ('dvilj4', ['plain.dvi'], ['-q', '-p5', '-eout.lj', 'plain.dvi']),       # with more pages the original reads past a table
    ('psbook', ['plain.ps'], ['-q', 'plain.ps', 'out.ps']),
    ('psnup', ['plain.ps'], ['-q', '-pa4', '-2', 'plain.ps', 'out.ps']),
    ('pstops', ['plain.ps'], ['-q', '-pa4', '2:0L@.7(21cm,0)+1L@.7(21cm,14.85cm)', 'plain.ps', 'out.ps']),
    ('psselect', ['plain.ps'], ['-q', '10:200', 'plain.ps', 'out.ps']),
    ('psresize', ['plain.ps'], ['-q', '-Pletter', '-pa4', 'plain.ps', 'out.ps']),
    ('detex', ['article.tex'], ['article.tex']),
    ('lacheck', ['article.tex'], ['article.tex']),
    ('chktex', ['article.tex'], ['-q', 'article.tex']),
    ('vlna', ['article.tex'], ['-s', 'article.tex']),
    ('gftype', ['cmr10.gf'], ['-m', '-i', 'cmr10.gf']),
    ('pktype', ['cmr10.pk'], ['cmr10.pk']),
    ('gftopk', ['cmr10.gf'], ['cmr10.gf', 'out.pk']),
    ('pktogf', ['cmr10.pk'], ['cmr10.pk', 'out.gf']),
    ('t1ascii', ['cmr10.pfb'], ['cmr10.pfb', 'out.pfa']),
    ('t1binary', ['cmr10.pfa'], ['cmr10.pfa', 'out.pfb']),
    ('t1disasm', ['cmr10.pfb'], ['cmr10.pfb', 'out.dis']),
    ('t1asm', ['cmr10.dis'], ['cmr10.dis', 'out.pfb']),
    ('pfb2pfa', ['cmr10.pfb'], ['cmr10.pfb', 'out.pfa']),
    ('synctex', ['article.synctex.gz', 'article.tex'], ['view', '-i', '1000:0:article.tex', '-o', 'article.pdf']),
    ('synctex', ['article.synctex.gz', 'article.tex'], ['edit', '-o', '40:200:300:article.pdf']),
]

# What the programs get that work on neither DVI, PostScript nor fonts: file and what writes it, from upstream's own examples.
SOURCE = os.path.join(sweep.ROOT, 'vendor/texlive-20260301-source')


def upstream(path):
    with open(os.path.join(SOURCE, path), 'rb') as f: return f.read()


def words(n):
    """A word list for patgen: English words, hyphenated by a rough rule."""
    r = random.Random(5)
    with open('/usr/share/dict/words') as f: have = sorted({w.strip().lower() for w in f if re.fullmatch(r'[A-Za-z]{4,20}\s*', w)})
    split = lambda w: re.sub('(?<=[aeiou])(?=[bcdfghjklmnpqrstvwxz][aeiouy])', '-', w)
    return ''.join(split(w) + '\n' for w in sorted(r.sample(have, n))).encode()


def groups(n):
    """The entries of n pages for ctwill-refsort."""
    r = random.Random(5)
    return b''.join(b'!%d\n' % p + b''.join(b'+ %d \\\\{%s\\_%d}, \\[%d].\n' % (r.randint(1, 99), r.choice([b'next', b'Size', b'cur', b'link']), r.randint(0, 999), r.randint(1, 500)) for _ in range(40)) for p in range(1, n))


def index(n):
    r = random.Random(5)
    return b''.join(b'\\I\\\\{%s_%d}, %d, %d.\n' % (r.choice([b'next', b'size', b'cur', b'link']), i, r.randint(1, 99), r.randint(100, 500)) for i in range(n))


def hindi():
    text = upstream('utils/devnag/tests/misspaal.dn')
    return text[text.index(b'saamane aa'):].split(b'}')[0].replace(b'{\\rm\\ldots', b'')


def dots(kind):
    """A page of A4 at 600 dots an inch with one mark near each end."""
    w, h, wide = 4960, 7016, {'P4': 620, 'P6': 4960 * 3}[kind]
    rows = bytearray((b'\0' if kind == 'P4' else b'\xff') * (wide * h))
    for at in (wide * 400 + wide // 10, wide * 6600 + wide * 9 // 10): rows[at] = 0x18
    return b'%s\n%d %d\n%s' % (kind.encode(), w, h, b'' if kind == 'P4' else b'255\n') + rows


CJK = 'texk/cjkutils/tests/'
TYPED = {c: (lambda c=c: upstream(CJK + c + '.tex') * 400) for c in ('bg5conv', 'cefconv', 'cefsconv', 'cef5conv', 'sjisconv', 'extconv')}
TYPED['ctwill-refsort'] = lambda: groups(2000)
TYPED['patgen'] = lambda: b'1 3\n1 3\n1 2 10\n2 4\n2 1 6\n3 5\n1 4 3\ny\n'
WRITTEN = {
    'words.dic': lambda: words(60000),
    'none.pat': lambda: b'',
    'none.tra': lambda: b'',
    'text.dn': lambda: b'{\\dn ' + hindi() * 400 + b'}\n',
    'big.ax1': lambda: b''.join(re.sub(rb'(?m)^\[\d+\]', b'[%d]' % i, x) + b';\n' for i, x in enumerate(x.strip() for _ in range(40) for x in upstream('utils/axodraw2/axodraw2-src/test-big.ax1').split(b';') if x.strip())),
    'page.pbm': lambda: dots('P4'),
    'page.ppm': lambda: dots('P6'),
    'big.pool': lambda: b''.join(b'%02d%s\n' % (len(x), x) for x in (b'a "string" of the pool %d' % i for i in range(60000))) + b'*123456789\n',
    'many.tex': lambda: b'\\def\\title{MANY}\n',
    'many.idx': lambda: index(3000),
    'big.pro': lambda: upstream('texk/dvipsk/texps.lpro') * 200,
    'music.tex': lambda: b'\\instrumentnumber2\n\\startpiece\n' + b'\\Notes \\qa c\\cu d&\\qa e\\ql f\\en\n\\notes \\ibu0f0\\qb0{cd}\\tbu0\\qb0e&\\cu e\\en\n\\bar\n' * 8000 + b'\\endpiece\n',
}
CASES += [(c, [], []) for c in ('bg5conv', 'cefconv', 'cefsconv', 'cef5conv', 'sjisconv', 'extconv', 'ctwill-refsort')] + [
    ('patgen', ['words.dic', 'none.pat', 'none.tra'], ['words.dic', 'none.pat', 'out.pat', 'none.tra']),
    ('devnag', ['text.dn'], ['text.dn']),
    ('axohelp', ['big.ax1'], ['big']),
    ('bbox', ['page.pbm'], ['-r', '600', 'page.pbm']),
    ('bbox', ['page.ppm'], ['-r', '600', 'page.ppm']),
    ('pooltype', ['big.pool'], ['big.pool']),
    ('ctwill-twinx', ['many.tex', 'many.idx'], ['many.tex']),
    ('squeeze', ['big.pro'], ['big.pro', 'out.pro']),
    ('xsqueeze', ['big.pro'], ['big.pro', 'out.pro']),
    ('msxlint', ['music.tex'], ['music.tex']),
    ('tex2aspc', ['music.tex'], ['music.tex']),
    ('epsffit', ['plain.ps'], ['0', '0', '300', '300', 'plain.ps', 'out.eps']),
]


def exe(program):
    return OLD if os.path.exists(os.path.join(OLD, program)) else REF


def written(d, program, files, args, env, typed):
    """What a run prints and the files it leaves."""
    with tempfile.TemporaryDirectory() as t:
        for f, data in files.items():
            with open(os.path.join(t, f), 'wb') as h: h.write(data)
        r = sweep.launch([os.path.join(d, program)] + args, 60, most=1 << 30, input=typed, cwd=t, env=dict(os.environ, **env))
        got = {'exit': r.returncode, 'stdout': hashlib.md5(r.stdout).hexdigest(), 'stderr': hashlib.md5(r.stderr.replace(d.encode(), b'')).hexdigest()}
        for f in sorted(os.listdir(t)):
            with open(os.path.join(t, f), 'rb') as h: got[f] = hashlib.md5(h.read()).hexdigest()
        return got


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('programs', nargs='*')
    ap.add_argument('--bin', default='new')
    ap.add_argument('-n', type=int, default=5)
    o = ap.parse_args()
    bench.corpus()
    bench.formats('release', ['tex', 'xelatex', 'mf', 'pdflatex'])
    bench.intermediate(IN)
    env = bench.env('release')
    for f, (prog, args, _) in MADE.items():
        if not os.path.exists(os.path.join(IN, f)):
            subprocess.run([os.path.join(exe(prog), prog)] + args, cwd=IN, env=dict(env, PWD=IN), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f, make in WRITTEN.items():
        if not os.path.exists(os.path.join(IN, f)):
            with open(os.path.join(IN, f), 'wb') as h: h.write(make())
    for prog, files, args in CASES:
        if o.programs and prog not in o.programs: continue
        new = sweep.ours_in(os.path.join(sweep.ROOT, 'texlive-release/bin', o.bin), prog)
        if not os.path.exists(os.path.join(new, prog)): print('%-12s not in bin/%s' % (prog, o.bin)); continue
        given = {f: open(os.path.join(IN, f), 'rb').read() for f in files}
        own = {k: v for k, v in env.items() if k.startswith(('TEX', 'SOURCE'))}
        typed = TYPED[prog]() if prog in TYPED else None
        a, b = (written(d, prog, given, args, own, typed) for d in (exe(prog), new))
        same = 'same' if a == b else 'DIFFERENT: ' + ' '.join(sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k)))
        best = [None, None]
        for _ in range(o.n):
            for i, d in enumerate((exe(prog), new)):
                c = sweep.cycles(d, prog, given, args, own, typed)
                if c: best[i] = min(best[i] or c, c)
        side = 'release' if exe(prog) == OLD else 'native'
        if None in best: print('%-12s %-7s fails: %s' % (prog, side, best), flush=True); continue
        print('%-12s %-7s %8.1f %8.1f Mc %6.2f  %s  %s' % (prog, side, best[0] / 1e6, best[1] / 1e6, best[0] / best[1], same, ' '.join(args)), flush=True)


if __name__ == '__main__':
    main()
