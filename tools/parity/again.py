#!/usr/bin/env python3
"""Whether a TeX that goes on from its last run (`TEX_INSTANT`) writes what one that begins anew does.

again.py [--bin DIR] [--engine pdflatex|xelatex] [-n EDITS] [--seed N] [--keep] [--stop]
Makes a document of several files, changes it at random, and after each change runs both until nothing changes: every
file they write is compared, a PDF file without the numbers of its objects and fonts, a log without its statistics.
"""
import argparse, gzip, os, random, re, shutil, struct, subprocess, sys, tempfile, time, zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import samepdf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, 'texlive-release/bin')
WORDS = '''the of a to is in that for with as on be are by this which from it at an or not we have can all one two if some each
space field theory number point group order line curve form small large other result section proof case value simple general function between
equation following consider system model surface limit linear complex constant given boundary integral example structure difference particular
representation construction approximation correspondence nevertheless configuration transformation independent'''.split()
HEAD = r'''\documentclass[11pt]{report}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amsthm,graphicx,microtype,xcolor}
%% settings
\usepackage[colorlinks]{hyperref}
\newtheorem{thm}{Theorem}[chapter]
\begin{document}
\title{A document} \author{Nobody} \maketitle
\tableofcontents \listoffigures
'''


# what some of the documents have more of
MORE = {
    'tikz': '\\usepackage{tikz}', 'booktabs': '\\usepackage{booktabs}', 'siunitx': '\\usepackage{siunitx}', 'listings': '\\usepackage{listings}', 'longtable': '\\usepackage{longtable}',
    'caption': '\\usepackage{caption}', 'enumitem': '\\usepackage{enumitem}', 'lmodern': '\\usepackage{lmodern}', 'makeidx': '\\usepackage{makeidx}\\makeindex', 'marginpar': '', 'twocolumn': '', 'image': '', 'verbatim': '',
    'macros': r'\def\one{first}\def\two{second}\def\three{third}\let\four=x\count200=1 \count201=1 \toks200={}', 'plain macros': r'\protected\def\one{word}\edef\two{\one}\let\three=\two\def\four{}\count200=5 \count201=7 \toks200={x}'}


def sentence(r):
    w = [r.choice(WORDS) for _ in range(r.randrange(5, 25))]
    w[0] = w[0].capitalize()
    for i in range(len(w)):
        k = r.randrange(60)
        if k == 0: w[i] = '\\emph{%s}' % w[i]
        elif k == 1: w[i] = '\\textbf{%s}' % w[i]
        elif k == 2: w[i] = '$x_{%d}+\\alpha^{%d}$' % (r.randrange(9), r.randrange(9))
        elif k == 3: w[i] = '\\texttt{%s}' % w[i]
    return ' '.join(w) + '.'


def paragraph(r):
    out = '\n'.join(sentence(r) for _ in range(r.randrange(2, 9)))
    if not r.randrange(5): out += '\\footnote{%s}' % sentence(r)
    return out + '\n'


def image(r):
    """A PNG file."""
    w, h = r.randrange(5, 60), r.randrange(5, 60)
    rows = b''.join(b'\0' + bytes(r.randrange(256) for _ in range(3 * w)) for _ in range(h))
    part = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    return b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + part(b'IDAT', zlib.compress(rows)) + part(b'IEND', b'')


