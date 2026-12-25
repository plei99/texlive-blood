#!/usr/bin/env python3
"""Damages documents, and the fonts and pictures they use, at random and compares an engine with its release.

usage: mutate_tex.py [--bin DIR] [-n RUNS] [--seed N] [-j N] [-v] [-k SUBSTRING] [--keep DIR] ENGINE...

ENGINE is tex, pdftex, xetex, xdvipdfmx (XeTeX with PDF output), euptex or luatex. Runs that the original does not survive are left out.
"""
import argparse, gzip, os, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import luatex, mutate, pdffuzz, run

HERE, ROOT = run.HERE, run.ROOT
WEB2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')
FONTS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'C', 'max_print_line': '2000', 'VARTEXFONTS': './made'}
PROGRAMS = {'xdvipdfmx': 'xetex'}
FORMATS = {'tex': [('tex', 'tex.ini')], 'pdftex': [('pdftex', '*pdfetex.ini'), ('pdflatex', '*pdflatex.ini')], 'xetex': [('xetex', '*xetex.ini'), ('xelatex', '*xelatex.ini')],
           'euptex': [('euptex', '*euptex.ini')], 'luatex': [('luatex', 'luatex.ini')]}


def read(*path):
    with open(os.path.join(*path), 'rb') as f:
        return f.read()


def texts(name):
    parts = re.split(rb'(?m)^%%% (.*)\n', read(HERE, name))
    return {k.decode(): v for k, v in zip(parts[1::2], parts[2::2])}


def fonts():
    """Copies under names of their own, so that nobody finds the whole ones."""
    return {'fa.tfm': read(FONTS, 'tfm/public/cm/cmr10.tfm'), 'fa.pfb': read(FONTS, 'type1/public/amsfonts/cm/cmr10.pfb'),
            'fb.tfm': read(FONTS, 'tfm/adobe/times/ptmr7t.tfm'), 'fb.vf': read(FONTS, 'vf/adobe/times/ptmr7t.vf').replace(b'ptmr8r', b'fc'),
            'fc.tfm': read(FONTS, 'tfm/adobe/times/ptmr8r.tfm'), 'fc.enc': read(FONTS, 'enc/dvips/base/8r.enc'), 'fc.pfb': read(FONTS, 'type1/urw/times/utmr8a.pfb'),
            'fd.tfm': read(FONTS, 'tfm/public/cm/cmr7.tfm'), 'fd.600pk': read(WEB2C, 'tests/cmr10.pk'), 'fe.tfm': read(FONTS, 'tfm/public/cm/cmex10.tfm'),
            'ff.tfm': read(FONTS, 'tfm/adobe/times/ptmr8r.tfm'), 'ff.ttf': read(WEB2C, 'pdftexdir/tests/postV3.ttf'),
            'x.map': b'fa CMR10 <fa.pfb\nfc NimbusRomNo9L-Regu " TeXBase1Encoding ReEncodeFont " <fc.enc <fc.pfb\nff postV3 " TeXBase1Encoding ReEncodeFont " <fc.enc <ff.ttf\n'}


def pictures():
    return {'a.jpg': read(WEB2C, 'tests/1-4.jpg'), 'a.png': read(WEB2C, 'luatexdir/luasocket/test/luasocket.png'), 'a.pdf': read(WEB2C, 'pdftexdir/tests/test-13.pdf'), 'b.pdf': read(WEB2C, 'pdftexdir/tests/test-15.pdf')}


TFM = rb'\tracingonline1 \showboxdepth9 \showboxbreadth99 \font\a=%s \a \showthe\fontdimen2\a \showthe\fontdimen7\a \setbox0\hbox{The office waffle, AVATAR ``fi"--- \char0 \char127 \char200 }\showbox0 \box0 \bye' + b'\n'
MATH = rb'\font\e=fe \textfont3=\e \scriptfont3=\e \scriptscriptfont3=\e $$\left(\matrix{a\cr b\cr c\cr d\cr e}\right)\sqrt{\sum_a^b\int x\over y}\widehat{abc}\big|$$\bye' + b'\n'


