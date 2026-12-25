#!/usr/bin/env python3
"""Time the Blood programs against native TeX Live binaries on the same inputs.

usage: bench.py [-r REPS] [-o OUT.json] [-s SIDE[,SIDE]] [CASE...]
Sides: new (hand-written, texlive-release/bin/new, from tools/make.py), blood (machine-translated, build/bin), release (the official 2026 binaries), ref (our own clang -O2 build of the
same sources). The first side is the baseline for the ratio. Every run of a case starts from the same
files in its own directory, and the outputs of all sides are compared byte for byte.
"""
import argparse
import hashlib
import json
import os
import random
import shutil
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join(ROOT, 'texlive-release')
SRC = os.path.join(ROOT, 'vendor', 'texlive-20260301-source')
WORK = os.path.join(ROOT, 'build', 'bench')
REF = os.path.join(ROOT, 'vendor', 'build-ref')
WORDS = ('time person year way day thing man world life hand part child eye woman place work week case point '
         'government company number group problem fact be have do say get make go know take see come think look '
         'want give use find tell ask work seem feel try leave call good new first last long great little own '
         'other old right big high different small large next early young important few public bad same able '
         'typesetting algorithm paragraph hyphenation justification mathematics characteristic').split()


def find_ref(n):
    for d, _, fs in os.walk(REF):
        if n in fs and '.libs' not in d:
            p = os.path.join(d, n)
            if os.access(p, os.X_OK):
                return p
    return None


SIDES = {
    'xe': lambda n: os.path.join(REL, 'bin', 'xe', n),
    'blood': lambda n: os.path.join(ROOT, 'build', 'bin', n),
    'new': lambda n: os.path.join(REL, 'bin', 'new', n),
    'release': lambda n: os.path.join(REL, 'bin', 'universal-darwin', n),
    'ref': find_ref,
}


def paragraphs(n, seed, math):
    r = random.Random(seed)
    out = []
    for i in range(n):
        w = [r.choice(WORDS) for _ in range(r.randint(60, 140))]
        if math:
            for _ in range(4):
                w[r.randrange(len(w))] = r.choice([
                    r'$x_{%d}^{2}+\sqrt{y}$' % r.randint(1, 99), r'$\sum_{i=1}^{n} a_i b_{n-i}$',
                    r'$\alpha\le\beta_{%d}$' % r.randint(1, 9), r'$\int_0^1 f(x)\,dx$'])
        t = ' '.join(w)
        out.append(t[0].upper() + t[1:] + '.')
        if math and i % 5 == 4:
            out.append(r'$$\left({a_{%d}+b\over c}\right)^{n}=\sum_{k=0}^{n}{x_k\over k!}$$' % i)
    return '\n\n'.join(out) + '\n'