def macros(r):
    """Definitions, for good or only in a group, and what comes of them."""
    a, b = r.choice(['one', 'two', 'three', 'four']), r.choice(['one', 'two', 'three', 'four'])
    s = r.choice([
        '\\def\\A{W}', '\\protected\\def\\A{W}', '\\long\\def\\A{W}', '\\edef\\A{W}', '\\let\\A=\\relax', '\\let\\A=y', '\\expandafter\\def\\csname A\\endcsname{W}', '\\edef\\five{\\B}\\def\\B{W}\\five',
        '\\begingroup\\def\\A{W}\nP\n(\\A)\nP\n\\endgroup (\\A)', '{\\let\\A=\\B\nP\n\\global\\def\\A{W}(\\A)}(\\A)', '{\\let\\A=\\B\n\nP\n}(\\A)', '\\ifx\\A\\B yes\\else no\\fi', '(\\A, \\B)', '(\\meaning\\A)',
        '\\advance\\count200 by 1 \\number\\count200', '\\count201=\\count200', '{\\count201=9\n\nP\n\\number\\count201}\\number\\count201', '\\toks200=\\expandafter{\\the\\toks200 W}', '\\the\\toks200',
        '\\setbox200=\\hbox{W}', '{\\setbox200=\\hbox{\\A}\nP\n\\box200}\\copy200', '\\copy200', '{\\undefined\\count200=3 }' if not r.randrange(9) else '%', '\\write-1{\\A}', '\\begin{itemize}\\def\\A{W}\n\\item P\n\\item (\\A)\n\\end{itemize}(\\A)'])
    return re.sub(r'\bP\b', lambda _: paragraph(r), s.replace('\\A', '\\' + a).replace('\\B', '\\' + b).replace('csname A', 'csname ' + a).replace('W', r.choice(WORDS))) + '\n'


def rare(r, labels, has):
    """A piece of text that needs one of the packages."""
    k = r.choice(has)
    if k == 'tikz': return '\\begin{tikzpicture}\n\\draw[->,thick] (0,0) -- (%d,1) node[right] {$x_%d$};\n\\fill[red!%d] (1,1) circle (3pt);\n\\end{tikzpicture}\n' % (r.randrange(1, 6), r.randrange(9), r.randrange(99))
    if k == 'booktabs': return '\\begin{table}\n\\caption{%s}\n\\begin{tabular}{lr}\\toprule\na & %d \\\\ \\midrule\nb & %d \\\\ \\bottomrule\n\\end{tabular}\n\\end{table}\n' % (sentence(r), r.randrange(99), r.randrange(99))
    if k == 'siunitx': return sentence(r) + ' It is \\SI{%d.%d}{\\kilo\\gram\\per\\second}.\n' % (r.randrange(99), r.randrange(99))
    if k == 'listings': return '\\begin{lstlisting}[language=C]\nint f(int x) { return x + %d; } // %s\n\\end{lstlisting}\n' % (r.randrange(99), r.choice(WORDS))
    if k == 'longtable': return '\\begin{longtable}{lr}\n%s\\end{longtable}\n' % ''.join('%s & %d \\\\\n' % (r.choice(WORDS), r.randrange(999)) for _ in range(r.randrange(5, 60)))
    if k == 'enumitem': return '\\begin{enumerate}[label=(\\alph*)]\n\\item %s\n\\item %s\n\\end{enumerate}\n' % (sentence(r), sentence(r))
    if k == 'makeidx': return sentence(r) + '\\index{%s}\n' % r.choice(WORDS)
    if k == 'marginpar': return sentence(r) + '\\marginpar{%s}\n' % r.choice(WORDS)
    if k == 'image': return '\\begin{figure}\\includegraphics[width=%dpt]{image%d}\\caption{%s}\\end{figure}\n' % (r.randrange(20, 200), r.randrange(3), sentence(r))
    if k in ('macros', 'plain macros'): return macros(r)
    if k == 'verbatim': return '\\begin{verbatim}\n%s\n  \\x{}%%$\n\\end{verbatim}\n' % sentence(r)
    return paragraph(r)


def something(r, labels, has=()):
    """A piece of text of any kind."""
    if has and not r.randrange(6): return rare(r, labels, has)
    k = r.randrange(12)
    if k == 0:
        labels.append('eq%d' % len(labels))
        return '\\begin{equation}\\label{%s}\n\\int_0^{%d} f(x)\\,dx = \\frac{%d}{\\sqrt{y+1}}\n\\end{equation}\n' % (labels[-1], r.randrange(99), r.randrange(99))
    if k == 1:
        labels.append('fig%d' % len(labels))
        return '\\begin{figure}[%s]\\centering\\rule{%dpt}{%dpt}\\caption{%s}\\label{%s}\\end{figure}\n' % (r.choice(['t', 'htbp', 'b']), r.randrange(50, 300), r.randrange(20, 150), sentence(r), labels[-1])
    if k == 2: return '\\begin{itemize}\n' + ''.join('\\item %s\n' % sentence(r) for _ in range(r.randrange(2, 6))) + '\\end{itemize}\n'
    if k == 3: return '\\begin{thm}\n%s\n\\end{thm}\n\\begin{proof}\n%s\\end{proof}\n' % (sentence(r), paragraph(r))
    if k == 4 and labels: return sentence(r) + ' See \\ref{%s} on page~\\pageref{%s}.\n' % (r.choice(labels), r.choice(labels))
    if k == 5: return sentence(r) + ' As in \\cite{b%d}.\n' % r.randrange(12)
    if k == 6: return '\\begin{tabular}{l|r}\n%s\\end{tabular}\n' % ''.join('%s & %d \\\\\n' % (r.choice(WORDS), r.randrange(999)) for _ in range(4))
    return paragraph(r)


