#!/usr/bin/env python3
"""Parity tests for texprof against the program built from TeX Live's own source (texlive-release/bin/ref).

usage: texprof.py [-k SUBSTRING] [-v]
The documents are those of tex.py, run with the options texprof has, and some more for its own primitives.
"""
import argparse, difflib, os, re, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tex

ROOT = tex.ROOT
REF = os.path.join(ROOT, 'texlive-release/bin/ref')
NEW = os.path.join(ROOT, 'texlive-release/bin/new')
# options that texprof has not; -no-such-flag stays, to see it refused
DROP = ('-output-comment', '-output-format', '-halt', '-translate', '-default-translate', '-8bit', '-shell', '-no-shell', '-src', '-synctex')
PRE = tex.INI_PRE + tex.PLAIN_OUT
E_PRE = PRE + '\\def\\show#1{\\immediate\\write16{\\string#1=\\the#1.}}\n'

PROTE = E_PRE + r'''
\message{\the\Proteversion\Proterevision}
\message{[\the\shellescape] \ifincsname Y\else N\fi [\csname a\ifincsname Y\else N\fi\endcsname]}
\setrandomseed 42 \message{\the\randomseed: \uniformdeviate 1000, \uniformdeviate -5000, \normaldeviate, \normaldeviate}
\message{\setrandomseed 7 .\uniformdeviate 65536}
\message{\strcmp{abc}{abd}\strcmp{b}{abc}\strcmp{abc}{abc}\strcmp{}{a}\strcmp{a}{}\strcmp{}{}\strcmp{ab}{abc}\strcmp{abc}{ab}}
\message{\pdfcreationdate}
\message{\filesize{doc.tex} \filesize{none} \filesize{cmr10.tfm} \mdfivesum{abc} \mdfivesum file{data.txt} \mdfivesum file{none}}
\message{\filedump offset 2 length 5{data.txt} \filedump length 3{data.txt} \filedump{data.txt} \filedump offset -4 length -2{data.txt}}
\message{\filemoddate{none}}
\def\a{A}\message{\expanded{\a\noexpand\a\unexpanded{\a}}}
\let\oldhbox\hbox \def\hbox{\message{redefined}\oldhbox}
\primitive\hbox{x}\hbox{y}
\message{\ifprimitive\hbox T\else F\fi \ifprimitive\vbox T\else F\fi \ifprimitive\nosuch T\else F\fi}
\message{\primitive\number 12 \primitive\hbox}
\message{\meaning\primitive|\meaning\expanded|\meaning\pdflastxpos|\meaning\lastypos|\meaning\strcmp|\meaning\pdfcreationdate|\meaning\pdfpagewidth|\meaning\savepos|\meaning\resettimer|\meaning\setrandomseed|\meaning\expanddepth|\meaning\Proteversion|\meaning\Proterevision|\meaning\ifprimitive|\meaning\profileon}
\resettimer \message{\the\elapsedtime}
\pdfpageheight=200pt \pdfpagewidth=300pt \showthe\pdfpageheight
A\savepos B\par \showbox255
\vfill\eject \message{\the\pdflastxpos, \the\lastypos}
C\savepos\savepos\special{x}\setbox1\hbox{\savepos z}\copy1 \showbox1 \box1
\immediate\savepos \par
\expanddepth=20 \def\r{\expandafter\r\number1}\message{\number\expandafter\number\expandafter\number 1}
\tracingstats=2 \tracingcommands=2 \tracinglostchars=3 \char200
\immediate\write18{ls}
\input{data.txt}
\end
'''
PDF = E_PRE + r'''
\pdfoutput=1 \pdfcompresslevel=0 \pdfminorversion=5
\pdfcatalog{/A} openaction goto page 2 {/Fit}
\pdfinfo{/T (x)} \pdfmapfile{a.map}\pdfmapline{=b} \pdfnames{q}\pdftrailer{t}\pdftrailerid{u}
\pdfliteral{1 w}\pdfliteral direct{1 w}\pdfliteral page{q}\pdfliteral shipout{\undefined}\pdfsave\pdfrestore\pdfsetmatrix{1 0 0 1}
\pdfcolorstack0 push{1 g}\pdfcolorstack 0 pop \pdfcolorstack0 set{0 g}\pdfcolorstack0 current x
\pdfobj{a}\pdfobj reserveobjnum \pdfobj useobjnum 4 stream attr{a}file{x}\pdfrefobj 3
\pdfxform attr{a}resources{b}0 \pdfrefxform1 \pdfximage width 3pt height 4pt attr{x}page 2 cropbox{f.pdf}\pdfrefximage 3
\pdfannot width 3pt{x}\pdfstartlink attr{b} goto name{x}l\pdfendlink \pdfstartlink user{x}\pdfendlink
\pdfstartlink goto file{f}page 2{/Fit} newwindow \pdfendlink
\pdfoutline goto name{x} count 3{T}\pdfdest name{x} xyz zoom 3 \pdfdest num 3 fitr width 3pt height 4pt \pdfdest struct 3 name{x}fith
\pdfthread num 3 \pdfstartthread name{c}\pdfendthread
\pdffontattr\tenrm{x}\pdfincludechars\tenrm{abc}\pdffontexpand\tenrm=20 20 5 autoexpand
\pdfglyphtounicode{a}{b}\pdfnobuiltintounicode\tenrm \pdfinterwordspaceon\pdfinterwordspaceoff\pdffakespace\pdfrunninglinkoff\pdfrunninglinkon\pdfspacefont{x}
\pdfsnaprefpoint\pdfsnapycomp 3 \tracingstacklevels 3 \partokencontext=0 \showstream=-1
\message{\the\pdftexversion.\pdftexrevision|\pdftexbanner|\pdffontname\tenrm|\pdffontobjnum\tenrm|\pdffontsize\tenrm|\pdfpageref3|\pdfxformname 4}
\message{\pdfescapestring{a(b)}|\pdfescapename{a b}|\pdfescapehex{ab}|\pdfunescapehex{4142}|\pdfmatch icase subcount 3{a}{b}|\pdflastmatch0|\pdfcolorstackinit page direct{0 g}}
\setbox0\hbox{x}\message{\leftmarginkern0|\rightmarginkern0|\pdfstrcmp{a}{b}|\the\pdflastobj\the\pdflastximage\the\pdfretval|\pdfsetrandomseed 3|\creationdate|\pdffilesize{data.txt}|\pdfmdfivesum{x}}
\message{\meaning\creationdate|\meaning\pageheight|\meaning\pdfstrcmp|\meaning\pdfliteral|\meaning\tracingstacklevels|\meaning\pdfoutput|\meaning\pdfhorigin|\meaning\pdfpkmode|\meaning\pdfprimitive|\meaning\lastxpos}
\message{\the\pdfhorigin|\the\pdfpxdimen|\the\pdfeachlineheight|\the\pdfignoreddimen|\the\pdfcompresslevel|\the\pdfminorversion|\the\pdfimagegamma|\the\pdfdecimaldigits}
\pdfpagesattr{x}\pdfpageresources{y}
A\pdfsavepos B\showbox255\eject \message{\the\lastxpos}
%s
\end
'''
BAD = [r'\pdfcatalog{} openaction x', r'\pdfdest name{x} foo', r'\pdfdest num 0 fit', r'\pdfoutline goto num 0', r'\pdffontattr\nullfont{}', r'\message{\pdfpageref0}', r'\message{\leftmarginkern3}', r'\pdfstartlink thread page 3{}']


