"""kpsewhich: options, expansions, and searches in trees without a database, where the disk's order and earlier finds decide."""
import random, shlex

LINES = r"""
article.cls
cmr10.tfm
plain.bst nosuch.bst alpha.bst
cmr10
latex.ltx tex.pool
cmr10.600pk
cmr10.gf
cmr10.pfb
--format=bst plain
-format=type1 cmr10
-all texmf.cnf
-all article.cls
-all -format=tex size10.clo
--var-value=TEXMF
--var-value=NOPE
--var-value TEXMFDIST
--var-brace-value=TEXMF
--expand-var='$TEXMFMAIN/foo:$NOPE:${NOPE}x$$y'
--expand-braces='{a,b,{c,d}e}/x{1,2}'
--expand-braces='$TEXMF'
--expand-path='$TEXMF/tex//:.:/'
--expand-path='$TEXMFDIST/bibtex//'
--show-path=bib
--show-path=tex
--show-path=foo
--show-path='bitmap font'
--show-path=clua
--show-path='other text files'
--progname=pdflatex --show-path=tex
--progname=lualatex --show-path=lua
--progname=lualatex ltluatex.lua
--progname=xelatex -format=tex article
--engine=pdftex --format=fmt pdflatex
--engine=/ --format=fmt pdflatex
--engine=/ -all --format=fmt tex.fmt
--help
--help-formats
--version
--foo
--va
--all=3
-path
-path=/tmp -format=tex x
ARTICLE.CLS
Article.cls
-no-casefold-search Article.cls
-casefold-search /tmp/NOPE
--path=.:/etc none-such hosts
--path=.:/etc none-such HOSTS
--path='$TEXMFDIST/tex//' plain.tex
--path='$TEXMFDIST/tex//' -all plain.tex
--subdir=base article.cls
--subdir=latex/base/ article.cls
--subdir=foo article.cls
latex/base/article.cls
base/article.cls
--safe-out-name=foo.tex
--safe-out-name=/etc/foo
--safe-out-name=../foo
--safe-out-name=.foo
--safe-out-name=a/.foo
--safe-out-name=a/../foo
--safe-extended-out-name=/etc/foo
--safe-in-name=/etc/foo
--cnf-line='FOO=bar' --var-value=FOO
--cnf-line='TEXMF=/nope' --var-value=TEXMF article.cls
--cnf-line='openout_any=a' --safe-out-name=/etc/foo
--must-exist nosuch.tex
--must-exist -mktex=tfm nosuchfont.tfm
-mktex=foo nosuchfont.tfm
glyphlist.txt pdftex.map config.ps updmap.cfg
fmtutil.cnf mktex.cnf texglyphlist.txt
8r.enc psfonts.map ptmr8r.vf ptmr8r.tfm
hyphen.tex UniCNS-UTF16-H lmroman10-regular.otf
--format=opentype lmroman10-regular
--format=.map psfonts
--format=map psfonts.map
--format=cmap UniCNS-UTF16-H
--format=source source2e.tex
--format=doc source2e
-all ls-R
-D 300 -mode ljfour cmr10.pk
~/foo
~root/foo
--expand-var='~/x'
-- -foo
plain.mf manmac.mp mpost.mp
-format=tex /etc/sudoers
-debug=1 -expand-path='$TEXMFDIST/tex/plain//'
-debug=2 plain.tex
-debug=4 plain.tex
-debug=16 -expand-path='$TEXMFDIST/tex/plain//'
-debug=32 plain.tex
-debug=32 /etc/hosts
-debug=32 -all article.cls
-debug=64 -var-value=TEXMFMAIN
"""

import re
def mask(data):
    return re.sub(rb'kdebug:ls-R hash table:[^\n]*\n', b'kdebug:ls-R hash table:STATS\n', data)


