#!/usr/bin/env python3
"""Run programs on larger inputs than upstream's tests use, and compare every output byte with the
native build of the same sources. usage: compare.py [NAME...]"""
import os
import re
import shutil
import sys

import bench as b

IN = os.path.join(b.WORK, 'in')
T = os.path.join(b.SRC, 'texk')
CM = r"\documentclass{article}\usepackage{fontspec}\begin{document}"
LUA = r'\begingroup\catcode`\%=12 \directlua{for i=1,200 do tex.sprint(string.format("%d,%.5f ",i,math.sin(i)*math.exp(i/50))) end}\endgroup '
FILES = {
    'work.lua.tex': r'\outputmode=1 \catcode`\~=12 \catcode`\%=12 \directlua{local t={} for i=1,3e5 do t[i]=(i*7919)%1000003 end table.sort(t) '
                    r'local s={} for i=1,2000 do s[i]=string.format("%d:%.6g",t[i*100],math.sqrt(t[i])) end tex.print(table.concat(s," ")) '
                    r'for n in pairs(lua.getbytecode and {} or {}) do end texio.write_nl(string.format("%.14g",os.time{year=2020,month=2,day=3})) '
                    r'local u=unicode and unicode.utf8.upper("naïve") texio.write_nl(u or "-") texio.write_nl(md5 and md5.sumhexa(table.concat(s)) or "-")'
                    r' local z=zlib and zlib.compress(table.concat(s)) texio.write_nl(z and #z or "-")} \catcode`\%=14 \catcode`\~=13 ',
    'xe.tex': CM + r'\fontspec{lmroman10-regular.otf}[Ligatures=TeX,Numbers=OldStyle] Office fluff --- 0123 ``AV To\'\''
                   r'\fontspec{Times New Roman} system font: \textit{naïve façade} Ελληνικά Русский \par $\int x^2$ \end{document}',
    'lj.tex': CM + LUA + r'\fontspec{lmroman10-regular.otf}[Ligatures=TeX,Renderer=HarfBuzz] Office fluff \par $\sqrt{x}$ \end{document}',
    'col.tex': r'\documentclass{article}\usepackage{color}\usepackage{graphicx}\begin{document}'
               r'\textcolor{red}{Red} \rotatebox{30}{turned} \scalebox{2}{big} $\sum_{i=0}^\infty x_i$ \end{document}',
    'dec.mp': 'randomseed:=7;\n' + ''.join('beginfig(%d) path p; p:=(0,0)..(%d,40)..(90,7)..cycle; draw p; fill p shifted (sqrt(%d),sind %d) withcolor .3white;'
                      ' label(decimal(length p/7),(3,4)); show arclength p, turningnumber p, uniformdeviate 3; endfig;\n' % (i, i, i, i)
                      for i in range(1, 9)) + 'end\n',
}
WEBS = [T + '/web2c/tex.web', T + '/web2c/mplibdir/pngout.w', T + '/web2c/mplibdir/tfmin.w']
# name: [(program, arguments)]; inputs are all of in/ and FILES
RUNS = {
    'xetex-pdf': [('xetex', ['-fmt=xelatex', '-interaction=batchmode', '-no-pdf', 'xe']), ('xdvipdfmx', ['-q', '-o', 'xe.pdf', 'xe.xdv'])],
    'luajithbtex': [('luajithbtex', ['-ini', '-interaction=batchmode', '-jobname=lj', '-etex', r'\input plain \input work.lua.tex \input story'])],
    'luatex-plain': [('luatex', ['-ini', '-interaction=batchmode', '-jobname=lp', r'\input plain \input work.lua.tex \input story'])],
    'luahb-otf': [('luahbtex', ['-fmt=lualatex', '-interaction=batchmode', 'lj'])],
    'dvi-tools': [('pdftex', ['-fmt=latex', '-interaction=batchmode', 'col']), ('dvips', ['-q', 'col.dvi', '-o', 'col.ps']),
                  ('dvisvgm', ['-v0', '--no-fonts', 'col.dvi', '-o', 'col-%p.svg']), ('xdvipdfmx', ['-q', '-V4', 'col.dvi']),
                  ('dvitype', ['-output-level=4', 'col.dvi']), ('dvilj4', ['-q', 'col.dvi']), ('dvipng', ['-D', '150', 'col.dvi'])],
    'dvisvgm-long': [('dvisvgm', ['-v0', '--no-fonts=1', '-p1-12', '-e', 'plain.dvi', '-o', 'pl-%p.svg'])],
    'dvisvgm-woff': [('dvisvgm', ['-v0', '-f', 'woff2', '-p1-3', 'plain.dvi', '-o', 'wf-%p.svg'])],
    'dvipng-long': [('dvipng', ['-D', '200', '-T', 'tight', '-l', '=8', 'plain.dvi'])],
    'mp-scaled': [('mpost', ['-interaction=batchmode', 'dec'])],
    'mp-double': [('mpost', ['-interaction=batchmode', '-numbersystem=double', 'dec'])],
    'mp-decimal': [('mpost', ['-interaction=batchmode', '-numbersystem=decimal', 'dec'])],
    'mp-binary': [('mpost', ['-interaction=batchmode', '-numbersystem=binary', 'dec'])],
    'mp-interval': [('mpost', ['-interaction=batchmode', '-numbersystem=interval', 'dec'])],
    'mp-svg': [('mpost', ['-interaction=batchmode', '-s', 'outputformat="svg"', 'dec'])],
    'mp-png': [('mpost', ['-interaction=batchmode', '-s', 'outputformat="png"', 'fig'])],
    'upmpost': [('upmpost', ['-interaction=batchmode', 'fig'])],
    'mflua': [('mflua', ['-ini', '-interaction=batchmode', r'\input plain; input cmr10; bye'])],
    'mfluajit': [('mfluajit', ['-ini', '-interaction=batchmode', r'\input plain; input cmr10; bye'])],
    'fonts': [('tftopl', ['cmr10.tfm', 'c.pl']), ('pltotf', ['c.pl', 'c.tfm']), ('gftype', ['cmr10.gf']), ('gftopk', ['cmr10.gf', 'c.pk']),
              ('pktype', ['c.pk']), ('pktogf', ['c.pk', 'c.gf'])],
    'web': [('ctangle', ['pngout.w']), ('cweave', ['pngout.w']), ('tie', ['-m', 'o.web', 'tex.web', 'tex.web'][:3]), ('tangle', ['tex.web']), ('weave', ['tex.web'])],
    'bibtexu': [('bibtexu', ['refs'])], 'bibtex8': [('bibtex8', ['refs'])], 'pbibtex': [('upbibtex', ['refs'])],
}