def convert(case):
    """A case of tex.py for texprof."""
    c = dict(case)
    steps = c.get('two_step') or [(c['prog'], c['args'], c.get('stdin', b''))]
    out = []
    for prog, args, stdin in steps:
        args = [a for a in args if not a.startswith(DROP)]
        out.append(('texprof', args, stdin))
    c['two_step'] = out
    c['prog'] = 'texprof'
    c['fmt'] = {'pdfetex': 'etex'}.get(c.get('fmt'), c.get('fmt'))
    return c


def cases():
    seen = set()
    for c in tex.full_cases():
        if c['name'].startswith('pdftex-pipes') or 'synctex' in c['name'] and 'latex' not in c['name']:
            continue
        c = convert(c)
        # the original gives 140 for any order
        c['files'] = {k: re.sub(r'\\special\{[^{}]*\}', '', v).replace('\\the\\gluestretchorder\\skip0', '').replace('\\the\\glueshrinkorder\\skip0', '') if isinstance(v, str) else v for k, v in c['files'].items()}
        key = repr((c['two_step'], c['files'], c.get('env')))
        if key not in seen:
            seen.add(key)
            yield c
    ini = ['-ini', '-interaction=nonstopmode']
    data = 'Some data, here.\n'

    def own(name, text, *args, **more):
        return dict({'name': name, 'prog': 'texprof', 'files': {'doc.tex': text, 'data.txt': data}, 'args': list(args) + ['doc.tex']}, **more)
    yield own('prote', PROTE, '-ltx', *ini)
    yield own('prote-prof', PROTE, '-ltx', '-prof', *ini)
    c = own('prote-star', PROTE, *ini)
    c['args'][-1] = '**doc.tex'
    yield c
    c = own('etex-star', PROTE.replace('{data.txt}\n\\end', ' data.txt\n\\end'), *ini)
    c['args'][-1] = '*doc.tex'
    yield c
    yield own('etex-only', PROTE.replace('{data.txt}\n\\end', ' data.txt\n\\end'), '-etex', *ini)
    yield own('tex-only', PROTE.replace('{data.txt}\n\\end', ' data.txt\n\\end'), *ini)
    yield own('pdf', PDF.replace('%s', ''), *ini, '-pdf')
    for i, b in enumerate(BAD):
        yield own('pdf-bad-%d' % i, PDF.replace('%s', b), *ini, '-pdf')
    yield own('pdf-error-stop', E_PRE + BAD[0] + '\\end\n', '-ini', '-pdf', stdin=b'\n' * 40)
    yield own('pdf-without-ini', PDF.replace('%s', ''), '-pdf')
    yield own('etex-without-ini', PDF.replace('%s', ''), '-etex')
    yield own('ambiguous', PDF.replace('%s', ''), '-in')
    yield own('unbalanced', PDF.replace('%s', ''), '-ini', '-jobname=a"b')
    yield own('no-format', PDF.replace('%s', ''), '-fmt=nosuch')
    yield own('missing-file', PRE + '\\input nosuch \\end\n', *ini)
    yield own('missing-file-ask', PRE + '\\input nosuch \\openout3=no/such \\immediate\\openout4=no/such \\end\n', '-ini', stdin=b'data\nfine\n')
    yield own('names', PRE + '\\input "data.txt" \\input data.txt\\relax\\input{data.txt}\\input ./data.txt \\openin3=data \\ifeof3 no\\fi\\openout4={a b.txt}\\write4{x}\\openout5="c d" \\write5{x}\\showlists x\\end\n', *ini)
    yield own('quoted-job', PRE + 'x\\end\n', *ini, '-jobname=a b')
    yield own('memory', PRE + 'x\\par\\tracingstats=3 \\hbox{y}\\end\n', *ini, '-file-line-error')
    yield own('first-line', '%&plain\nHello $x^2$\\bye\n', '-interaction=nonstopmode', '-parse-first-line', fmt='plain')
    yield own('amp', 'Hello $x^2$\\bye\n', '-interaction=nonstopmode', '&plain', fmt='plain')
    yield own('plain-math', open(os.path.join(ROOT, 'tools/parity/texprof.py')).read().split("PLAIN = r'''")[1].split("'''")[0], '-interaction=nonstopmode', '-fmt=plain', fmt='plain')
    yield own('pdflatex', r'\documentclass{article}\usepackage{hyperref}\begin{document}\section{A}\label{x} See \ref{x}, \href{http://x.org}{y}.\end{document}', '-interaction=nonstopmode', '-fmt=pdflatex', '-progname=pdflatex', fmt='pdflatex')
    yield own('latex-ref', r'\documentclass{article}\begin{document}\tableofcontents\section{A}\label{x} See \ref{x}, \begin{tabular}{l|r}a&b\\\hline c&d\end{tabular}\end{document}', '-interaction=nonstopmode', '-fmt=latex', '-progname=latex', fmt='latex')