def document(r):
    has = [k for k in MORE if not r.randrange(3)]
    files, labels, main = {}, [], HEAD.replace('%% settings', ''.join(MORE[k] + '\n' for k in has if MORE[k]) + '%% settings')
    if 'twocolumn' in has: main = main.replace('[11pt]', '[11pt,twocolumn]')
    if 'image' in has:
        for i in range(3): files['image%d.png' % i] = image(r)
    for c in range(5):
        t = '\\chapter{%s}\\label{ch%d}\n' % (sentence(r)[:-1].replace('$', ''), c)
        labels.append('ch%d' % c)
        for s in range(r.randrange(3, 7)):
            labels.append('s%d-%d' % (c, s))
            t += '\\section{%s}\\label{%s}\n' % (' '.join(r.choice(WORDS) for _ in range(4)), labels[-1])
            t += '\n'.join(something(r, labels, has) for _ in range(r.randrange(8, 20)))
        files['part%d.tex' % c] = t
        main += '\\%s{part%d}\n' % (('include', 'input')[c % 2], c)
    main += '\\begin{thebibliography}{99}\n' + ''.join('\\bibitem{b%d} %s\n' % (i, sentence(r)) for i in range(12)) + '\\end{thebibliography}\n\\end{document}\n'
    files['doc.tex'] = main
    return files, labels, has


def edit(r, where, labels, has, undo):
    """Changes one of the files, and tells how. `undo` gets what the file was."""
    if undo and undo[-1][2] or undo and not r.randrange(8):
        name, was, _ = undo.pop()
        open(os.path.join(where, name), 'wb').write(was)
        return 'undone in ' + name
    kind = r.choice('word word cut paragraph section label ref cite lines something something remove error setting move fatal open package image macro macro'.split())
    if kind == 'macro' and not {'macros', 'plain macros'} & set(has): kind = 'word'
    if kind == 'image' and 'image' not in has: kind = 'word'
    if kind == 'image':
        name = 'image%d.png' % r.randrange(3)
        open(os.path.join(where, name), 'wb').write(image(r))
        return 'image in ' + name
    name = 'doc.tex' if kind in ('setting', 'package') else 'part%d.tex' % r.randrange(5)
    path = os.path.join(where, name)
    was = open(path, 'rb').read()
    undo.append((name, was, kind in ('fatal', 'open')))
    lines = was.decode().split('\n')
    plain = [i for i, l in enumerate(lines) if re.match(r'[A-Z][a-z]* [^\\]*\.$', l)]
    i = r.choice(plain) if plain else len(lines) - 1
    if kind == 'word': lines[i] = lines[i].replace(' ', ' indeed ', 1)
    elif kind == 'cut': lines[i] = lines[i].replace(' ', '', 1)
    elif kind == 'paragraph': lines[i:i] = ['', paragraph(r)]
    elif kind == 'section': lines[i:i] = ['', '\\section{Another %s}' % r.choice(WORDS)]
    elif kind == 'label': labels.append('new%d' % len(labels)); lines[i] += '\\label{%s}' % labels[-1]
    elif kind == 'ref': lines[i] += ' See \\ref{%s}.' % r.choice(labels + ['nothing'])
    elif kind == 'cite': lines[i] += ' See \\cite{b%d}.' % r.randrange(14)
    elif kind == 'lines': lines[i] = lines[i].replace(' ', '\n' * r.randrange(1, 2) , 1)
    elif kind == 'macro': lines[i:i] = [macros(r)]
    elif kind == 'something': lines[i:i] = ['', something(r, labels, has)]
    elif kind == 'remove': del lines[i]
    elif kind == 'error': lines[i] += ' \\undefinedthing'
    elif kind == 'fatal': lines[i] += r.choice([' \\input{no-such-file}', ' \\csname end\\endcsname', ' \\setbox0=\\vbox{\\openin1=x \\read-1 to\\x}'])
    elif kind == 'open': lines[i] += r.choice([' {', ' \\begin{itemize}', ' $x', ' \\emph{', ' }', ' \\fi', ' \\iffalse'])
    elif kind == 'move':
        j = r.choice(plain) if plain else 0
        lines[i], lines[j] = lines[j], lines[i]
    elif kind == 'package':
        i = lines.index('%% settings')
        lines[i:i] = [r.choice([MORE[k] for k in MORE if MORE[k] and MORE[k] not in lines] or ['%'])]
    else:
        i = lines.index('%% settings') + 1
        lines[i:i] = [r.choice(['% nothing', '\\widowpenalty=%d' % r.randrange(9999), '\\newcommand{\\new%s}{x}' % ''.join(r.choice('abcdefgh') for _ in range(8))])]
    open(path, 'w').write('\n'.join(lines))
    return '%s in %s, line %d' % (kind, name, i + 1)


