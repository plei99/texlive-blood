#!/usr/bin/env python3
"""LaTeX documents with luatex and luahbtex against the release: DVI, PDF, log, terminal and every other file.

`python3 tools/parity/luatex_latex.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--with dvi|tex|hb]`
Each document is run twice in a row by both programs, with formats that each made itself, in three ways: `dvi-` is dvilualatex
of luatex, `tex-` lualatex of luatex and `hb-` lualatex of luahbtex. The documents are in luatex-latex.txt, xetex-latex.txt
and pdftex-latex.txt, each after a line `%%% NAME`. Each program has a cache of its own for luaotfload.
With `--engine luajittex` both read copies of LaTeX's Lua files that lua51.py has made for LuaJIT.
"""
import argparse, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import lua51, luatex
from xetex import documents, read

WEB2C = os.path.join(luatex.ROOT, 'vendor/texlive-20260301-source/texk/web2c')
WAYS = {'dvi': ('luatex', 'dvilualatex'), 'tex': ('luatex', 'lualatex'), 'hb': ('luahbtex', 'lualatex')}
KEPT = os.path.join(tempfile.gettempdir(), 'luatex-latex')


def make_format(bin_dir, way):
    """The format's directory; made again when the program is newer."""
    prog, name = WAYS[way]
    d = os.path.join(KEPT + bin_dir, way)
    out = os.path.join(d, name + '.fmt')
    os.makedirs(d, exist_ok=True)
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(luatex.command(bin_dir, prog)[0]):
        env = dict(os.environ, **luatex.ENV)
        r = subprocess.run(luatex.command(bin_dir, prog) + ['-ini', '-interaction=nonstopmode', '-jobname=' + name, '-progname=' + name, name + '.ini'],
                           cwd=d, env=env, stdin=subprocess.DEVNULL, capture_output=True, preexec_fn=luatex.limit)
        if r.returncode:
            sys.exit('%s: no format %s\n%s' % (bin_dir, name, r.stdout.decode('latin-1')[-2000:]))
    with open(os.path.join(d, name + '.log'), 'rb') as f:
        # the release loses some tokens
        return re.sub(rb'\d+ (memory locations dumped; current usage is \d+&)\d+', rb'N \1N', luatex.clean(f.read(), d, bin_dir))


def same(got):
    """Without what changes from run to run in the release: the size of fonts whose tables come from luaotfload, and names of temporary directories."""
    got = {k: re.sub(rb'/luatex\.\w{6}/', rb'/luatex.N/', v) if k.endswith('.log') or k == 'terminal' else v for k, v in got.items()}
    return {k: re.sub(rb'( fonts using )\d+ bytes', rb'\1N bytes', v) if k.endswith('.log') else v for k, v in got.items()}


def cases(ways):
    images = {'j.jpg': read(WEB2C, 'tests/1-4.jpg'), 'p.png': read(WEB2C, 'luatexdir/luasocket/test/luasocket.png'), 'x.pdf': read(WEB2C, 'pdftexdir/tests/test-13.pdf')}
    images.update({'a.jpg': images['j.jpg'], 'a.png': images['p.png'], 'a.pdf': images['x.pdf']})
    harf = {n: read(WEB2C, 'luatexdir/luaharfbuzz/fonts', n) for n in os.listdir(os.path.join(WEB2C, 'luatexdir/luaharfbuzz/fonts'))}
    for start, file in (('', 'luatex-latex.txt'), ('xe-', 'xetex-latex.txt'), ('pdf-', 'pdftex-latex.txt')):
        docs = documents(file)
        shared = {n + '.tex': docs[n] for n in ('para', 'story', 'text') if n in docs}
        for name, text in docs.items():
            if name + '.tex' in shared:
                continue
            for way in ways:
                yield '%s-%s%s' % (way, start, name), way, dict(images, **shared, **{n: d for n, d in harf.items() if n in text}, **{name + '.tex': text}), ['-interaction=nonstopmode', name + '.tex']


def main():
    global KEPT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    ap.add_argument('--with', dest='ways', default='dvi,tex,hb')
    ap.add_argument('--lines', type=int, default=14, help='how many lines to show of a difference')
    ap.add_argument('-j', type=int, default=6)
    luatex.engine_option(ap)
    o = ap.parse_args()
    luatex.use_engine(o.engine)
    KEPT += '-' + o.engine if luatex.LUAJIT else ''  # each engine reads only its own formats
    if luatex.LUAJIT:
        # neither program can read the files as they are
        lua51.write(os.path.join(luatex.ROOT, 'texlive-release/texmf-dist'), os.path.join(KEPT, 'lua51'))
        luatex.ENV['LUAINPUTS'] = os.path.join(KEPT, 'lua51') + ':'
    bins = [luatex.RELEASE, os.path.join(luatex.BIN, o.bin)]
    ways = o.ways.split(',')
    bad = 0
    for way in ways:
        a, b = ({WAYS[way][1] + '.log': make_format(d, way)} for d in bins)
        bad += luatex.compare(o, 'format-' + way, a, b)
    todo = [c for c in cases(ways) if o.k in c[0]]

    def one(c, d):
        name, way, files, args = c
        prog, fmt = WAYS[way]
        return same(luatex.run(d, prog, files, ['-fmt=' + os.path.join(KEPT + d, way, fmt)] + args, times=2, seconds=200, more={'TEXMFVAR': os.path.join(KEPT + d, 'var')}))

    def both(c):
        return [one(c, d) for d in bins]
    with ThreadPoolExecutor(o.j) as pool:
        for c, (a, b) in zip(todo, pool.map(both, todo)):
            bad += luatex.compare(o, c[0], a, b)
            sys.stdout.flush()
    print('%d cases, %d differ' % (len(todo) + len(ways), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
