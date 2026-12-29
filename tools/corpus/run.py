#!/usr/bin/env python3
"""Builds the documents that fetch.py found with latexmk, by the official programs and by ours, and compares.

run.py survey [-j N] [NAME...]      the official programs alone: which documents compile, and how long they are
run.py check [-j N] [-e EDITS] ...  ours against the official ones, file by file; then EDITS changes, after each of which what our
                                    latexmk makes of the last run is compared with what it makes without one
run.py time [NAME...]               how long both take, one document at a time: anew, with nothing to do, after changes
run.py memory [-j N] [NAME...]      one run of pdfTeX or XeTeX by both: how much of TeX's memory each has in use after every page

The documents are by others, so they run in a sandbox: no network, no fonts that macOS would load and ask about, no writing but to a folder of their own, nothing to read in the
home folder but this repository, no latexmkrc. They are copied to build/corpus/work.noindex, which Spotlight leaves alone, always to the same path, as some files name it.
"""
import argparse, concurrent.futures, json, os, random, re, shutil, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'tools/parity'), os.path.join(ROOT, 'tools/corpus')]
import fetch, samepdf
from again import normal

LIVE, WHERE, WORK = ROOT + '/vendor/texlive-full', ROOT + '/vendor/documents', ROOT + '/build/corpus/work.noindex'
OFFICIAL, OURS = 'universal-darwin', os.environ.get('CORPUS_BIN', 'new')      # folders in bin of the installation
for d in (OFFICIAL, OURS):
    if '/' in d or not os.path.exists('%s/bin/%s/pdflatex' % (LIVE, d)): sys.exit('no programs in %s/bin/%s (else the official ones would be compared with themselves)' % (LIVE, d))
# folders for fonts and caches that programs make, with names of the same length, as lines are broken after so many bytes
VAR = {OFFICIAL: '/build/corpus/var-universal-darwin', OURS: '/build/corpus/var-our-own-programs'}
SKIP = re.compile(r'\.(fdb_latexmk|fls|fmt|run\.xml|synctex\(busy\))$|(^|/)\.')
EPOCH = '1790000000'


def profile(w, var):
    return ('(version 1)(allow default)(deny network*)(deny mach-lookup (global-name "com.apple.FontRegistry.FontRegistryUIAgent"))(deny file-write*)(allow file-write* (subpath "%s")(subpath "%s")(subpath "/dev"))'
            '(deny file-read-data (subpath "%s"))(allow file-read-data (subpath "%s"))(deny file-read-data (subpath "%s/build/thesis"))') % (w, var, os.environ['HOME'], ROOT, ROOT)


def chinese():
    """The Chinese fonts that most of these documents ask for are no longer in TeX Live: others under their names."""
    d, fonts = ROOT + '/build/corpus/inputs', LIVE + '/texmf-dist/fonts/truetype/public/arphic-ttf/'
    os.makedirs(d, exist_ok=True)
    for f in ('Song-Regular', 'Song-Bold', 'Hei-Regular', 'Hei-Bold', 'Fang-Regular', 'Kai-Regular'): shutil.copy(fonts + ('gkai00mp.ttf' if f[0] == 'K' else 'gbsn00lp.ttf'), '%s/Fandol%s.otf' % (d, f))


