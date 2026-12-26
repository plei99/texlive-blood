#!/usr/bin/env python3
"""CPU cycles of the small programs on large inputs, against the release or, for programs it lacks, a native build.

usage: large.py [--bin DIR] [-n RUNS] [PROGRAM...]

The cases of the parity suites mostly are so small that starting the process is all that counts (see sweep.py). Here the
same programs get documents of hundreds of pages: bench.py's corpus and what the release makes of it. Also says whether
both sides write the same.
"""
import argparse, hashlib, os, subprocess, sys, tempfile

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


def exe(program):
    return OLD if os.path.exists(os.path.join(OLD, program)) else REF


def written(d, program, files, args, env):
    """What a run prints and the files it leaves."""
    with tempfile.TemporaryDirectory() as t:
        for f, data in files.items():
            with open(os.path.join(t, f), 'wb') as h: h.write(data)
        r = sweep.launch([os.path.join(d, program)] + args, 60, most=1 << 30, cwd=t, env=dict(os.environ, **env))
        got = {'exit': r.returncode, 'stdout': hashlib.md5(r.stdout).hexdigest(), 'stderr': hashlib.md5(r.stderr).hexdigest()}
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
    new = os.path.join(sweep.ROOT, 'texlive-release/bin', o.bin)
    for prog, files, args in CASES:
        if o.programs and prog not in o.programs: continue
        if not os.path.exists(os.path.join(new, prog)): print('%-12s not in bin/%s' % (prog, o.bin)); continue
        given = {f: open(os.path.join(IN, f), 'rb').read() for f in files}
        own = {k: v for k, v in env.items() if k.startswith(('TEX', 'SOURCE'))}
        a, b = (written(d, prog, given, args, own) for d in (exe(prog), new))
        same = 'same' if a == b else 'DIFFERENT: ' + ' '.join(sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k)))
        best = [None, None]
        for _ in range(o.n):
            for i, d in enumerate((exe(prog), new)):
                c = sweep.cycles(d, prog, given, args, own)
                if c: best[i] = min(best[i] or c, c)
        side = 'release' if exe(prog) == OLD else 'native'
        if None in best: print('%-12s %-7s fails: %s' % (prog, side, best), flush=True); continue
        print('%-12s %-7s %8.1f %8.1f Mc %6.2f  %s  %s' % (prog, side, best[0] / 1e6, best[1] / 1e6, best[0] / best[1], same, ' '.join(args)), flush=True)


if __name__ == '__main__':
    main()