PLAIN = r'''\tracingstats=1 \tracingonline=1 \tracingoutput=1 \tracingparagraphs=1 \tracingpages=1 \showboxbreadth=99 \showboxdepth=9
\beginsection Heading

$$\int_0^\infty e^{-x^2}\,dx={\sqrt\pi\over2}\eqno(1)$$ Some more words to have a paragraph with a few lines in it, which are broken at the
right places and hyphenated appropriately.\footnote*{A note.} $$\matrix{a&b\cr c&d}$$
\halign{#\hfil&\quad\hfil#\cr one&two\cr three&four\cr}
\bye
'''


def formats(bin_dir, where):
    os.makedirs(where)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
    env.update(tex.FIXED_ENV, PATH=bin_dir + ':/usr/bin:/bin')
    out = {}
    for name, args in (('plain', ['plain.tex', '\\dump']), ('etex', ['*etex.src', '\\dump']), ('latex', ['-ltx', '-progname=latex', 'latex.ltx']),
                       ('pdflatex', ['-pdf', '-progname=pdflatex', 'latex.ltx'])):
        p = subprocess.run(['texprof', '-ini', '-jobname=' + name, '-interaction=nonstopmode'] + args, executable=os.path.join(bin_dir, 'texprof'), cwd=where, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True)
        if os.path.exists(os.path.join(where, name + '.tprof')):
            out[name + '.tprof'] = profile_text(open(os.path.join(where, name + '.tprof'), 'rb').read())
        out[name + '.stdout'] = p.stdout.replace(where.encode(), b'FMTS')
        with open(os.path.join(where, name + '.log'), 'rb') as f:
            out[name + '.log'] = tex.normalize_log(f.read())
    return out