class Document:
    def __init__(self, d):
        self.d, self.name = d, d['name']
        self.w = os.path.join(WORK, self.name)
        self.doc = os.path.join(self.w, 'doc')
        self.here = os.path.join(self.doc, os.path.dirname(d['main']))
        self.job = os.path.splitext(os.path.basename(d['main']))[0]

    def fresh(self):
        shutil.rmtree(self.doc, True)
        shutil.rmtree(self.w + '/.config', True)
        os.makedirs(self.w, exist_ok=True)
        subprocess.run(['cp', '-Rcp', fetch.again(self.d['repo'], self.d['commit']), self.doc], check=True)
        for f, t in self.d.get('write', {}).items():
            with open(os.path.join(self.doc, f), 'w') as o: o.write(t)
        for f, t in self.d.get('copy', {}).items(): shutil.copy(os.path.join(ROOT, t), os.path.join(self.doc, f))
        for top, _, files in os.walk(self.here):        # what an earlier run of its author left would be taken for ours
            for f in files:
                if os.path.splitext(f)[0] == self.job and f.endswith(('.aux', '.bbl', '.log', '.toc', '.lof', '.lot', '.out', '.blg', '.bcf', '.fls', '.fdb_latexmk', '.run.xml', '.synctex.gz', '.pdf', '.idx', '.ind', '.ilg')) and not (f.endswith('.bbl') and not self.d.get('bib', True)):
                    os.remove(os.path.join(top, f))

    def run(self, which, engine, *more, instant=False, timeout=900, command=None):
        """latexmk, or another command, with the programs in `which`: seconds, status, output."""
        var, tmp = ROOT + VAR[which], os.path.join(self.w, 'tmp')
        os.makedirs(var, exist_ok=True); os.makedirs(tmp, exist_ok=True)
        env = {'PATH': '%s/bin/%s:%s/bin/%s:/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin' % (LIVE, which, LIVE, OFFICIAL), 'HOME': self.w, 'TMPDIR': tmp, 'LANG': 'en_US.UTF-8', 'SOURCE_DATE_EPOCH': EPOCH, 'FORCE_SOURCE_DATE': '1',
               'TEXMFVAR': var, 'TEXMFHOME': self.w + '/none', 'TEXMFCONFIG': self.w + '/none', 'XDG_CACHE_HOME': self.w + '/cache', 'max_print_line': '1000', 'TEXINPUTS': '.:%s:%s/tools/corpus/inputs:' % (self.doc, ROOT), 'OPENTYPEFONTS': '.:%s/build/corpus/inputs:' % ROOT, 'BIBINPUTS': '.:%s:' % self.doc}
        if not instant: env['TEX_INSTANT'] = ''
        if 'TEX_INSTANT_WHY' in os.environ: env['TEX_INSTANT_WHY'] = '1'
        if which == OFFICIAL: env.pop('TEX_INSTANT', None)
        flag = {'pdflatex': '-pdf', 'xelatex': '-xelatex', 'lualatex': '-lualatex'}[engine]
        a = ['/usr/bin/sandbox-exec', '-p', profile(self.w, var)] + (command or ['latexmk', '-norc', '-f', '-interaction=nonstopmode', '-synctex=1', flag, *more, os.path.basename(self.d['main'])])
        out = os.path.join(self.w, 'terminal')
        with open(out, 'wb') as o:
            t = time.time()
            p = subprocess.Popen(a, cwd=self.here, env=env, stdin=subprocess.DEVNULL, stdout=o, stderr=subprocess.STDOUT, start_new_session=True)
            try: status = p.wait(timeout)
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait(); status = 'timeout'
            t = time.time() - t
        return t, status, open(out, errors='replace').read()

    def pages(self):
        try: s = open(os.path.join(self.here, self.job + '.log'), errors='replace').read()
        except OSError: return 0, 0, ''
        m = re.findall(r'Output written on [^(]*\((\d+) pages?', s.replace('\n', ' ') if 'Output written on' not in s else s)
        return int(m[-1]) if m else 0, len(re.findall(r'^! ', s, re.M)), next(iter(re.findall(r'^! .*(?:\n.*)?', s, re.M)), '')

    def written(self, src=None):
        """What the runs made or changed: name -> bytes."""
        out, last, src = {}, src, src or os.path.join(WHERE, self.d['repo'].replace('/', '__'))
        for top, dirs, files in os.walk(self.doc):
            for f in files:
                p = os.path.join(top, f); r = os.path.relpath(p, self.doc)
                if SKIP.search(r): continue
                s = os.path.join(src, r)
                if os.path.exists(s) and os.path.getsize(s) == os.path.getsize(p) and os.path.getmtime(s) == os.path.getmtime(p): continue
                out[r] = open(p, 'rb').read()
                # what another program would only have written once more may be left as it is
                if last and os.path.exists(s) and out[r] == open(s, 'rb').read(): del out[r]
        for top, dirs, files in os.walk(last) if last else ():
            for f in files:
                r = os.path.relpath(os.path.join(top, f), last)
                if not SKIP.search(r) and not os.path.lexists(os.path.join(self.doc, r)): out[r] = b'removed'
        return out


def programs(out): return re.findall(r"^Running '([\w-]+)", out, re.M)


def tidy(name, data):
    if data == b'removed': return data
    data = normal(name, data).replace(VAR[OFFICIAL].encode(), VAR[OURS].encode())
    if name.endswith('.log'):
        data = re.sub(rb'(?m)^This is .*$|^restricted .write18 enabled\.$', b'', data)
        data = re.sub(rb'(?m)^\s*\d+ (of|for|strings|string|words|hyphenation|multiletter|named|PDF|compressed).*$', b'', data)
    if name.endswith(('.blg', '.ilg')):
        data = re.sub(rb'\[\d+\] ', b'[] ', data)
        data = re.sub(rb' at /\S+/Biber/[\w/]+\.pm line \d+\.$', b'', data, flags=re.M)     # where the Perl code stood
        data = re.sub(rb'(?m)^.*(biber-[\w.]+|cache|TMPDIR|bblcache|=== .* ===|Overriding locale).*$', b'', data)
    return data


