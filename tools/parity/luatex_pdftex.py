#!/usr/bin/env python3
"""pdfTeX's plain documents with luatex and luahbtex against the release: the PDF, log, terminal and every other file.

`python3 tools/parity/luatex_pdftex.py [-k SUBSTRING] [-v] [--bin DIR] [--random N] [--seed S] [-j N] [--with luatex,luahbtex]`
The documents are those of pdftex.py (pdftex-plain.txt, the ways to compress, the options, pdfTeX's own tests) and N random ones of
pdffuzz.py. The format has pdfTeX's names for what LuaTeX does under others (NAMES); what LuaTeX does not have at all stays undefined, and
both programs then give the same error. The LaTeX documents run in luatex_latex.py.
"""
import argparse, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import luatex, pdffuzz, pdftex

KEPT = os.path.join(tempfile.gettempdir(), 'luatex-pdftex')
# names of the same command
SAME = '''output:outputmode draftmode:draftmode pagewidth:pagewidth pageheight:pageheight adjustspacing:adjustspacing
protrudechars:protrudechars fontexpand:expandglyphsinfont noligatures:ignoreligaturesinfont copyfont:copyfont tracingfonts:tracingfonts
xform:saveboxresource refxform:useboxresource lastxform:lastsavedboxresourceindex ximage:saveimageresource refximage:useimageresource
lastximage:lastsavedimageresourceindex lastximagepages:lastsavedimageresourcepages savepos:savepos lastxpos:lastxpos lastypos:lastypos
primitive:primitive normaldeviate:normaldeviate uniformdeviate:uniformdeviate setrandomseed:setrandomseed randomseed:randomseed'''
EXTENSION = '''literal colorstack setmatrix save restore obj refobj annot startlink endlink outline dest thread startthread endthread info
catalog names trailer trailerid fontattr mapfile mapline includechars glyphtounicode linkstate'''
FEEDBACK = '''lastlink retval lastobj lastannot xformname creationdate fontname fontobjnum fontsize pageref colorstackinit'''
VARIABLE = '''compresslevel objcompresslevel recompress gamma imagegamma imageapplygamma imagehicolor imageaddfilename inclusionerrorlevel
inclusioncopyfonts pagebox majorversion minorversion pkresolution pkfixeddpi uniqueresname horigin vorigin linkmargin destmargin threadmargin
xformmargin decimaldigits gentounicode omitcidset omitcharset omitinfodict omitmediabox suppressptexinfo pageattr pageresources xformattr
xformresources pagesattr pkmode ignoreunknownimages'''
# functions of pdfTeX that LuaTeX leaves to Lua, as in pdftexcmds, and spaces that it does not have
OTHERS = r'''
\catcode`\@=11
\def\lua@#1#2{\directlua{tex.write(#1("\luaescapestring{#2}"))}}
\protected\def\pdfinterwordspaceon{\relax}\protected\def\pdfinterwordspaceoff{\relax}\protected\def\pdffakespace{\relax}
\protected\def\pdfimageresolution{\pdfvariable imageresolution}
\protected\def\pdfinfoomitdate{\pdfvariable infoomitdate }
\def\pdfmdfivesum#1{\directlua{tex.write((md5.sumhexa("\luaescapestring{#1}"):upper()))}}
\def\pdfstrcmp#1#2{\directlua{local a,b="\luaescapestring{#1}","\luaescapestring{#2}" tex.write(a<b and -1 or a>b and 1 or 0)}}
\def\pdffilesize#1{\directlua{local n=kpse.find_file("\luaescapestring{#1}","tex",true) if n then tex.write(lfs.attributes(n,"size")) end}}
\chardef\pdfshellescape=\directlua{tex.sprint(status.shell_escape)}
\countdef\TeXXeTstate=250 \protected\def\beginR{\bgroup\textdir TRT }\protected\def\endR{\egroup}
\protected\def\pdfsnapy{\skip255=}\protected\def\pdfsnaprefpoint{\relax}
\catcode`\@=12
'''