def profile_text(data):
    """A profile in words, without the times: names instead of numbers, which differ between the programs."""
    mark = b'TEX PROF'
    if not data.startswith(mark):
        return b'no profile'
    files, file_size, stamps, names, name_size, depth = struct.unpack('>HHIHIH', data[8:24])
    at = 32
    paths = data[at:at + file_size].split(b'\0')[:-1]
    at += file_size + 8
    table = {}
    for _ in range(names):
        end = data.index(b'\0', at + 2)
        table[struct.unpack('>H', data[at:at + 2])[0]] = data[at + 2:end].decode('latin-1')
        at = end + 1
    at += 8
    end = len(data) - 8
    ok = data[at - 8:at] == data[end:] == mark and name_size == sum(len(n) + 1 for n in table.values()) and len(paths) == files
    out = ['%s files %d stamps %d depth %d' % ('sound' if ok else 'BROKEN', files, stamps, depth)]
    out += ['file ' + os.path.basename(p.decode('latin-1')) for p in paths]
    out += ['name ' + n for n in sorted(set(table.values()) - {'ifpdfprimitive'})]  # the original spoils this name

    def called(cs):
        return 'file' if cs == 0 else '#%d' % cs if cs < 514 else 'list %d' % (cs - 45782) if cs > 45782 else '\\' + table.get(cs, '?%d' % cs)
    d, n = -1, 0
    while at < end:
        c = data[at]
        n += 1
        if c == 105:
            k, at = struct.unpack('>H', data[at + 1:at + 3])[0], at + 3
        elif c == 106:
            k, at = data[at + 1], at + 2
        elif 107 <= c <= 117:
            k, at = c - 107, at + 1
        else:
            place = '%d:%d' % (data[at + 1], struct.unpack('>H', data[at + 2:at + 4])[0])
            if c == 104:
                d += 1
                out.append('%d > %s from %s' % (d, called(struct.unpack('>H', data[at + 4:at + 6])[0]), place))
                at += 6
            else:
                if c & 128:
                    d, n = d - 1, n + 1
                out.append('%d command %d at %s' % (d, c & 127, place))
                at += 8
            continue
        d -= k
        out.append('%d left %d' % (d, k))
    out.append('%d stamps' % n)
    return '\n'.join(out).encode('latin-1')