def compare(x, y, exact=True, src=None):
    """The files that differ, each with a word about how; a file that only one of them changed is compared with what it was in `src`."""
    out, same = [], set()
    for a, b in ((x, y), (y, x)) if src else ():
        for n in set(a) - set(b):
            if os.path.isfile(os.path.join(src, n)): b[n] = open(os.path.join(src, n), 'rb').read()
    for n in sorted(set(x) | set(y), key=lambda n: (not n.endswith('.pdf'), n)):
        if n not in x or n not in y: out.append(n + ': only ' + ('the first' if n in x else 'the second')); continue
        if x[n] == y[n]: continue
        if not exact and n.endswith('missfont.log'): continue        # every run adds to it, and there are fewer
        if n.endswith('.pdf'):
            # the original computes places in what \pdfsetmatrix turned from sizes that were never set
            d = samepdf.differs(x[n], y[n], exact)
            if d: out.append(n + ': ' + d[:300])
            else:
                same.add(n[:-4])
                if exact and samepdf.differs(x[n], y[n]) is None: out.append(n + ': other numbers of objects, or other bits after the rows of a picture')
            continue
        # moves may be written in another way: what is made of them counts
        if n.endswith('.xdv') and not exact and (n[:-4] in same or (src or n[:-3] + 'pdf' in x) and x.get(n[:-3] + 'pdf') == y.get(n[:-3] + 'pdf')): continue
        a, b = tidy(n, x[n]), tidy(n, y[n])
        if not exact and n.endswith('.aux'): a, b = (re.sub(rb'\b\d+ 0 R\b', b'0 0 R', z) for z in (a, b))      # packages note objects of the PDF file there
        a, b = a.split(b'\n'), b.split(b'\n')
        if a == b: continue
        i = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
        out.append('%s: line %d: %r and %r' % (n, i + 1, a[i:i + 1][:1] and a[i][:150], b[i:i + 1][:1] and b[i][:150]))
    return out


def survey(doc, o):
    d, best = doc.d, None
    for e in dict.fromkeys([d['engine'], 'pdflatex', 'xelatex', 'lualatex']):
        doc.fresh()
        t, status, out = doc.run(OFFICIAL, e, timeout=o.timeout)
        pages, errors, first = doc.pages()
        r = {'engine': e, 'pages': pages, 'errors': errors, 'first': first[:200], 'status': status, 'seconds': round(t, 2), 'programs': programs(out)}
        if best is None or r['pages'] > 1.2 * best['pages']: best = r
        if pages > 30 and errors < 30 or pages >= 80 or status == 'timeout' or not re.search(r'fontspec|XeTeX|LuaTeX|xelatex|lualatex|Unicode character|pdf[lL]a[tT]e[xX]|font .* not loadable|Emergency stop|undefined', first + out[-4000:]): break
    if not o.keep: shutil.rmtree(doc.w, True)
    return best


def change(r, doc, files, k, undo):
    """Changes a source file; tells where."""
    if k == 'undo' and undo:
        f, s = undo.pop(); open(f, 'wb').write(s); return os.path.relpath(f, doc.doc)
    for _ in range(200):
        f = r.choice(files); was = open(f, 'rb').read()
        s = was.decode('utf-8', 'surrogateescape'); L = s.split('\n')
        begin = next((i for i, l in enumerate(L) if '\\begin{document}' in l), -1)
        c = [i for i, l in enumerate(L) if i > begin and re.match(r'[A-Z][a-z]+ [a-z]+ [a-z ,]+', l) and len(l) > 60]
        if not c: continue
        i = r.choice(c)
        if k == 'word': W = L[i].split(' '); W[1] += 's'; L[i] = ' '.join(W)
        elif k == 'sentence': L[i] += ' This is one more sentence with quite a few words in it that says very little.'
        elif k == 'paragraph': L.insert(i, 'A new paragraph ' + 'with quite a few words in it ' * 8 + '.\n')
        elif k == 'section': L.insert(i, '\\section{Another section}\n')
        elif k == 'label': L.insert(i, '\\label{new%d}' % r.randrange(10**6))
        elif k == 'math': L[i] += ' Here $x_{%d}+\\alpha^{%d}$ is small.' % (r.randrange(9), r.randrange(9))
        elif k == 'ref':
            m = re.findall(r'\\label\{([^}#\\]*)\}', s)
            if not m: continue
            L[i] += ' See~\\ref{%s}.' % r.choice(m)
        elif k == 'cite':
            m = re.findall(r'\\(?:text|paren|auto)?cite\w*\{([^}, #\\]+)', s)
            if not m: continue
            L[i] += ' See \\cite{%s}.' % r.choice(m)
        else: continue
        undo.append((f, was)); open(f, 'wb').write('\n'.join(L).encode('utf-8', 'surrogateescape'))
        return '%s:%d' % (os.path.relpath(f, doc.doc), i + 1)
    return None


