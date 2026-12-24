#!/usr/bin/env python3
"""Compare ptex, eptex, uptex, euptex, platex and uplatex with the TeX Live 2026 release.

usage: euptex.py [-k PART] [-v] [-j N] [--random N [--seed S]] [--new-bin DIR] [--upstream DIR] [--keep DIR]
Each case runs in two folders of its own with the same files, once with either program and the formats that one
made. Exit status, both output streams and every file written must be the same bytes; only the numbers for memory,
which depend on how nodes are laid out, are left out. Cases: the documents in tools/parity/euptex, and the
documents and metric files of upstream's tests if the sources are there, each with several programs; or, with
--random, documents made by euptex_random.py.
"""
import argparse, difflib, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

from euptex_random import Maker, long_document

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DOCS = os.path.join(HERE, 'euptex')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'en_US.UTF-8', 'max_print_line': '79'}
PLAIN = ['ptex', 'eptex', 'uptex', 'euptex']
LATEX = ['platex', 'uplatex', 'platex-dev', 'uplatex-dev']
MEMORY = [
    (rb'(?m)^ *\d+ words of memory out of.*', b'WORDS'), (rb'\d+ memory locations dumped; current usage is \d+&\d+', b'DUMPED'),
    (rb'(?m)^Memory usage before: .*(\n.*)?still untouched: \d+', b'USAGE'),
]