def names():
    out = [r'\let\pdf%s=\%s' % tuple(x.split(':')) for x in SAME.split()]
    out += [r'\protected\def\pdf%s{\pdfextension %s }' % (x, x) for x in EXTENSION.split()]
    out += [r'\def\pdf%s{\pdffeedback %s }' % (x, x) if x in ('xformname', 'creationdate', 'fontname', 'fontobjnum', 'fontsize', 'pageref')
            else r'\def\pdf%s{\numexpr\pdffeedback %s\relax}' % (x, x) if x != 'colorstackinit' else r'\protected\def\pdf%s{\pdffeedback %s }' % (x, x) for x in FEEDBACK.split()]
    out += [r'\protected\edef\pdf%s{\pdfvariable %s }' % (x, x) for x in VARIABLE.split()]
    return '\n'.join(out) + OTHERS


def make_format(bin_dir, prog):
    d = os.path.join(KEPT + bin_dir, prog)
    out = os.path.join(d, 'pdfplain.fmt')
    os.makedirs(d, exist_ok=True)
    text = r'\let\end@dump=\dump \let\dump=\relax \input luatex.ini \let\dump=\end@dump '.replace('end@dump', 'enddump') + names() + '\\dump\n'
    ini = os.path.join(d, 'pdfplain.ini')
    old = open(ini).read() if os.path.exists(ini) else ''
    if old != text or not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(luatex.command(bin_dir, prog)[0]):
        with open(ini, 'w') as f:
            f.write(text)
        r = subprocess.run(luatex.command(bin_dir, prog) + ['-ini', '-interaction=nonstopmode', '-jobname=pdfplain', '-progname=luatex', 'pdfplain.ini'],
                           cwd=d, env=dict(os.environ, **luatex.ENV), stdin=subprocess.DEVNULL, capture_output=True, preexec_fn=luatex.limit)
        if r.returncode or b'\n! ' in r.stdout:
            sys.exit('%s: no format\n%s' % (bin_dir, r.stdout.decode('latin-1')[-3000:]))
    return d


def cases(count, seed):
    for name, files, args, _ in pdftex.all_cases(0):
        if name.startswith(('plain-', 'upstream-')):
            yield name, files, [a for a in args if a not in ('-fmt=pdftex', '-etex', '-synctex=1')]
    for i in range(seed, seed + count):
        # LuaTeX stops at the first \pdfstartthread: "no output function"
        yield 'random-%d' % i, {'fz.tex': re.sub(r'\\pdfstartthread num \d (.*?)\\pdfendthread ', r'\\pdfthread num 7 \1', pdffuzz.document(i))}, ['fz.tex']


def main():
    global KEPT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    ap.add_argument('--with', dest='progs', default='luatex,luahbtex')
    ap.add_argument('--random', type=int, default=100)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--lines', type=int, default=14, help='how many lines to show of a difference')
    ap.add_argument('-j', type=int, default=6)
    luatex.engine_option(ap)
    o = ap.parse_args()
    luatex.use_engine(o.engine)
    KEPT += '-' + o.engine if luatex.LUAJIT else ''  # each engine reads only its own formats
    bins = [luatex.RELEASE, os.path.join(luatex.BIN, o.bin)]
    todo = [(p, c) for p in o.progs.split(',') for c in cases(o.random, o.seed) if o.k in p + '-' + c[0]]
    formats = {(d, p): make_format(d, p) for d in bins for p in o.progs.split(',')}

    def both(case):
        p, (name, files, args) = case
        return [luatex.run(d, p, files, ([] if '-ini' in args else ['-fmt=pdfplain']) + args, formats=formats[d, p] + ':', seconds=120) for d in bins]
    bad = pdfs = crashes = 0
    with ThreadPoolExecutor(o.j) as pool:
        for (p, c), (a, b) in zip(todo, pool.map(both, todo)):
            pdfs += any(k.endswith('.pdf') and k not in c[1] for k in a)
            if luatex.ended_by_signal(a):
                crashes += 1
                continue
            bad += luatex.compare(o, p + '-' + c[0], a, b)
            sys.stdout.flush()
    print('%d cases, %d of them made a PDF, %d end the release by a signal, %d differ' % (len(todo), pdfs, crashes, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