def sources(doc):
    """The .tex files the last run read, by the list of them that latexmk keeps."""
    out = []
    for l in open(os.path.join(doc.here, doc.job + '.fls'), errors='replace'):
        if l.startswith('INPUT ') and l.strip().endswith(('.tex', '.ltx')):
            p = os.path.normpath(os.path.join(doc.here, l[6:].strip()))
            if p.startswith(doc.doc + '/') and p not in out: out.append(p)
    return out


KINDS = 'word sentence paragraph section label ref cite math undo'.split()


def keep(doc, tag, x, y, bad):
    for l in bad:
        n = l.split(':')[0]
        for side, z in (('a', x), ('b', y)):
            if n in z:
                p = os.path.join(doc.w, 'bad', tag, side, n); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(z[n])


def check(doc, o):
    res, e = {'bad': []}, doc.d['engine']
    shutil.rmtree(doc.w, True)
    def note(what, x, y, exact=True, more=(), src=None):
        bad = list(more) + compare(x, y, exact, src)
        if bad: keep(doc, what.split()[0], x, y, bad); res['bad'].append([what, bad[:12]])
    def total(which, instant):
        doc.fresh(); t, s, out = doc.run(which, e, instant=instant); return doc.written(), t, s, out
    a, res['official'], sa, oa = total(OFFICIAL, False)
    open(doc.w + '/official.out', 'w').write(oa)
    res['pages'] = doc.pages()[0]
    b, res['plain'], sb, ob = total(OURS, False)
    open(doc.w + '/ours.out', 'w').write(ob)
    way = lambda s, t, p, q: ['%s: %s and %s' % x for x in (('status', s, t), ('programs', ' '.join(p), ' '.join(q))) if x[1] != x[2]]
    note('official', a, b, True, way(sa, sb, programs(oa), programs(ob)))
    del a
    c, res['anew'], sc, oc = total(OURS, True)
    note('instant', b, c, False, way(sb, sc, [], []))
    r, undo, files = random.Random(o.seed), [], sources(doc)
    src = os.path.join(doc.w, 'before')
    for i in range(o.edits if files else 0):
        k = KINDS[i % len(KINDS)]
        shutil.rmtree(src, True)
        where = change(r, doc, files, k, undo)
        if not where: continue
        # both begin with the same files, at the same path
        subprocess.run(['cp', '-Rcp', doc.doc, src], check=True)
        t, s, out = doc.run(OURS, e, instant=True)
        y = doc.written(src)
        done = os.path.join(doc.w, 'done'); shutil.rmtree(done, True)
        os.rename(doc.doc, done); subprocess.run(['cp', '-Rcp', src, doc.doc], check=True)
        u, v, out2 = doc.run(OURS, e)
        x = doc.written(src)
        res.setdefault('edits', []).append([k, where, round(t, 3), round(u, 3)])
        note('edit-%d %s %s' % (i, k, where), x, y, False, way(v, s, [], []), src)
        shutil.rmtree(doc.doc); os.rename(done, doc.doc)
    shutil.rmtree(src, True); shutil.rmtree(doc.w + '/cache', True)
    if not res['bad'] and not o.keep: shutil.rmtree(doc.w, True)
    return res


def timing(doc, o):
    res, e = {}, doc.d['engine']
    for which in (OFFICIAL, OURS):
        shutil.rmtree(doc.w, True); doc.fresh(); r, undo = random.Random(o.seed), []
        out = res[which] = {'clean': [doc.run(which, e, instant=True)[0]]}
        files = sources(doc)
        out['nothing'] = [doc.run(which, e, instant=True)[0] for _ in range(1 if which == OFFICIAL else 3)]
        for i in range(o.edits):
            k = KINDS[i % len(KINDS)]
            if not change(r, doc, files, k, undo): continue
            time.sleep(0.05)
            out.setdefault(k, []).append(doc.run(which, e, instant=True)[0])
    if not o.keep: shutil.rmtree(doc.w, True)
    return res


