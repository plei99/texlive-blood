#!/usr/bin/env python3
"""Everything that takes a value against everything that is one, or is none, with and without an equals sign: what the release says in the log, with all errors and what was read then, against ours."""
import argparse, difflib, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from run import BINS, ROOT

TAKES = r'''\parindent \tolerance \parskip \thinmuskip \dx \cx \sx \mx \dimen0 \count1 \skip0 \muskip0 \everypar \tx \toks0 \advance\dx \advance\cx \advance\sx \advance\mx \advance\parindent \multiply\cx \divide\dx
\parshape \interlinepenalties \hangafter \spacefactor \prevdepth \prevgraf \pagegoal \deadcycles \fontdimen1\font \hyphenchar\font \catcode1 \lccode1 \wd0 \chardef\q \mathchardef\q \countdef\q \textfont1 \font\q
\kern \hskip \penalty \setbox0 \setbox0\hbox~to \number \ifnum1< \ifdim1pt= \numexpr \dimexpr \glueexpr'''.split()
VALUES = r'''\prevdepth \spacefactor \thinmuskip \parskip \maxd \big \relax \undefined \hbox{} \lastskip x =x =\prevdepth -\prevdepth =-\spacefactor \font \everypar \toks0 \count1 \mx \par { } 2\prevdepth - =- . 1 1p 99999999999 20000pt
\skip300 \count-1 \char1 \cx\relax \lastpenalty \inputlineno \fontdimen1\font \parshape \the\dx \number \skipx \wd300 \numexpr1+ \dimexpr1pt* \catcode-1 \pagegoal \prevgraf \interactionmode'''.split()
HEAD = r'''\catcode`\{=1 \catcode`\}=2 %s\batchmode \errorcontextlines3 \dimendef\dx=5 \countdef\cx=5 \skipdef\sx=5 \muskipdef\mx=5 \toksdef\tx=5
\dimen3=16383pt \dimendef\maxd=3 \count3=2147483647 \countdef\big=3 \hbadness10000
'''
LUA = r'\directlua{tex.enableprimitives("",tex.extraprimitives())}'


def text(what, mode, macro, engine):
    """One line for each value, in a group of its own; in a macro only what can't run on into the next."""
    out = [HEAD % (LUA if engine == 'luatex' else '')]
    for v in VALUES:
        s = what.replace('~', ' ') + (' ' if v[0].isalpha() and what[-1].isalpha() else '') + v
        if macro:
            if v in '{}' or re.search(r'\\(everypar|toks0|tx|parshape|interlinepenalties|setbox0)', s):
                continue
            s = '\\def\\z{%s \\relax\\fi}\\z' % s
        out.append('%s\\begingroup%s \\relax\\fi\\endgroup%s\n\\par\n' % ('\\noindent' if mode == 'h' else '', s, {'{': '}', '}': '{'}.get(v, '')))
    return ''.join(out) + '\\end\n'


def log(b, engine, s):
    with tempfile.TemporaryDirectory() as d:
        with open(d + '/t.tex', 'w') as f:
            f.write(s)
        r = subprocess.run([os.path.join(ROOT, 'tools/limited'), os.path.join(b, engine), '-ini'] + ([] if engine == 'luatex' else ['-etex']) + ['t.tex'], cwd=d, stdin=subprocess.DEVNULL, capture_output=True)
        with open(d + '/t.log', 'rb') as f:
            t = f.read().decode('latin-1')
        return r.returncode, re.sub(r'(INITEX\)).*', r'\1', t, count=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bin', default='new')
    ap.add_argument('-k', default='')
    o = ap.parse_args()
    ours = os.path.join(ROOT, 'texlive-release/bin', o.bin)
    todo = [(e, w, m, x) for e in ('pdftex', 'xetex', 'luatex') for w in TAKES for m in 'vh' for x in (False, True) if o.k in '%s %s' % (e, w)]
    bad = crashed = 0
    with ThreadPoolExecutor(8) as pool:
        for c, (a, b) in zip(todo, pool.map(lambda c: [log(b, c[0], text(c[1], c[2], c[3], c[0])) for b in (BINS[0], ours)], todo)):
            if a[0] < 0 or a[0] > 128:      # the release crashed, or grew until it was stopped
                crashed += 1
                if b[0] in (0, 1):
                    continue
            if a != b:
                bad += 1
                print('DIFFERS', *c, a[0], b[0], *list(difflib.unified_diff(a[1].split('\n'), b[1].split('\n'), n=2, lineterm=''))[:14], sep='\n    ')
    print('%d files of %d values, %d differ, the release crashed at %d' % (len(todo), len(VALUES), bad, crashed))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