def main():
    names, bad = sys.argv[1:] or list(RUNS), 0
    b.corpus()
    for f, t in FILES.items():
        with open(os.path.join(IN, f), 'w') as h:
            h.write(t + '\n')
    for n in names:
        got = {}
        for s in ('ref', 'blood'):
            d = os.path.join(b.WORK, 'cmp', 'side')         # one path: some outputs quote it
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(IN, d, ignore=shutil.ignore_patterns('arxiv', 'done', '.*', 'plain.tex'))
            shutil.copy(IN + '/plain.tex', d + '/story.tex')
            for f in WEBS:
                shutil.copy(f, d)
            os.chdir(d)
            before, st = set(b.digest(d, ())), []
            for i, (prog, args) in enumerate(RUNS[n]):
                exe = b.SIDES[s](prog)
                if not exe or not os.path.exists(exe):
                    st.append('missing ' + prog)
                    continue
                st.append(b.run(exe, args, d, b.env(s))[3])
                with open('.stdout', 'rb') as h, open('stdout-%d-%s.txt' % (i, prog), 'wb') as o:
                    o.write(re.sub(rb'[\d.]+(?= ?(m?s|seconds)\b)', b'T', h.read()).replace(exe.encode(), prog.encode()))
            for f in os.listdir(d):                         # logs too, minus the date and format line
                if f.endswith(('.log', '.blg')):
                    with open(f, 'rb') as h, open(f + '.txt', 'wb') as o:
                        o.write(b''.join(h.readlines()[1:]))
            got[s] = st, b.digest(d, before)
            keep = os.path.join(b.WORK, 'cmp', n + '-' + s)
            shutil.rmtree(keep, ignore_errors=True)
            os.rename(d, keep)
        (rs, r), (bs, o) = got['ref'], got['blood']
        diff = sorted(k for k in set(r) | set(o) if r.get(k) != o.get(k))
        bad += bool(diff or rs != bs)
        print('%-13s %-9s exit %s / %s, %d files %s' % (n, 'DIFFERS' if diff or rs != bs else 'same', rs, bs, len(r), diff[:6]), flush=True)
    return bad


if __name__ == '__main__':
    sys.exit(main())