def corpus(engine):
    """Name, files, the names of those worth damaging, options."""
    f, p = fonts(), pictures()
    prefix = {'pdftex': rb'\pdfoutput1 \pdfcompresslevel0 \pdfobjcompresslevel0 \pdfmapfile{x.map}', 'luatex': rb'\outputmode1 \pdfextension mapfile{x.map}\pdfvariable compresslevel0 \pdfvariable objcompresslevel0 '}.get(engine, b'')
    for n in ('fa', 'fc', 'fb', 'fd', 'ff'):
        if engine in ('tex', 'euptex', 'xetex', 'xdvipdfmx') and n not in ('fa', 'fd'):
            continue
        yield 'font-' + n, dict(f, **{'x.tex': prefix + TFM % n.encode()}), [k for k in f if k[:3] == n + '.' and (prefix or k.endswith('tfm'))] + (['fc.tfm'] if n == 'fb' else ['x.map'] if n == 'fc' else []), []
    yield 'font-math', dict(f, **{'x.tex': MATH}), ['fe.tfm'], []
    if engine in ('pdftex', 'luatex'):
        use = {'pdftex': rb'\pdfximage{%s}\pdfrefximage\pdflastximage ', 'luatex': rb'\saveimageresource{%s}\useimageresource\lastsavedimageresourceindex '}[engine]
        for n in p:
            yield 'picture-' + n, dict(p, **{'x.tex': prefix.replace(rb'mapfile{x.map}', b'mapline{}') + use % n.encode() + b'\\bye\n'}), [n], []
    if PROGRAMS.get(engine, engine) == 'xetex':
        for n in p:
            if engine == 'xetex' or n[2:] != 'pdf':
                yield 'picture-' + n, dict(p, **{'x.tex': b'\\XeTeX%sfile "%s" \\bye\n' % (b'pdf' if n.endswith('pdf') else b'pic', n.encode())}), [n], []
        otf = {'fo.otf': read(FONTS, 'opentype/public/lm/lmroman10-regular.otf'), 'ff.ttf': f['ff.ttf']}
        for n in otf:
            yield 'font-' + n, dict(otf, **{'x.tex': rb'\font\a="[%s]:smcp,liga,+onum" at 11pt \a \the\XeTeXcountglyphs\a\ \the\XeTeXfonttype\a\ The office waffle 0123, AVATAR \char233 \char"3B1 \bye' % n.encode() + b'\n'}), [n], []
        for k, v in texts('xetex-plain.txt').items():
            if k not in ('dfont', 'pictures'):
                yield 'plain-' + k, dict({n + '.tex': texts('xetex-plain.txt')[n] for n in ('text',)}, **{'x.tex': v}), ['x.tex'], []
        for k, v in list(texts('xetex-latex.txt').items())[::6]:
            yield 'latex-' + k, dict(xetex_files(), **{'x.tex': v}), ['x.tex'], ['-fmt=xelatex']
    if engine == 'pdftex':
        docs = texts('pdftex-plain.txt')
        files = dict({n + '.tex': docs[n] for n in ('para', 'story') if n in docs}, **{'j.jpg': p['a.jpg'], 'p.png': p['a.png'], 'x.pdf': p['a.pdf']})
        for k, v in docs.items():
            yield 'plain-' + k, dict(files, **{'x.tex': v}), ['x.tex'], []
        docs = texts('pdftex-latex.txt')
        files.update({n + '.tex': docs[n] for n in ('para', 'story') if n in docs})
        for k, v in list(docs.items())[::6]:
            yield 'latex-' + k, dict(files, **{'x.tex': v}), ['x.tex'], ['-fmt=pdflatex']
        for s in range(40):
            yield 'random-%d' % s, {'x.tex': pdffuzz.document(s).encode()}, ['x.tex'], []
    if engine == 'euptex':
        for n in sorted(os.listdir(os.path.join(HERE, 'euptex'))):
            if n.endswith('.tex'):
                yield 'euptex-' + n, dict({m: read(HERE, 'euptex', m) for m in os.listdir(os.path.join(HERE, 'euptex')) if not m.endswith('.tex')}, **{'x.tex': read(HERE, 'euptex', n)}), ['x.tex'], []
        import euptex_random
        for s in range(40):
            yield 'random-%d' % s, {'x.tex': euptex_random.Maker(s, 'euptex').document()}, ['x.tex'], []
    if engine == 'luatex':
        for n in os.listdir(os.path.join(HERE, 'luatex-docs')):
            yield 'luatex-' + n, {'x.tex': read(HERE, 'luatex-docs', n)}, ['x.tex'], []
        import luatex_made
        for s in range(60):
            yield 'random-%d' % s, {'x.tex': luatex_made.random_document(s).encode()}, ['x.tex'], []
    for n in ('basic.tex', 'eight.tex', 'hello.tex', 'invalidmu.tex', 'story.tex'):
        if os.path.exists(os.path.join(WEB2C, 'tests', n)):
            yield 'upstream-' + n, {'x.tex': read(WEB2C, 'tests', n)}, ['x.tex'], []
    import tex
    for c in tex.full_cases():
        if not c.get('two_step') and c['prog'] in ('tex', 'pdftex') and '-ini' not in c['args'] and c['files'] and not c.get('fmt') and engine != 'luatex':
            t = [n for n in c['files'] if n in ' '.join(c['args'])]
            if len(t) == 1:
                v = c['files'][t[0]]
                yield 'tex-' + c['name'], {'x.tex': v.encode() if isinstance(v, str) else v}, ['x.tex'], []