def memory(doc, o):
    """What `\\tracingstats=2` tells: ours may be off by a few words, but not by more with every page."""
    e, used = doc.d['engine'], []
    if e == 'lualatex': return {'bad': []}
    for which in (OFFICIAL, OURS):
        shutil.rmtree(doc.w, True); doc.fresh()
        doc.run(which, e, command=[e, *(['-no-pdf'] if e == 'xelatex' else []), '-interaction=nonstopmode', '\\tracingstats=2 \\input{%s}' % doc.job], timeout=o.timeout)
        log = open(os.path.join(doc.here, doc.job + '.log'), 'rb').read()
        used.append([tuple(map(int, m)) for m in re.findall(rb'after: (-?\d+)&(-?\d+); still untouched: (\d+)', log.replace(b'\n', b''))])
    if not o.keep: shutil.rmtree(doc.w, True)
    (a, b), out = used, {'pages': len(used[0]), 'bad': []}
    if len(a) != len(b): out['bad'].append(['pages', [str(len(a)), str(len(b))]])
    if a and b:
        x, y = a[min(len(a), len(b)) - 1], b[min(len(a), len(b)) - 1]
        out['more'] = [y[0] - x[0], y[1] - x[1], x[2] - y[2]]
        if out['more'][0] > 300 or out['more'][1] > 300 or out['more'][2] > 50000: out['bad'].append(['more', [' '.join(map(str, out['more']))]])
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('what', choices=['survey', 'check', 'time', 'memory']); p.add_argument('names', nargs='*')
    p.add_argument('-j', type=int, default=6); p.add_argument('-e', '--edits', type=int, default=9); p.add_argument('--seed', type=int, default=1)
    p.add_argument('--keep', action='store_true'); p.add_argument('--again', action='store_true', help='also what has a result already'); p.add_argument('--timeout', type=int, default=900)
    p.add_argument('--list', default=ROOT + '/tools/corpus/documents.json', help='what fetch.py wrote; by default the documents of at least 60 pages that were found, at the commits they had'); p.add_argument('-o'); p.add_argument('--least', type=int, default=0, help='pages')
    o = p.parse_args()
    docs = [d for d in json.load(open(o.list)) if d.get('pages', 1) >= o.least]
    path = o.o or '%s/build/corpus/%s.json' % (ROOT, o.what)
    done = json.load(open(path)) if os.path.exists(path) else {}
    want = [d for d in docs if (any(n in d['name'] for n in o.names) if o.names else True) and (o.again or o.names or d['name'] not in done)]
    if o.what == 'memory': globals()['WORK'] = ROOT + '/build/corpus/memory.noindex'
    act = {'survey': survey, 'check': check, 'time': timing, 'memory': memory}[o.what]
    print(len(want), 'documents, ours is', OURS, flush=True)
    os.makedirs(WORK, exist_ok=True); chinese()
    with concurrent.futures.ProcessPoolExecutor(1 if o.what == 'time' else o.j) as pool:
        jobs = {pool.submit(act, Document(d), o): d['name'] for d in want}
        for i, j in enumerate(concurrent.futures.as_completed(jobs)):
            n = jobs[j]
            try: r = j.result()
            except Exception as e: r = {'failed': repr(e)[:300]}
            done[n] = r
            json.dump(done, open(path + '.new', 'w'), indent=0, ensure_ascii=False); os.rename(path + '.new', path)
            if o.what == 'survey' and 'pages' in r: s = '%s, %d pages, %d errors, %s, %.1f s %s' % (r['engine'], r['pages'], r['errors'], r['status'], r['seconds'], r['first'][:90].replace('\n', ' ') if r['errors'] else '')
            elif o.what == 'check' and 'bad' in r:
                s = '%d pages, %.1f s, ours %.1f and %.1f s, edits %s%s' % (r['pages'], r['official'], r['plain'], r['anew'], ' '.join('%s %.2f/%.2f' % (x[0], x[2], x[3]) for x in r.get('edits', [])), ''.join('\n    BAD %s: %s' % (w, ' | '.join(b[:3])[:500]) for w, b in r['bad']))
            elif o.what == 'time' and OURS in r: s = ', '.join('%s %.2f -> %.3f' % (k, min(r[OFFICIAL][k]), sorted(v)[len(v) // 2]) for k, v in r[OURS].items() if k in r[OFFICIAL])
            else: s = json.dumps(r)
            print('%d/%d %s: %s' % (i + 1, len(want), n, s), flush=True)


if __name__ == '__main__':
    main()