def run(bin_dir, prog, args, cwd, formats, stdin=b'', timeout=120):
    env = dict(os.environ, **ENV)
    env['TEXFORMATS'] = formats + ':'
    try:
        p = subprocess.run([os.path.join(bin_dir, prog)] + args, cwd=cwd, env=env, input=stdin, capture_output=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 'timeout', b'', b''


def make_formats(bin_dir, where, progs):
    def one(p):
        ini = ('' if p in ('ptex', 'uptex') else '*') + p.removesuffix('-dev') + '.ini'
        return p, run(bin_dir, p, ['-ini', '-jobname=' + p, '-progname=' + p, ini], where, where)
    os.makedirs(where, exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        return {p: r for p, r in pool.map(one, progs)}


# After a Japanese character that is read again the release shows a token of what was in memory there.
LEFTOVER = re.compile(rb'(?m)(<to be read again> \n +[\x80-\xff]+)[^\n]*$')


def clean(name, data):
    if name.endswith(('.log', 'stdout')):
        for a, b in MEMORY:
            data = re.sub(a, b, data)
        data = LEFTOVER.sub(rb'\1', data)
    if name.endswith('.fls'):
        data = re.sub(rb'\APWD .*|formats-\w+', b'', data)
    return data


def folder(d):
    out = {}
    for top, _, files in os.walk(d):
        for f in files:
            with open(os.path.join(top, f), 'rb') as h:
                out[os.path.relpath(os.path.join(top, f), d)] = h.read()
    return out


class Case:
    def __init__(self, name, prog, args, files, stdin=b''):
        self.name, self.prog, self.args, self.files, self.stdin = name, prog, args, files, stdin


def show(name, a, b, lines):
    if name.endswith(('.log', 'stdout', 'stderr', '.aux', '.toc')):
        x, y = (s.decode('utf-8', 'backslashreplace').splitlines() for s in (a, b))
        return ['  %s:' % name] + ['    ' + l[:180] for l in list(difflib.unified_diff(x, y, 'release', 'new', n=1, lineterm=''))[2:2 + lines]]
    at = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
    return ['  %s: %d and %d bytes, first difference at %d: %s | %s' % (name, len(a), len(b), at, a[at:at + 12].hex(), b[at:at + 12].hex())]


def compare(case, bins, formats, tmp, lines):
    sides = []
    for side in ('release', 'new'):
        d = os.path.join(tmp, side, re.sub(r'[^\w.-]', '_', case.name))
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for f, data in case.files.items():
            with open(os.path.join(d, f), 'wb') as h:
                h.write(data)
            os.utime(os.path.join(d, f), (1700000000, 1700000000))      # some documents print it
        rc, out, err = run(bins[side], case.prog, case.args, d, formats[side], case.stdin)
        if rc == 'timeout' or isinstance(rc, int) and rc < 0:
            rc = 'crash %s' % rc
        got = {k: clean(k, v) for k, v in folder(d).items() if case.files.get(k) != v}
        got['stdout'], got['stderr'] = clean('stdout', out), err
        sides.append((rc, got))
    (rc1, a), (rc2, b) = sides
    report = []
    if rc1 != rc2:
        report.append('  exit %s and %s' % (rc1, rc2))
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            report += show(k, a.get(k, b''), b.get(k, b''), lines)
    return case.name, isinstance(rc1, str), report


def documents():
    """The files in tools/parity/euptex: the first line may name programs and options, `% ptex uptex : -kanji=sjis`."""
    extra = {}
    names = sorted(os.listdir(DOCS)) if os.path.isdir(DOCS) else []
    for n in names:
        if not n.endswith('.tex'):
            extra[n] = open(os.path.join(DOCS, n), 'rb').read()
    for n in names:
        if not n.endswith('.tex'):
            continue
        data = open(os.path.join(DOCS, n), 'rb').read()
        head = data.split(b'\n', 1)[0].decode('latin-1')
        progs, options = PLAIN, []
        m = re.match(r'%([\w ]*)(?::(.*))?$', head)
        if m:
            progs = m.group(1).split() or PLAIN
            options = (m.group(2) or '').split()
        for p in progs:
            yield Case('%s %s' % (n[:-4], p), p, options + [n], dict(extra, **{n: data}))


def encodings():
    """Japanese names on the command line, for output files and in typed lines, with other encodings inside."""
    text = '\\immediate\\openout1=出力.txt \\immediate\\write1{\\jobname あé漢\\string\\^^e3^^81^^82 .}\\immediate\\closeout1 \\input 出力.txt \\message{あé漢}\\end\n'
    for p in PLAIN:
        for options in ([], ['-kanji-internal=euc'], ['-kanji-internal=sjis'], ['-kanji=sjis', '-kanji-internal=euc'], ['-recorder']):
            data = text.encode('cp932', 'ignore') if '-kanji=sjis' in options else text.encode()
            for args, given in ((['名前表.tex'], b''), ([], data), (['-ini', '名前表'], b'')):
                yield Case(' '.join(['encodings', p] + options + args), p, ['-interaction=nonstopmode'] * bool(args) + options + args, {'名前表.tex': data}, given)


def classes():
    """class.body in every class of platex and uplatex."""
    body = open(os.path.join(DOCS, 'class.body'), 'rb').read()
    for prog in ('platex', 'uplatex', 'platex-dev'):
        for c in ('jarticle', 'jreport', 'jbook', 'tarticle', 'treport', 'tbook'):
            c = 'u' + c if prog == 'uplatex' else c
            for o in ('', 'twocolumn,twoside,11pt,tombow') if prog != 'platex-dev' else ('12pt,titlepage',):
                yield Case('class-%s%s %s' % (c, '-2' if o[:3] == 'two' else '', prog), prog, ['c.tex'], {'c.tex': b'\\documentclass[%s]{%s}\n' % (o.encode(), c.encode()) + body})


# What a primitive is used in; @ is the primitive.
USES = r"""
\message{\meaning@}\show@ \showthe@
\message{\string@}\edef\a{\the@}\show\a
@
\relax a@あ
@=5 a@\relax
\global@=1 \message{\the@}
\advance@ by 1 \multiply@ 2
\count0=@\dimen0=@\skip0=@\muskip0=@
\count0=1@ \dimen0=2@\relax \kern@
\ifnum@=1 a\else b\fi \ifdim@<1pt a\fi
@`あ=5 \message{\the@`あ}@`a=1 \message{\the@`a}
@"3042 \relax @255 \relax @-1 \relax @1あ
@{abc}{abd}
@{あい}{a}{う}
@\hbox{あ}\relax
@\font\relax @\tenmin あ
@3あ@0a
$@x$
$x@あ$
$@{x}{あ}_@あ$
$$x@y$$
\hbox{@あx}
\hbox{あ@い}\hbox{x@}
\vbox{@あ\par}\vbox{あ\par@}
\hbox{\tate あ@い}\vbox{\dtou @あ}
\setbox0@{あ}\setbox1\hbox{あ}@1
\uppercase{@}\let\z=@\z あ
\edef\a{@{あ}}\show\a \edef\a{@あ}\show\a
\expandafter\string@ あい
\if@あ a\else b\fi \ifx@あ a\fi \ifcat@あ a\fi
\halign{#@&#\cr あ@&い\cr}
\afterassignment\show@=2pt あ
\showlists
\setbox5\vbox{あ@い}\showbox5
""".strip().split('\n')
SPARED = {'end', 'dump', 'input', 'batchmode', 'nonstopmode', 'errorstopmode', 'pdfelapsedtime', 'pdfresettimer', 'pdffilemoddate', 'pdfcreationdate',
          'pdfrandomseed', 'pdfuniformdeviate', 'pdfnormaldeviate', 'endinput', 'scantokens', ' ', '/', '-', 'openout', 'read', 'readline'}


def primitives(web):
    """Every primitive that the merged source names, in all of USES."""
    names = sorted(set(re.findall(r'primitive\("([^"]+)"', open(web, encoding='latin-1').read())) - SPARED)
    for n in names:
        p = '\\' + n + ' '
        body = '\\scrollmode\\showboxdepth=9 \\showboxbreadth=99 \\setbox1\\hbox{か}\n' + '\n'.join('{' + u.replace('@', p) + '}\\par' for u in USES) + '\n\\end\n'
        for prog in PLAIN:
            yield Case('primitive-%s %s' % (n, prog), prog, ['p.tex'], {'p.tex': body.encode()})


def upstream(dirs):
    """Upstream's test documents, with the metric files next to them, and `-ini` runs of its trip tests."""
    for d in dirs:
        tag = os.path.basename(os.path.dirname(d)) if d.endswith('tests') else os.path.basename(d)
        # what tells the time a run took is left out
        shared = os.path.normpath(os.path.join(d, '../../tests'))
        paths = {n: os.path.join(x, n) for x, ends in ((shared, '.ofm'), (d, ('.tex', '.tfm'))) if os.path.isdir(x) for n in sorted(os.listdir(x)) if n.endswith(ends)}
        files = {n: open(f, 'rb').read().replace(b'\\the\\pdfelapsedtime', b'0') for n, f in paths.items() if os.path.isfile(f)}
        for n in files:
            if n.endswith('.tex') and n != 'jplain.tex':
                latex = b'documentclass' in files[n] or b'documentstyle' in files[n]
                for p in LATEX[:2] if latex else PLAIN:
                    yield Case('%s/%s %s' % (tag, n[:-4], p), p, ['-interaction=nonstopmode', n], files)
                    if not latex and p in ('ptex', 'euptex'):
                        yield Case('%s/%s %s sjis' % (tag, n[:-4], p), p, ['-interaction=nonstopmode', '-kanji-internal=sjis', n], files)


def made(n, seed):
    for k in range(seed, seed + n):
        p = PLAIN[k % 4]
        yield Case('random%d %s' % (k, p), p, ['r.tex'], {'r.tex': Maker(k, p).document()})


def long(n, seed):
    """Random LaTeX documents of many pages."""
    for i in range(seed, seed + n):
        p = LATEX[i % 2]
        yield Case('long%d %s' % (i, p), p, ['l.tex'], {'l.tex': long_document(i).encode()})


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('-k', default='', help='only cases with this in their name')
    a.add_argument('-v', action='store_true', help='show more of each difference')
    a.add_argument('-j', type=int, default=6)
    a.add_argument('--new-bin', default=os.path.join(ROOT, 'texlive-release/bin/new'))
    a.add_argument('--release-bin', default=os.path.join(ROOT, 'texlive-release/bin/universal-darwin'))
    a.add_argument('--upstream', default=os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c'))
    a.add_argument('--keep', help='a folder that keeps the formats and results')
    a.add_argument('--random', type=int, default=0, help='run so many random documents')
    a.add_argument('--long', type=int, default=0, help='run so many random LaTeX documents of many pages')
    a.add_argument('--seed', type=int, default=0)
    a.add_argument('--primitives', metavar='WEB', help='run every primitive of this merged WEB source in many places')
    o = a.parse_args()
    tmp = os.path.realpath(o.keep or tempfile.mkdtemp(prefix='euptex-'))
    bins = {'release': o.release_bin, 'new': o.new_bin}
    formats = {s: os.path.join(tmp, 'formats-' + s) for s in bins}
    dirs = [os.path.join(o.upstream, x) for x in ('uptexdir/tests', 'euptexdir/tests')]
    cases = list(made(o.random, o.seed)) if o.random else list(long(o.long, o.seed)) if o.long else list(primitives(o.primitives)) if o.primitives else list(documents()) + list(encodings()) + list(classes()) + list(upstream([d for d in dirs if os.path.isdir(d)]))
    cases = [c for c in cases if o.k in c.name]
    progs = sorted({c.prog for c in cases})
    bad = 0
    logs = {}
    for s in bins:
        todo = [p for p in progs if s == 'new' or not os.path.exists(os.path.join(formats[s], p + '.fmt'))]
        logs[s] = make_formats(bins[s], formats[s], todo)
    for p in progs:
        if not os.path.exists(os.path.join(formats['new'], p + '.fmt')):
            print('no format %s: %s' % (p, logs['new'][p][1][-300:]))
            bad += 1
        elif p in logs['release']:
            x, y = ((r[0], clean('stdout', r[1]), r[2]) for r in (logs['release'][p], logs['new'][p]))
            if x != y:
                print('format %s: output differs' % p)
                bad += 1
    crashed = 0
    with ThreadPoolExecutor(o.j) as pool:
        for name, crash, report in pool.map(lambda c: compare(c, bins, formats, tmp, 60 if o.v else 8), cases):
            if crash:
                crashed += 1
                print('release crashed: ' + name)
            elif report:
                bad += 1
                print(name + '\n' + '\n'.join(report))
    print('%d cases, %d differ, %d not compared as the release crashed' % (len(cases), bad, crashed))
    if not o.keep:
        shutil.rmtree(tmp)
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