def tree(r, depth=3):
    """A tree of directories in which many files have the same names."""
    files, dirs = {}, ['t']
    for _ in range(r.randrange(4, 14)):
        d = r.choice(dirs)
        if d.count('/') < depth:
            dirs.append(d + '/' + r.choice(['a', 'b', 'c', 'Dir', 'x1', '.hid', 'pk', 'z']))
    for d in dirs:
        files[d + '/none'] = ''
        for n in r.sample(['f.tex', 'g.tex', 'h.tex', 'F.tex', 'G.TEX', 'm.bib'], r.randrange(4)):
            if (d + '/' + n).lower() not in {k.lower() for k in files}:     # the disk ignores case
                files[d + '/' + n] = d
    return files


def cases():
    for i, l in enumerate(LINES.strip().split('\n')):
        yield 'line-%d %s' % (i + 1, l), {}, shlex.split(l), {}
    r = random.Random(3)
    for i in range(60):
        files = tree(r)
        path = r.choice(['t//', '.:t//', 't//a:t//', 't//pk//', 't/a//:t//b//', '!!t//', 't//:t//'])
        names = [r.choice(['f.tex', 'g.tex', 'h.tex', 'F.TEX', 'g.TEX', 'H.tex', 'm.bib', 'a/f.tex', 'b/g.tex', 'no.tex']) for _ in range(r.randrange(1, 9))]
        # the release loses its place in a path when it reads texmf.cnf, which is during the first search
        names.insert(0, 'none-such')
        for flags in ([], ['-all'], ['-must-exist'], ['-progname=latex']):
            yield 'tree-%d %s' % (i, ' '.join(flags)), files, flags + ['-path=' + path] + names, {}
        yield 'tree-%d expand' % i, files, ['--expand-path=' + path], {}
        yield 'tree-%d TEXINPUTS' % i, files, names, {'TEXINPUTS': path}
        yield 'tree-%d subdir' % i, files, ['-all', '-subdir=' + r.choice(['a', 'b', 'c/a', 'pk']), '-path=' + path] + names, {}
    for i in range(80):
        files = tree(r)
        ends = '\r\n' if r.random() < .15 else '\n'
        lines = ['% ls-R -- filename database for kpathsea; do not change this line.']
        for d in sorted({f.rsplit('/', 1)[0] for f in files}):
            lines += ['', '.' + d[1:] + ('/' if d == 't' and r.random() < .5 else '') + ':']
            lines += sorted(f.rsplit('/', 1)[1] for f in files if f.rsplit('/', 1)[0] == d)
        for _ in range(r.choice([0, 0, 1, 3, 8])):
            k = r.randrange(len(lines))
            lines[k:k + r.randrange(2)] = [r.choice(['', '.', '..', './a:', './b:', '.:', '..:', './:', '../a:', '/etc:', '/nowhere:', 'a:', ':', 'f.tex', 'g.tex', 'h.tex:', './f.tex', 'f.tex ', 'x', './.hid:', './a/.hid/b:', './c/'])]
        files['t/ls-R'] = ends.join(lines) + r.choice(['', ends])
        if r.random() < .3:
            files['t/aliases'] = r.choice(['f.tex no.tex\ng.tex other.tex\n', '% note\nm.bib f.tex\nh.tex f.tex x\n'])
        names = ['none-such'] + [r.choice(['f.tex', 'g.tex', 'h.tex', 'm.bib', 'none', 'a/f.tex', 'no.tex', 'other.tex', 'hosts', '.', 'x']) for _ in range(r.randrange(2, 24))]
        path = r.choice(['!!t//', '!!t//', 't//', '!!t/a//:!!t//', '!!t//b//:t/c', '!!t', '!!t/a', '!!t//a', '.:!!t//pk//:!!t//', '!!t//:/etc'])
        for flags in ([], ['-all'], ['-must-exist'], ['-debug=32'], ['-debug=2']):
            if '-debug' in str(flags):
                path = path.split(':')[0]
            yield 'database-%d %s' % (i, ' '.join(flags)), files, flags + ['-path=' + path] + names, {'TEXMFDBS': 't'}
            yield 'database-%d TEXINPUTS %s' % (i, ' '.join(flags)), files, flags + names, {'TEXMFDBS': 't', 'TEXINPUTS': path}