def normal(name, data):
    if name.endswith('.log') or name == 'terminal':
        data = re.sub(rb'(?m)^ \d+ (strings? out|string characters out|words of|PDF objects|compressed objects|named dest|words of extra|multiletter|hyphenation).*$', b'', data)
        data = re.sub(rb'(?m)^ \d+i,\d+n.*$', b'', data)
        data = re.sub(rb'id=\s*\d+', b'id=N', data)
        # luaotfload goes through its tables in a random order, and how much memory that takes depends on it
        data = re.sub(rb'(fonts using )\d+( bytes)', rb'\1N\2', data)
        data = re.sub(rb'(pages?, )\d+( bytes)?', rb'\1N', data)
    if name.endswith('.synctex.gz'):
        # forms go by the numbers of their objects, which counts in the numbers of bytes too
        data = gzip.decompress(data)
        return re.sub(rb'(?m)^([<f!])\d+', rb'\1N', data) if re.search(rb'(?m)^f\d', data) else data
    if name.endswith('.gz'): return gzip.decompress(data)
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--bin', default='new')
    p.add_argument('--engine', default='pdflatex', choices=['pdflatex', 'xelatex'])
    p.add_argument('-n', type=int, default=20)
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--keep', action='store_true')
    p.add_argument('--stop', action='store_true', help='stop at the first difference; what was kept before that run is in cache-before, the files are in files-before')
    o = p.parse_args()
    formats = os.path.join(ROOT, 'build/again/formats', o.bin)
    new = os.path.join(BIN, o.bin)
    env = {'PATH': ':'.join([new, os.path.join(BIN, 'universal-darwin'), '/usr/bin', '/bin']), 'HOME': os.environ['HOME'], 'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LANG': 'en_US.UTF-8'}
    engine = 'pdftex' if o.engine == 'pdflatex' else 'xetex'
    os.makedirs(formats, exist_ok=True)
    fmt = os.path.join(formats, o.engine + '.fmt')
    if not os.path.exists(fmt) or os.path.getmtime(fmt) < os.path.getmtime(os.path.join(new, engine)):
        with tempfile.TemporaryDirectory(dir=formats) as d:
            subprocess.run([engine, '-ini', '-etex', '-interaction=batchmode', '-jobname=' + o.engine, o.engine + '.ini'], cwd=d, env=env, stdout=subprocess.DEVNULL, check=True)
            os.rename(os.path.join(d, o.engine + '.fmt'), fmt)
    env['TEXFORMATS'] = formats + ':'
    r = random.Random(o.seed)
    top = tempfile.mkdtemp(prefix='again-', dir=os.path.join(ROOT, 'build'))
    a, cache = os.path.join(top, 'd'), os.path.join(top, 'cache')
    os.makedirs(a)
    files, labels, has = document(r)
    undo = []
    for n, t in files.items(): open(os.path.join(a, n), 'wb').write(t if isinstance(t, bytes) else t.encode())
    command = [o.engine] + (['-no-pdf'] if o.engine == 'xelatex' else []) + ['-interaction=nonstopmode', '-synctex=1'] + (['-output-directory=out'] if has[:1] == ['booktabs'] else []) + ['doc']
    out = os.path.join(a, 'out') if '-output-directory=out' in command else a
    os.makedirs(out, exist_ok=True)

    def written(): return {n: open(os.path.join(out, n), 'rb').read() for n in sorted(os.listdir(out)) if not n.endswith(('.tex', '.png')) and n != 'out'}

    def run(before, more):
        for n in written(): os.remove(os.path.join(out, n))
        for n, d in before.items(): open(os.path.join(out, n), 'wb').write(d)
        t = time.time()
        q = subprocess.run(command, cwd=a, env=dict(env, **more), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        t = time.time() - t
        now = written()
        now['terminal'], now['status'] = q.stdout, b'%d' % q.returncode
        return now, t

    bad, before, times = 0, {}, []
    for step in range(o.n + 1):
        what = edit(r, a, labels, has, undo) if step else 'the first run'
        sources = {n: open(os.path.join(a, n), 'rb').read() for n in os.listdir(a) if n.endswith(('.tex', '.png'))}
        for pass_ in range(5):
            stride = str(r.choice([2, 5, 20, 40]) * 1000000)
            x, tx = run(before, {})
            if o.stop:
                old = os.path.join(top, 'cache-before')
                shutil.rmtree(old, ignore_errors=True)
                if os.path.isdir(cache): subprocess.run(['cp', '-Rc', cache, old], check=True)
            y, ty = run(before, {'TEX_INSTANT': cache, 'TEX_INSTANT_STRIDE': stride})
            wrong = [n for n in sorted(set(x) | set(y)) if x.get(n) != y.get(n) and (n not in x or n not in y or normal(n, x[n]) != normal(n, y[n]))]
            tell = ''
            if 'doc.pdf' in wrong and 'doc.pdf' in x and 'doc.pdf' in y:
                tell = samepdf.differs(x['doc.pdf'], y['doc.pdf'])
                if tell is None: wrong.remove('doc.pdf'); tell = ''
            if 'doc.xdv' in wrong and 'doc.xdv' in x and 'doc.xdv' in y:
                # moves may be written in another way: what is made of them counts
                pdf = []
                for z in (x, y):
                    f = os.path.join(top, 'z.xdv')
                    open(f, 'wb').write(z['doc.xdv'])
                    subprocess.run(['xdvipdfmx', '-q', '-o', f + '.pdf', f], env=env, stderr=subprocess.DEVNULL)
                    pdf.append(open(f + '.pdf', 'rb').read())
                if pdf[0] == pdf[1]: wrong.remove('doc.xdv')
            if pass_ == 0 and step: times.append((ty, tx))
            if wrong:
                bad += 1
                print('%d (%s), pass %d: %s differ %s' % (step, what, pass_ + 1, ', '.join(wrong), tell))
                for n in wrong:
                    for side, z in (('plain', x), ('again', y)):
                        if n in z: open(os.path.join(top, '%d-%d-%s-%s' % (step, pass_, side, n)), 'wb').write(z[n])
            if wrong and o.stop:
                shutil.rmtree(a)
                os.makedirs(out)
                for n, t in sources.items(): open(os.path.join(a, n), 'wb').write(t)
                for n, d in before.items(): open(os.path.join(out, n), 'wb').write(d)
                sys.exit('stopped; stride %s; %s' % (stride, top))
            same = all(x.get(n) == before.get(n) for n in ('doc.aux', 'doc.toc', 'doc.lof', 'doc.out', *('part%d.aux' % i for i in range(5))))
            before = {n: d for n, d in y.items() if n not in ('terminal', 'status')}
            if same: break
    times.sort()
    middle = times[len(times) // 2] if times else (0, 0)
    print('%s%s, seed %d: %d edits, %d runs differ; %.0f ms after an edit, %.0f ms anew' % (o.engine, ' to a directory' if out != a else '', o.seed, o.n, bad, 1000 * middle[0], 1000 * middle[1]))
    if bad or o.keep: print('kept in', top)
    else: shutil.rmtree(top)
    return bad != 0


if __name__ == '__main__':
    sys.exit(main())