def dvi_text(data):
    """The commands of a DVI file, one a line, without what depends on where they are. The original leaves out
    every `\\special`, so those of the new program are dropped too."""
    out, at = [], 0
    while at < len(data):
        op, size = data[at], 1
        if op < 128 or 171 <= op <= 234 or op in (138, 140, 141, 142, 147, 152, 161, 166):
            pass
        elif op in (132, 137):
            size = 9
        elif 128 <= op <= 131 or 133 <= op <= 136:
            size += (op - 128) % 5 + 1
        elif op == 139:
            out.append('page ' + data[at + 1:at + 41].hex())
            at += 45
            continue
        elif 143 <= op <= 146 or 148 <= op <= 151 or 153 <= op <= 156 or 157 <= op <= 160 or 162 <= op <= 165 or 167 <= op <= 170 or 235 <= op <= 238:
            size += next(op - b + 1 for b in (143, 148, 153, 157, 162, 167, 235) if 0 <= op - b < 4)
        elif 239 <= op <= 242:
            n = int.from_bytes(data[at + 1:at + op - 237], 'big')
            size = op - 237 + n
            if not data[at + op - 237:at + size].startswith(b'warning __PROTE'):
                at += size
                continue
        elif 243 <= op <= 246:
            k = at + op - 241
            size = k - at + 14 + data[k + 12] + data[k + 13]
        elif op == 247:
            size = 15 + data[at + 14]
        elif op == 248:
            out.append('end ' + data[at + 5:at + 29].hex())
            at += 29
            continue
        else:
            break
        out.append('%d %s' % (op, data[at + 1:at + size].hex()))
        at += size
    return '\n'.join(out).encode()


def compare(name, a, b, verbose):
    wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    if not wrong:
        return 0
    print('DIFFERS %s: %s' % (name, ', '.join(wrong)))
    for k in wrong:
        x, y = [v.get(k, b'(no file)').decode('latin-1').split('\n') for v in (a, b)]
        lines = list(difflib.unified_diff(x, y, 'ref ' + k, 'blood ' + k, n=1, lineterm=''))
        print('\n'.join('    ' + s[:200] for s in (lines if verbose else lines[:14])))
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--dump', action='store_true', help='compare the making of formats too')
    ap.add_argument('--ref', default=REF, help='directory of the reference; that of tools/refbuild/texprof-fixed.sh can make LaTeX formats')
    o = ap.parse_args()
    todo = [c for c in cases() if o.k in c['name']]
    bad = 0
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(6) as pool:
        dirs = [os.path.join(top, x) for x in ('ref', 'new')]
        made = list(pool.map(formats, (o.ref, NEW), dirs))
        bad += compare('formats', *made, o.v)

        def run(c):
            with tempfile.TemporaryDirectory() as t:
                got = [tex.run_case_one(b, f, os.path.join(t, 'w%d' % i), c) for i, (b, f) in enumerate(zip((o.ref, NEW), dirs))]
            # the original keeps the quotes of a job's name in the names of files
            for i, g in enumerate(got):
                got[i] = g = {re.sub('^texprof[0-9]+', 'texprof', k.replace('"', '')): re.sub(rb'(written on )"([^"]*)"', rb'\1\2', v) if k == 'stdout' or k.endswith('.log') else v for k, v in g.items()}
                for k in [k for k in g if k.endswith('.tprof')]:
                    g[k] = profile_text(g[k])
                for k in g:
                    if k.endswith('.dvi'):
                        g[k] = dvi_text(g[k])
                    elif k.endswith('.log') or k.startswith('stdout'):
                        g[k] = re.sub(rb'(pages?), [0-9]+ bytes', rb'\1, N bytes', g[k])
            return got
        for c, (a, b) in zip(todo, pool.map(run, todo)):
            bad += compare(c['name'], a, b, o.v)
    print('%d cases, %d differ' % (len(todo) + 1, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