def corpus():
    """Input files, generated once."""
    d = os.path.join(WORK, 'in')
    if os.path.exists(os.path.join(d, 'done')):
        return d
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)

    def put(n, s):
        with open(os.path.join(d, n), 'w') as f:
            f.write(s)
    put('plain.tex', paragraphs(3000, 1, True) + '\\bye\n')
    body = ''.join('\\section{Part %d}\\label{s%d}\n%s\nSee section~\\ref{s%d}.\n'
                   % (i, i, paragraphs(12, i + 100, True), max(0, i - 1)) for i in range(60))
    put('article.tex', '\\documentclass{article}\n\\usepackage{amsmath,graphicx,hyperref}\n\\begin{document}\n'
        '\\tableofcontents\n' + body + '\\end{document}\n')
    put('ltx.tex', '\\documentclass{article}\n\\usepackage{amsmath}\n\\begin{document}\n' + body + '\\end{document}\n')
    put('uni.tex', '\\documentclass{article}\n\\usepackage{fontspec}\n\\begin{document}\n' + body + '\\end{document}\n')
    r = random.Random(7)
    keys = ['k%05d' % i for i in range(6000)]
    put('refs.bib', '\n'.join(
        '@article{%s,\n author = {%s, %s and %s, %s},\n title = {%s},\n journal = {Journal of %s},\n year = %d,\n'
        ' volume = %d,\n pages = {%d--%d}\n}' % (
            k, r.choice(WORDS).title(), r.choice('ABCDEFG'), r.choice(WORDS).title(), r.choice('ABCDEFG'),
            ' '.join(r.choice(WORDS) for _ in range(8)), r.choice(WORDS), 1950 + r.randrange(70), r.randrange(90),
            r.randrange(400), 400 + r.randrange(400)) for k in keys))
    put('refs.aux', '\\bibstyle{alpha}\n' + ''.join('\\citation{%s}\n' % k for k in keys) + '\\bibdata{refs}\n')
    put('big.idx', ''.join('\\indexentry{%s!%s %d}{%d}\n' % (r.choice(WORDS), r.choice(WORDS), r.randrange(900), i // 60 + 1)
                           for i in range(60000)))
    put('fig.mp', 'prologues:=3;\n' + ''.join(
        'beginfig(%d)\nfor i=1 upto 1500: draw (0,0){dir i}..(i/9,%d)..{up}(50,i/7) withcolor (i/1500,0,0); endfor;\n'
        'path p,q; p=fullcircle scaled 90; for t=1 upto 300: q:=p rotated t shifted (t/5,0);'
        ' draw p intersectionpoint q; endfor;\nendfig;\n' % (i, i * 9) for i in range(1, 25)) + 'end\n')
    put('lua.lua', '''local t={} for i=1,400000 do t[i]=(i*7919)%1000003 end table.sort(t)
local s={} for i=1,200000 do s[#s+1]=string.format("%d:%s",t[i],("x"):rep(i%7)) end
local c=table.concat(s,",") local n=0 for w in c:gmatch("%d+") do n=n+#w end
local function fib(n) if n<2 then return n end return fib(n-1)+fib(n-2) end
local h={} for k in c:gmatch("%x+") do h[k]=(h[k] or 0)+1 end local z=0 for _,v in pairs(h) do z=z+v end
io.write(n," ",fib(32)," ",z,"\\n")
''')
    put('done', '')
    return d


TEXK, WEB = os.path.join(SRC, 'texk'), os.path.join(SRC, 'texk', 'web2c')
A = 'arxiv'          # optional: the source of arXiv 1706.03762 unpacked in build/bench/in/arxiv
# name: (program, input files, commands before timing (run by the release tools), arguments)
CASES = {
    'tex': ('tex', ['plain.tex'], [], ['-fmt=tex', '-interaction=batchmode', 'plain']),
    'tex-listing': ('tex', ['listing.tex'], [], ['-fmt=tex', '-interaction=batchmode', 'listing']),
    'pdftex-latex': ('pdftex', ['article.tex'], [], ['-fmt=pdflatex', '-interaction=batchmode', 'article']),
    'pdftex-paper': ('pdftex', [A], [], ['-fmt=pdflatex', '-interaction=batchmode', 'ms']),
    'pdftex-dvi': ('pdftex', ['ltx.tex'], [], ['-fmt=latex', '-interaction=batchmode', 'ltx']),
    'xetex': ('xetex', ['uni.tex'], [], ['-fmt=xelatex', '-no-pdf', '-interaction=batchmode', 'uni']),
    'luahbtex': ('luahbtex', ['uni.tex'], [], ['-fmt=lualatex', '-interaction=batchmode', 'uni']),
    'texlua': ('luatex', ['lua.lua'], [], ['--luaonly', 'lua.lua']),
    'euptex': ('euptex', ['ltx.tex'], [], ['-fmt=uplatex', '-interaction=batchmode', 'ltx']),
    'bibtex': ('bibtex', ['refs.aux', 'refs.bib'], [], ['-terse', 'refs']),
    'upbibtex': ('upbibtex', ['refs.aux', 'refs.bib'], [], ['-terse', 'refs']),
    'makeindex': ('makeindex', ['big.idx'], [], ['-q', 'big.idx']),
    'mendex': ('mendex', ['big.idx'], [], ['-q', 'big.idx']),
    'mpost': ('mpost', ['fig.mp'], [], ['-interaction=batchmode', 'fig']),
    'mf': ('mf-nowin', [], [], ['-progname=mf', r'\mode=supre; mag=4; batchmode; input cmr10']),
    'dvips': ('dvips', ['plain.dvi'], [], ['-q', 'plain.dvi', '-o', 'plain.ps']),
    'dvipdfmx': ('xdvipdfmx', ['uni.xdv'], [], ['-q', '-o', 'uni.pdf', 'uni.xdv']),
    'tangle': ('tangle', [WEB + '/tex.web'], [], ['tex.web']),
    'weave': ('weave', [WEB + '/tex.web'], [], ['tex.web']),
    'gftopk': ('gftopk', ['cmr10.gf'], [], ['cmr10.gf', 'cmr10.pk']),
    'startup-tex': ('tex', [], [], ['--version']),
    'startup-luahbtex': ('luahbtex', [], [], ['--version']),
    'startup-xetex': ('xetex', [], [], ['--version']),
    'dvicopy': ('dvicopy', ['plain.dvi'], [], ['plain.dvi', 'copy.dvi']),
}
FORMATS = {
    'tex': ('tex', ['-ini', '-jobname=tex', '-progname=tex', 'tex.ini']),
    'latex': ('pdftex', ['-ini', '-jobname=latex', '-progname=latex', '-translate-file=cp227.tcx', '*latex.ini']),
    'pdflatex': ('pdftex', ['-ini', '-jobname=pdflatex', '-progname=pdflatex', '-translate-file=cp227.tcx', '*pdflatex.ini']),
    'xelatex': ('xetex', ['-ini', '-jobname=xelatex', '-progname=xelatex', '-etex', 'xelatex.ini']),
    'lualatex': ('luahbtex', ['-ini', '-jobname=lualatex', '-progname=lualatex', 'lualatex.ini']),
    'uplatex': ('euptex', ['-ini', '-jobname=uplatex', '-progname=uplatex', '-etex', 'uplatex.ini']),
    'plain': ('mpost', None), 'mf': ('mf-nowin', ['-ini', '-jobname=mf', '-progname=mf', '-translate-file=cp227.tcx', 'mf.ini']),
}


def env(side):
    e = {k: os.environ[k] for k in ('PATH', 'HOME', 'TMPDIR') if k in os.environ}
    dist = REL + '/texmf-dist'
    e.update(TEXMFROOT=REL, TEXMFCNF=dist + '/web2c', TEXMFDIST=dist, TEXMFVAR=WORK + '/var-' + side, TEXMFHOME=WORK + '/none',
             TEXMFCONFIG=WORK + '/none', TEXFORMATS='.:%s/fmt-%s:' % (WORK, side), MFBASES='%s/fmt-%s:' % (WORK, side),
             SOURCE_DATE_EPOCH='1700000000', FORCE_SOURCE_DATE='1', LC_ALL='C', max_print_line='200')
    return e


def run(exe, args, cwd, e):
    """Wall seconds, CPU seconds, peak bytes and exit status of one run."""
    t = time.perf_counter()
    pid = os.posix_spawn(exe, [exe] + args, dict(e, PWD=cwd), file_actions=[
        (os.POSIX_SPAWN_OPEN, 0, '/dev/null', os.O_RDONLY, 0),
        (os.POSIX_SPAWN_OPEN, 1, os.path.join(cwd, '.stdout'), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644),
        (os.POSIX_SPAWN_DUP2, 1, 2)])
    _, st, ru = os.wait4(pid, 0)
    return time.perf_counter() - t, ru.ru_utime + ru.ru_stime, ru.ru_maxrss, os.waitstatus_to_exitcode(st)


def formats(side, need):
    d = os.path.join(WORK, 'fmt-' + side)
    os.makedirs(d, exist_ok=True)
    os.chdir(d)
    for f in need:
        prog, args = FORMATS[f]
        exe = SIDES[side](prog)
        out = os.path.join(d, f + ('.base' if f == 'mf' else '.fmt'))
        if args is None or not exe or (os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(exe)):
            continue
        r = run(exe, ['-interaction=batchmode'] + args, d, env(side))
        if not os.path.exists(out):
            print('format %s failed on %s: exit %d' % (f, side, r[3]), file=sys.stderr)


def intermediate(src):
    """DVI, XDV, GF and WEAVE outputs that others read, made once by the release programs."""
    made = {'plain.dvi': ('tex', ['-fmt=tex', '-interaction=batchmode', 'plain']),
            'uni.xdv': ('xetex', ['-fmt=xelatex', '-no-pdf', '-interaction=batchmode', 'uni']),
            'listing.tex': ('weave', [WEB + '/tex.web', '-', 'listing.tex']),
            'cmr10.gf': ('mf-nowin', ['-progname=mf', r'\mode=supre; mag=4; batchmode; input cmr10'])}
    for f, (prog, args) in made.items():
        if not os.path.exists(os.path.join(src, f)):
            os.chdir(src)
            run(SIDES['release'](prog), args, src, env('release'))
            if f == 'cmr10.gf':
                for g in os.listdir(src):
                    if g.startswith('cmr10.') and g.endswith('gf'):
                        os.rename(g, f)


def digest(d, skip):
    out = {}
    for b, _, fs in os.walk(d):
        for f in fs:
            p = os.path.relpath(os.path.join(b, f), d)
            if p not in skip and not p.endswith(('.log', '.blg', '.ilg', '.stdout')):
                with open(os.path.join(d, p), 'rb') as h:
                    # dvips records its own command line
                    out[p] = hashlib.md5(b''.join(l for l in h if not l.startswith(b'%+ '))).hexdigest()
    if not out and os.path.exists(os.path.join(d, '.stdout')):      # programs that only print
        with open(os.path.join(d, '.stdout'), 'rb') as h:
            out['stdout'] = hashlib.md5(h.read()).hexdigest()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-r', type=int, default=5)
    ap.add_argument('-o')
    ap.add_argument('-s', default='release,blood')
    ap.add_argument('case', nargs='*')
    a = ap.parse_args()
    a.o = a.o and os.path.abspath(a.o)
    sides, src = a.s.split(','), corpus()
    names = [n for n in a.case or CASES if n != 'pdftex-paper' or os.path.isdir(os.path.join(src, A))]
    need = [x[5:] for n in names for x in CASES[n][3] if x.startswith('-fmt=')] + (['mf'] if 'mf' in names else [])
    formats('release', ['tex', 'xelatex', 'mf'])
    for s in sides:
        formats(s, dict.fromkeys(need))
    intermediate(src)
    print('%-14s' % 'case' + ''.join('%11s' % (s + ' s') for s in sides) + ''.join('%9s' % 'ratio' for _ in sides[1:]) + '  output')
    res = {}
    for n in names:
        prog, files, _, args = CASES[n]
        got, sums, codes = {s: [] for s in sides}, {}, {}
        for i in range(a.r + 1):                    # the first round only warms the caches
            for s in sides if i % 2 else sides[::-1]:
                exe, d = SIDES[s](prog), os.path.join(WORK, 'run', n)
                if not exe or not os.path.exists(exe):
                    continue
                shutil.rmtree(d, ignore_errors=True)
                os.makedirs(d)
                for f in files:
                    f = os.path.join(src, f)
                    (shutil.copytree(f, d, dirs_exist_ok=True) if os.path.isdir(f) else shutil.copy(f, d))
                before = set(digest(d, ()))
                os.chdir(d)
                r = run(exe, args, d, env(s))
                if i:
                    got[s].append(r)
                else:
                    sums[s], codes[s] = digest(d, before), r[3]
        res[n] = {s: {'wall': [r[0] for r in g], 'cpu': [r[1] for r in g], 'rss': max(r[2] for r in g), 'exit': codes[s],
                      'outputs': sums[s]} for s, g in got.items() if g}
        med = {s: statistics.median(v['wall']) for s, v in res[n].items()}
        base = med.get(sides[0])
        same = len({json.dumps(v, sort_keys=True) for v in sums.values()}) == 1 and len(set(codes.values())) == 1
        res[n]['same'] = same
        print('%-14s' % n + ''.join('%11.3f' % med.get(s, float('nan')) for s in sides)
              + ''.join('%8.2fx' % (med.get(s, float('nan')) / base) if base else '       -' for s in sides[1:])
              + '  ' + ('same' if same else 'DIFFERENT (%s)' % ', '.join(s for s in sums if sums[s] != sums[sides[0]])) + ' exit %s' % ','.join(str(codes.get(s)) for s in sides)
              + ' (%d files)' % len(sums.get(sides[0], {})), flush=True)
    if a.o:
        with open(a.o, 'w') as f:
            json.dump(res, f, indent=1)


if __name__ == '__main__':
    main()