def xetex_files():
    p, docs = pictures(), texts('pdftex-latex.txt')
    return dict({n + '.tex': docs[n] for n in ('para', 'story') if n in docs}, **{'j.jpg': p['a.jpg'], 'p.png': p['a.png'], 'x.pdf': p['a.pdf'], 'a.jpg': p['a.jpg'], 'a.png': p['a.png'], 'a.pdf': p['a.pdf']})


def make_formats(program, bin_dir, to):
    for name, ini in FORMATS[program]:
        subprocess.run([os.path.join(bin_dir, program), '-ini', '-interaction=batchmode', '-jobname=' + name, '-progname=' + name, ini], cwd=to, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       check=True, env=dict(os.environ, SOURCE_DATE_EPOCH='1700000000', FORCE_SOURCE_DATE='1'))


HIDDEN = [(rb'(?m)^ *\d+ words of memory out of.*', b'WORDS'), (rb'still untouched: \d+', b'UNTOUCHED'), (rb'(?m)(<to be read again> \n +[\x80-\xff]+)[^\n]*$', rb'\1')]


def job(program, bin_dir, formats, files, args):
    with tempfile.TemporaryDirectory() as top:
        d = os.path.realpath(top)
        for n, data in files.items():
            with open(os.path.join(d, n), 'wb') as f:
                f.write(data)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        e.update(ENV, PATH=run.BINS[0] + ':/usr/bin:/bin', TEXFORMATS=formats + ':')
        limits = [sys.executable, os.path.join(ROOT, 'tools/limited'), '-m', '4', '-f', '0.09', '/bin/sh', '-c', 'exec "$@" 2>.errors', 'sh']
        try:
            r = subprocess.run(limits + [os.path.join(bin_dir, program)] + args, cwd=d, env=e, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return None
        if r.returncode < 0 or r.returncode > 128 or re.search(rb'Error \d\d? \(driver return code\)', r.stdout):  # or its driver
            return None
        errors = os.path.join(d, '.errors')
        if os.path.exists(errors) and b'memory exhausted' in read(errors):
            return None
        got = {'status': b'%d' % r.returncode, 'stdout': r.stdout}
        for base, _, names in os.walk(d):
            for n in names:
                rel = os.path.relpath(os.path.join(base, n), d)
                data = read(base, n)
                if files.get(rel) != data:
                    got[rel] = gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data
        for k, v in got.items():
            v = v.replace(d.encode(), b'WORK').replace(run.BINS[0].encode(), b'BIN').replace(bin_dir.encode(), b'BIN').replace(formats.encode(), b'FORMATS')
            if program == 'luatex': v = luatex.clean(v)
            if program == 'tex': v = re.sub(rb'\d+ [A-Z]{3} 20\d\d \d\d:\d\d$|TeX output 20[\d.:]+', b'NOW', v, flags=re.M)  # Knuth's TeX always tells the time
            if k in ('stdout', '.errors') or k.endswith('.log'):
                for a, b in HIDDEN: v = re.sub(a, b, v)
            got[k] = v
        return got


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('engines', nargs='+')
    ap.add_argument('--bin', default='new')
    ap.add_argument('-n', type=int, default=200)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('-j', type=int, default=6)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--keep', help='a directory for the input and both outputs of what differs')
    o = ap.parse_args()
    bins = [run.BINS[0], os.path.join(ROOT, 'texlive-release/bin', o.bin)]
    for engine in o.engines:
        program = PROGRAMS.get(engine, engine)
        with tempfile.TemporaryDirectory() as top:
            formats = [os.path.join(os.path.realpath(top), n) for n in ('one', 'two')]
            for b, f in zip(bins, formats):
                os.mkdir(f)
                make_formats(program, b, f)
            cases = [c for c in corpus(engine) if o.k in c[0]]
            kinds = {}
            for c in cases: kinds.setdefault(c[0].split('-')[0], []).append(c)
            lines = [l for c in cases for n in c[2] if n == 'x.tex' for l in c[1][n].split(b'\n')[:200]]

            def one(seed):
                r = random.Random('%s %d' % (engine, seed))
                name, files, targets, args = r.choice(kinds[r.choice(sorted(kinds))])
                f = r.choice(targets)
                files = dict(files, **{f: mutate.damaged(r, files[f], lines)})
                args = ([] if any(a.startswith('-fmt') for a in args) else ['-fmt=' + FORMATS[program][0][0]]) + ['-interaction=nonstopmode'] + args + (['-no-pdf'] if engine == 'xetex' else []) + ['x.tex']
                a = job(program, bins[0], formats[0], files, args)
                b = a and job(program, bins[1], formats[1], files, args)
                if o.keep and a != b:
                    for side, data in ('in', files), ('a', a), ('b', b or {}):
                        for n, v in data.items():
                            p = os.path.join(o.keep, '%s-%d' % (engine, seed), side, n)
                            os.makedirs(os.path.dirname(p), exist_ok=True)
                            with open(p, 'wb') as out: out.write(v)
                return seed, name, f, a, b
            lost, bad = 0, []
            with ThreadPoolExecutor(o.j) as pool:
                for seed, name, f, a, b in pool.map(one, range(o.seed, o.seed + o.n)):
                    if a is None: lost += 1; continue
                    if a == b: continue
                    # LuaTeX writes what lies in memory behind a stream that it could not unpack
                    if engine == 'luatex' and name.startswith('picture') and b'\0' * 64 in a.get('x.pdf', b''): lost += 1; continue
                    bad.append(seed)
                    if o.v:
                        b = b or {'status': b'killed'}
                        keys = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
                        print('  %d %s, %s damaged: %s' % (seed, name, f, ' '.join(keys)))
                        k = next((k for k in keys if k.endswith('.log')), keys[0])
                        x, y = (g.get(k, b'(no file)').decode('latin-1').split('\n') for g in (a, b))
                        i = next((i for i, (s, t) in enumerate(zip(x, y)) if s != t), min(len(x), len(y)))
                        print('     %s:%d\n      - %r\n      + %r' % (k, i + 1, '\n'.join(x[i:i + 1])[:200], '\n'.join(y[i:i + 1])[:200]), flush=True)
            print('%-10s %d runs, %d without the original, %d differ: %s' % (engine, o.n, lost, len(bad), ' '.join(map(str, bad[:20]))), flush=True)


if __name__ == '__main__':
    sys.exit(main())
