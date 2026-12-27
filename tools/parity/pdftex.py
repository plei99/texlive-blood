#!/usr/bin/env python3
"""PDF output of pdftex and pdflatex against the release: the PDF, log, terminal and all other files.

`python3 tools/parity/pdftex.py [-k SUBSTRING] [-v] [--bin DIR] [--random N]` runs LaTeX documents
twice, for their references, and ignores the one number that may differ, "words of memory out of".
The cases also run once each under run.py, which shows that number.
The documents are in pdftex-plain.txt and pdftex-latex.txt, each after a line `%%% NAME`; the plain ones
have been written for one feature each. Random ones come from pdffuzz.py.
"""
import argparse, difflib, gzip, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from run import launch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BIN = os.path.realpath(os.path.join(ROOT, 'texlive-release/bin'))  # as the programs see their own place
RELEASE = os.path.join(BIN, 'universal-darwin')
WEB2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')
# each program finds the formats it made itself: kpathsea puts the program's own directory there
FORMATS = os.path.join(tempfile.gettempdir(), 'pdftex-formats')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'C', 'TEXFORMATS': FORMATS + '$SELFAUTOLOC',
       'max_print_line': '2000',  # a line with the program's path in it isn't broken in different places
       'VARTEXFONTS': './made'}  # bitmap fonts that the first program makes aren't there for the second


def read(*path):
    with open(os.path.join(*path), 'rb') as f:
        return f.read()


def documents(kind):
    parts = re.split(r'(?m)^%%% (.*)\n', read(HERE, 'pdftex-%s.txt' % kind).decode())
    return dict(zip(parts[1::2], parts[2::2]))


def make_formats(bin_dir):
    d = FORMATS + bin_dir
    os.makedirs(d, exist_ok=True)
    for name, ini in (('pdftex', '*pdfetex.ini'), ('pdflatex', '*pdflatex.ini')):
        out = os.path.join(d, name + '.fmt')
        if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(os.path.join(bin_dir, 'pdftex')):
            subprocess.run([os.path.join(bin_dir, 'pdftex'), '-ini', '-interaction=batchmode', '-jobname=' + name, '-progname=' + name, ini],
                           cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True, env=dict(os.environ, SOURCE_DATE_EPOCH='1700000000', FORCE_SOURCE_DATE='1'))


def all_cases(random_docs=24):
    images = {'j.jpg': read(WEB2C, 'tests/1-4.jpg'), 'p.png': read(WEB2C, 'luatexdir/luasocket/test/luasocket.png'),
              'x.pdf': read(WEB2C, 'pdftexdir/tests/test-13.pdf')}
    for kind, fmt in (('plain', 'pdftex'), ('latex', 'pdflatex')):
        docs = documents(kind)
        files = dict(images, **{n + '.tex': docs[n] for n in ('para', 'story') if n in docs})
        if kind == 'plain':
            files['x.map'] = 'ecrm1000 ecrm1000 <drawn.pgc\n'
            # what is left of files that end too early
            files.update({'cut.tfm': read(ROOT, 'texlive-release/texmf-dist/fonts/tfm/public/cm/cmr10.tfm'), 'cut.600pk': read(WEB2C, 'tests/cmr10.pk')[:1500], 'cut.png': images['p.png'][:200]})
        start = ['-fmt=' + fmt, '-interaction=nonstopmode']
        for name, text in docs.items():
            yield kind + '-' + name, dict(files, **{name + '.tex': text}), start + [name + '.tex'], ENV
        for name in ('image', 'form', 'text') if kind == 'plain' else ('hyper', 'beam', 'tagged', 'fonts2'):
            for level, packing, minor in ((0, 0, 4), (0, 1, 5), (1, 2, 5), (6, 3, 7)):
                text = '\\pdfcompresslevel=%d \\pdfobjcompresslevel=%d \\pdfminorversion=%d \\input %s.tex ' % (level, packing, minor, name)
                yield '%s-%s-%d-%d' % (kind, name, level, packing), dict(files, **{name + '.tex': docs[name], 'job.tex': text}), start + ['job.tex'], ENV
        name = 'text' if kind == 'plain' else 'hyper'
        for k, args in enumerate((['-draftmode'], ['-output-format=dvi'], ['-jobname=other'], ['-output-directory=out'], ['-recorder'], ['-halt-on-error'], ['-synctex=1'], ['-interaction=batchmode'])):
            yield '%s-option%s' % (kind, args[0]), dict(files, **{name + '.tex': docs[name], 'out': None}), start + args + [name + '.tex'], ENV
    tests = {n: read(WEB2C, d, n) for d, ns in (('pdftexdir/tests', ('cnfline.tex', 'expanded.tex', 'expanded.txt', 'pdfimage.tex', 'test-13.pdf', 'test-15.pdf')),
                                                ('tests', ('partoken-ok.tex', 'partoken-xfail.tex', 'wprob.tex', 'expanded-overflow.tex', 'invalidmu.tex'))) for n in ns}
    tests['tests/test-13.pdf'], tests['tests/test-15.pdf'] = tests['test-13.pdf'], tests['test-15.pdf']
    for n in tests:
        if n.endswith('.tex'):
            yield 'upstream-' + n[:-4], tests, ['-ini', '-etex', '-interaction=nonstopmode', n], ENV
    import pdffuzz
    for seed in range(1, random_docs + 1):
        yield 'random-%d' % seed, {'fz.tex': pdffuzz.document(seed)}, ['-fmt=pdftex', 'fz.tex'], ENV


def cases():
    chosen = sys.argv[sys.argv.index('--bin') + 1] if '--bin' in sys.argv else 'new'
    for d in (RELEASE, os.path.join(BIN, chosen)):
        make_formats(d)
    yield from all_cases()


def run(bin_dir, files, args, env, times):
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
        e.update(env, PATH=RELEASE + ':/usr/bin:/bin')  # the font makers are not what is tested
        got = {'terminal': b''}
        for _ in range(times):
            try:
                r = launch([os.path.join(bin_dir, 'pdftex')] + args, 120, cwd=d, env=e)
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
                    got[rel] = gzip.decompress(got[rel])  # it has the directory in it
        got = {k: v.replace(d.encode(), b'WORK').replace(bin_dir.encode(), b'BIN').replace(RELEASE.encode(), b'BIN') for k, v in got.items()}
        return {k: re.sub(rb'(?m)^ \d+ words of memory out of', b' N words of memory out of', v) if k.endswith('.log') else v for k, v in got.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    ap.add_argument('--random', type=int, default=24, help='how many random documents')
    o = ap.parse_args()
    bins = [RELEASE, os.path.join(BIN, o.bin)]
    for d in bins:
        make_formats(d)
    todo = [c for c in all_cases(o.random) if o.k in c[0]]

    def both(c):
        return [run(d, *c[1:], times=2 if c[0].startswith('latex') else 1) for d in bins]
    bad = pdfs = 0
    with ThreadPoolExecutor(8) as pool:
        for c, (a, b) in zip(todo, pool.map(both, todo)):
            pdfs += any(k.endswith('.pdf') and k not in c[1] for k in a)
            wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
            if not wrong:
                continue
            bad += 1
            print('DIFFERS %s: %s' % (c[0], ', '.join(wrong)))
            for k in wrong:
                x, y = (r.get(k, b'(no file)').decode('latin-1').split('\n') for r in (a, b))
                lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
                print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:14])))
    print('%d cases, %d of them made a PDF, %d differ' % (len(todo), pdfs, bad))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
