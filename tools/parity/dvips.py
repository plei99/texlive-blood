"""dvips: documents from TeX, LaTeX, pLaTeX and upLaTeX, DVI files written here for each special and odd command,
fonts of every kind, every option, upstream's own test files, and broken files.

DVIPS_FONTS=1 in the environment tries every font of the font map instead of one in forty."""
import gzip, hashlib, os, random, shutil, struct, subprocess, tempfile
from fonts import DIST, damaged, read
from run import BINS, ROOT

SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk')
UP = os.path.join(SRC, 'dvipsk/testdata')
TREE = os.path.dirname(DIST)
KEEP = os.path.join(ROOT, 'build/parity/dvips')
EPOCH = {'SOURCE_DATE_EPOCH': '1700000000', 'MKTEXPK': '0', 'HOME': '/nonexistent'}

# ---- DVI files written by hand ----

SP = 65536


def u(n, size):
    return (n & (1 << 8 * size) - 1).to_bytes(size, 'big')


class Dvi:
    """A DVI file: `page` starts one, the other methods add commands."""

    def __init__(self, mag=1000, comment=b' parity', num=25400000, den=473628672, kind=2):
        self.head = b'\xf7' + u(kind, 1) + u(num, 4) + u(den, 4) + u(mag, 4) + u(len(comment), 1) + comment
        self.b, self.last, self.count, self.fonts = bytearray(self.head), -1, 0, {}
        self.mag, self.num, self.den, self.kind, self.open = mag, num, den, kind, False

    def raw(self, b):
        self.b += b
        return self

    def end(self):
        if self.open:
            self.b += b'\x8c'
        self.open = False

    def page(self, *counts):
        self.end()
        at = len(self.b)
        self.count += 1
        c = list(counts or (self.count,)) + [0] * 10
        self.b += b'\x8b' + b''.join(u(x, 4) for x in c[:10]) + u(self.last, 4)
        self.last, self.open = at, True
        return self

    def special(self, s, size=None):
        s = s.encode('latin-1') if isinstance(s, str) else s
        size = size or (1 if len(s) < 256 else 4)
        return self.raw(bytes([238 + size]) + u(len(s), size) + s)

    def font(self, name, at=10 * SP, design=10 * SP, check=0, number=None):
        key = (name, at, design, check)
        if key not in self.fonts:
            n = len(self.fonts) if number is None else number
            area, _, base = name.rpartition('/')
            area += '/' if area else ''
            size = 1 if n < 256 else 4
            self.fonts[key] = n, bytes([242 + size]) + u(n, size) + u(check, 4) + u(at, 4) + u(design, 4) + bytes([len(area), len(base)]) + (area + base).encode('latin-1')
            self.b += self.fonts[key][1]
        n = self.fonts[key][0]
        return self.raw(bytes([171 + n]) if n < 64 else b'\xeb' + u(n, 1) if n < 256 else b'\xee' + u(n, 4))

    def text(self, s):
        for c in s.encode('latin-1') if isinstance(s, str) else s:
            self.b += bytes([c]) if c < 128 else bytes([128, c])
        return self

    def right(self, n):
        return self.raw(b'\x92' + u(n, 4))

    def down(self, n):
        return self.raw(b'\xa0' + u(n, 4))

    def push(self):
        return self.raw(b'\x8d')

    def pop(self):
        return self.raw(b'\x8e')

    def rule(self, high, wide, put=False):
        return self.raw((b'\x89' if put else b'\x84') + u(high, 4) + u(wide, 4))

    def done(self):
        self.end()
        at = len(self.b)
        self.b += b'\xf8' + u(self.last, 4) + self.b[2:14] + u(700 * SP, 4) + u(500 * SP, 4) + u(10, 2) + u(self.count, 2)
        for _, d in self.fonts.values():
            self.b += d
        self.b += b'\xf9' + u(at, 4) + u(self.kind, 1) + b'\xdf' * (4 + -len(self.b) % 4 + 3 & ~3)
        return bytes(self.b)


def sample(text='Some words in a font.', name='cmr10', at=10 * SP, pages=1, **k):
    d = Dvi(**k)
    for i in range(pages):
        d.page().down(20 * SP).font(name, at)
        for w in text.split():
            d.text(w).right(3 * SP + 21845)
    return d.done()


def specials(*all, text=True, **k):
    """One page that holds these specials, with text between them."""
    d = Dvi(**k).page().down(30 * SP)
    for s in all:
        if text:
            d.font('cmr10').text('ab').right(10 * SP)
        if s == 'PAGE':
            d.page().down(30 * SP)
            continue
        d.special(s).down(5 * SP)
    if text:
        d.font('cmr10').text('cd')
    return d.done()


def tfm_chars(path):
    b = read(path)
    if len(b) < 24:
        return []
    lf, lh, bc, ec = struct.unpack('>4H', b[:8])
    if lh > 1000 or ec > 255 or bc > ec or len(b) < 24 + 4 * (lh + ec - bc + 1):
        return []
    return [c for c in range(bc, ec + 1) if b[24 + 4 * (lh + c - bc)]]


# ---- Documents from TeX ----

WORDS = ('The quick brown fox jumps over the lazy dog, while five or six big jet planes fly quickly past the '
         'waltz; ``How odd,\'\' she said --- and left at 10:45. ')

PLAIN = {
    'story': WORDS * 40 + r'\vfill\eject $$\sum_{i=0}^\infty {x^i\over i!} = e^x \sqrt{\left(a\over b\right)}$$' + WORDS * 60 +
             r'{\it ' + WORDS * 3 + r'}{\bf ' + WORDS * 3 + r'}{\tt ' + WORDS + r'}\hrule\vskip3pt\hbox{\vrule height 9pt width 3pt\quad\vrule height 10cm width .4pt}',
    'counts': r'\count1=3 ' + r'\hbox{one}\eject\count0=1 \hbox{one again}\eject\hbox{two}\eject\count0=-3 \hbox{minus}\eject\count0=-4 \hbox{more}\eject\count0=7 \hbox{7}\eject\count0=5 \hbox{5}\eject\hbox{6}\eject\hbox{7b}\eject\hbox{8}\eject',
    'sizes': ''.join(r'\font\f=%s at %s \f %s\par ' % (f, s, WORDS) for f, s in
                     [('cmr10', '3pt'), ('cmr10', '9.96pt'), ('cmr10', '30pt'), ('cmr7', '70pt'), ('cmbx12', '12pt'), ('cmsl10', '10.95pt'), ('cmcsc10', '10pt'),
                      ('ptmr8t', '11pt'), ('phvb7t', '9pt'), ('pcrr8r', '10pt'), ('psyr', '10pt'), ('pzdr', '10pt'), ('ptmri8t', '13.2pt'), ('ptmrc8t', '10pt'), ('phvr8tn', '10pt')]),
    'mag': r'\magnification=1440 ' + WORDS * 5 + r'{\font\t=cmr10 at 10truept \t ' + WORDS + '}',
    'moves': r'\parindent0pt ' + ''.join(r'\hbox{\raise%d.%dpt\hbox{x}\kern%dpt\hbox{y}\kern-%d.3pt z\kern.01pt w}' % (i % 7, i, i * 5 % 13, i % 9) for i in range(120)),
}

LATEX = {
    'article': r'''\documentclass{article}\usepackage{amsmath,amssymb}\title{A Title}\author{Someone}\begin{document}\maketitle\tableofcontents
\section{One}''' + WORDS * 20 + r'''\subsection{Two}\begin{align}a&=\int_0^1\frac{x^2}{\sqrt{1-x}}\,dx\\b&\le\mathbb{R}\cdot\mathcal{L}\mathfrak{g}\end{align}
\begin{tabular}{|l|r|}\hline a&b\\\hline c&d\\\hline\end{tabular}\begin{itemize}\item x\item y\end{itemize}''' + WORDS * 50 + r'''\footnote{note}\newpage\begin{verbatim}
some   code {} \\ % $
\end{verbatim}\end{document}''',
    'graphics': r'''\documentclass{article}\usepackage{graphicx,color,rotating}\begin{document}
Text \rotatebox{30}{turned $x^2$} \scalebox{2}[1.5]{big} \resizebox{5cm}{1cm}{wide} \reflectbox{mirror}
\includegraphics{fig.eps} \includegraphics[width=3cm,angle=45]{fig.eps} \includegraphics[bb=0 0 50 50,clip,scale=.5]{fig.eps}
\includegraphics[height=2cm,width=6cm]{dos.eps}
\textcolor{red}{red} {\color[rgb]{.1,.2,.7}blue\footnote{\textcolor{green}{green}}} \colorbox{yellow}{box} \fcolorbox{black}[gray]{.9}{box}
\begin{sidewaystable}\caption{Side}\begin{tabular}{l}a\\b\end{tabular}\end{sidewaystable}
\newpage \color{magenta} over \newpage more \pagecolor{cyan} \newpage last \end{document}''',
    'named': r'''\documentclass{article}\usepackage[dvipsnames,svgnames]{xcolor}\begin{document}\textcolor{BrickRed}{a}\textcolor{Navy}{b}\color{Goldenrod!50!black}c
\definecolor{h}{HTML}{12AB34}\textcolor{h}{d}\color[cmyk]{.1,.2,.3,.4}e\rowcolors{1}{blue!10}{red!10}\newpage f\end{document}''',
    'geometry': r'''\documentclass{article}\usepackage[dvips,a5paper,landscape,margin=1cm]{geometry}\begin{document}''' + WORDS * 30 + r'\end{document}',
    'crop': r'''\documentclass{article}\usepackage[a6paper]{geometry}\usepackage[dvips,cam,a4,center]{crop}\begin{document}''' + WORDS * 9 + r'\end{document}',
    'picture': r'''\documentclass{article}\usepackage[emtex]{graphics}\begin{document}\setlength{\unitlength}{1mm}\begin{picture}(60,60)
\put(0,0){\line(2,3){20}}\put(5,5){\vector(1,0){30}}\put(20,20){\circle{10}}\put(20,20){\circle*{3}}\put(30,30){\oval(20,10)}\qbezier(0,0)(20,40)(50,3)\multiput(0,0)(5,0){9}{.}\end{picture}\end{document}''',
    'hyper': r'''\documentclass{article}\usepackage[hypertex]{hyperref}\begin{document}\tableofcontents\section{A}\label{a}See \ref{b} and \href{http://example.org/x?y=1}{this place}.
\newpage\section{B}\label{b}Back to \ref{a}, ''' + WORDS * 3 + r'''\hyperref[a]{a rather long link that has to go over the end of the line because there is so much text in it, and then more}\end{document}''',
    'hyperps': r'''\documentclass{article}\usepackage[dvips,colorlinks]{hyperref}\begin{document}\section{A}\label{a}See \ref{b} and \href{http://example.org}{this}.\newpage\section{B}\label{b}\ref{a}\end{document}''',
    'fonts': r'''\documentclass{article}\usepackage[T1,OT1,TS1]{fontenc}\usepackage{lmodern,textcomp,marvosym,eurosym,tipa}\begin{document}''' + WORDS +
             ''.join(r'\par{\fontencoding{T1}\fontfamily{%s}\selectfont %s \textit{%s} \textbf{%s} \"a\ss\o\k a\v s}' % (f, WORDS, WORDS, WORDS)
                     for f in ('lmr', 'lmss', 'lmtt', 'cmr', 'qtm', 'qhv', 'qpl', 'qcr', 'qbk', 'qag', 'qcs', 'qzc', 'ptm', 'phv', 'pcr', 'ppl', 'pbk', 'pag', 'pnc', 'pzc')) +
             r'\texteuro\textmu\Lightning\euro\textipa{[D@"beIbi]}\end{document}',
    'pgf': r'''\documentclass{article}\def\pgfsysdriver{pgfsys-dvips.def}\usepackage{tikz}\usetikzlibrary{shadings,patterns,decorations.pathmorphing}\begin{document}
\begin{tikzpicture}\draw[->,thick](0,0)--(3,2) node[above]{$x$};\shade[ball color=red](1,1)circle(.5);\fill[pattern=dots](0,0)rectangle(1,1);
\draw[decorate,decoration=snake,rotate=20](0,3)--(4,3);\node[draw,fill=blue!20,opacity=.5,rotate=30]at(2,2){node};\end{tikzpicture}\end{document}''',
    'psfrag': r'''\documentclass{article}\usepackage{graphicx,psfrag}\begin{document}\psfrag{word}{$\alpha^2$}\includegraphics{fig.eps}\end{document}''',
    'fancy': r'''\documentclass[twocolumn]{book}\usepackage{fancybox}\begin{document}\chapter{X}\shadowbox{a}\ovalbox{b}\Ovalbox{c}''' + WORDS * 80 + r'\end{document}',
    'beamer': r'''\documentclass[dvips]{beamer}\usetheme{Warsaw}\begin{document}\begin{frame}{T}\begin{itemize}\item a\pause\item b\end{itemize}\begin{block}{x}y\end{block}\end{frame}\end{document}''',
    'xy': r'''\documentclass{article}\usepackage[all,dvips]{xy}\begin{document}\xymatrix{A\ar[r]^f\ar@{.>}[d]&B\ar@/^1pc/[d]\\C\ar@{=>}[r]&D}\end{document}''',
}

JAPANESE = {
    'yoko': ('jarticle', '', '日本語の文章です。「かぎ括弧」、句読点。カタカナと漢字と English を混ぜた段落。' * 12 + r'{\gt ゴシック体の文字}{\Large 大きな文字}$x^2$'),
    'tate': ('tarticle', '', '縦書きの文章です。「かぎ括弧」、句読点。' * 12 + r'\hbox{\yoko 横組み abc}\rensuji{12}月 abc {\gt 太字}\newpage 次の頁'),
    'mixed': ('jarticle', r'\usepackage[dvips]{graphicx,color}', r'\textcolor{red}{赤い}\rotatebox{90}{回転}\hbox{\tate 縦の「文」abc\rule{1cm}{2pt}}' + '一二三' * 30),
}
UJAPANESE = {'yoko': 'ujarticle', 'tate': 'utarticle'}

FIG = '''%!PS-Adobe-3.0 EPSF-3.0
%%BoundingBox: 10 20 110 95
%%Title: a figure
%%DocumentFonts: Helvetica
%%EndComments
%%BeginProlog
/box { 0 0 moveto 100 0 rlineto 0 75 rlineto -100 0 rlineto closepath } def
%%EndProlog
%%Page: 1 1
10 20 translate box stroke % a comment
/Helvetica findfont 12 scalefont setfont 20 30 moveto (word) show
showpage
%%Trailer
%%EOF
'''


def dos(eps):
    b = eps.encode()
    return b'\xc5\xd0\xd3\xc6' + struct.pack('<6I', 30, len(b), 0, 0, 30 + len(b), 4) + b'\xff\xff' + b + b'II*\0'


FILES = {'fig.eps': FIG, 'dos.eps': dos(FIG)}


def made(program, source, fmt=None):
    """The DVI file that a TeX of the release makes of `source`. It is kept for the next time."""
    data = source.encode()
    key = hashlib.sha1(program.encode() + b'\0' + data + repr(sorted(FILES.items())).encode()).hexdigest()[:16]
    path = os.path.join(KEEP, key + '.dvi')
    if not os.path.exists(path):
        os.makedirs(KEEP, exist_ok=True)
        with tempfile.TemporaryDirectory() as d:
            for n, b in {**FILES, 'doc.tex': data}.items():
                with open(os.path.join(d, n), 'wb') as f:
                    f.write(b.encode() if isinstance(b, str) else b)
            env = {'PATH': BINS[0] + ':/usr/bin:/bin', 'HOME': d, 'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'MKTEXPK': '0', 'MKTEXTFM': '0'}
            for _ in range(2):
                subprocess.run([program, '-interaction=batchmode', 'doc'], cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            made_file = os.path.join(d, 'doc.dvi')
            if not os.path.exists(made_file):
                log = os.path.join(d, 'doc.log')
                raise SystemExit('%s made no DVI file:\n%s' % (program, read(log).decode('latin-1')[-1500:] if os.path.exists(log) else ''))
            shutil.copy(made_file, path)
    return read(path)


def documents():
    for name, s in PLAIN.items():
        yield 'tex-' + name, made('tex', s + r'\bye')
    for name, s in LATEX.items():
        yield 'latex-' + name, made('latex', s)
    for name, (cls, pre, s) in JAPANESE.items():
        yield 'platex-' + name, made('platex', r'\documentclass{%s}%s\begin{document}%s\end{document}' % (cls, pre, s))
    for name, cls in UJAPANESE.items():
        yield 'uplatex-' + name, made('uplatex', r'\documentclass{%s}\begin{document}%s 𠮷野家 한국어 简体 ①②\end{document}' % (cls, JAPANESE[name][2]))


# ---- The cases ----

OPTIONS = '''-a|-A|-B|-A -B|-b 3|-b0|-b2 -r|-b|-b x|-b 1001|-bitmapfontenc off|-bitmapfontenc strict|-bitmapfontenc on|-bitmapfontenc maybe|-c 3|-c2 -C2|-C 3|-C2 -r|-Cx|-cx
-d 1|-d 4|-d 8|-d 16|-d 32|-q -d 1|-d x|-d255x|-D 300|-D 1200|-D 9|-D 10001|-D x|-D 2400 -e 0|-e 0|-e 20|-e -1|-e x|-E|-E -q -i|-E -K|-E0|-F|-F0|-G|-h special.pro|-h nosuch.pro|-h -|-h fig.eps
-i -S 1|-i -S 2|-i|-i -S 2 -o x.y|-S 2|-S1|-S x|-S 0|-i0|-j0|-j|-k|-k -t landscape|-k -T 5in,5in|-K|-K1|-K0|-L|-L0|-U|-m|-m0|-mode ljfour|-mode cx|-M|-M0|-MX
-n 2|-n0|-n x|-n1 -r|-N|-N0|-noomega|-noptex|-O 1in,2cm|-O -1in,-1in|-O 3,4|-O 1bp,1pc|-O 1xx,3|-O|-o out.ps|-oout.ps|-o -|-o|-o !cat|-o |cat|-o |cat>w.txt|-o !exit#1
-p 2|-p 3 -l 4|-p =2 -l =3|-l 1|-l 1.2|-p 1.2|-p 7.2 -l 8|-p99|-px|-lx|-l =0|-p =1.1|-pp 1,3|-pp 1-2,-3:-1|-pp 2-|-pp :3|-pp -|-pp x|-pp 1-2-3|-pp|-pp -4:5 -p 2|-pp 2 -r
-landscaperotate|-landscaperotate1 -t landscape|-landscaperotate0|-landscaperotatex|-P pdf|-Ppdf|-Pwww|-P nosuch|-Pcx|-Pdownload35|-Ppk|-Poutline|-Pbuiltin35|-Pmirrorprint|-Pcm-super|-P ljfour|-Pgsftopk
-q|-Q|-q0|-r|-r0|-R|-R0|-R1|-R2|-s|-s0|-t a4|-t letter|-t legal|-t landscape|-t a4 -t landscape|-t nosuch|-t a3 -t b5|-t unknown|-t nopaper|-t A4|-T 10cm,20cm|-T 1in|-T x|-t landscape -T 5in,6in|-T 5in,6in -t landscape
-title Hello|-title|-title (x)\\y|-u lm.map|-u nosuch|-u +nosuch|-u psfonts.map|-u none.map|-u +own|-u +own.map|-V|-V -D 300|-V0|-v|-v x|-x 500|-x 2000|-x 0|-x x|-y 500|-y 1500.5|-y 0.5|-x 1000001|-X 300|-Y 300|-X 300 -Y 600|-X 1|-Yx
-z|-z -t a4|-z0|-Z|-Z -V|-Z -D 300|--|-?|-? x|--help|--version|--helpx|-|-w|-J|-g|doc doc2|doc.dvi -N -q|-f|-f doc|-f0 doc|doc.xyz|nosuch|-o doc.dvi|-o a/b.ps|-q nosuch -o x'''


def option_cases():
    text = OPTIONS.replace('\n', '|')
    # A pipe sign that belongs to an option stands after `-o `.
    parts, i = [], 0
    for p in text.split('|'):
        if parts and parts[-1] == '-o ':
            parts[-1] += '|' + p
        else:
            parts.append(p)
    return parts


OWN_MAP = 'cmr10 CMR10 <cmr10.pfb\ncmti10 Times-Italic\ncmbx10 CMBX10 " .3 SlantFont " <cmbx10.pfb\n'

SPECIALS = r'''
psfile=fig.eps
psfile="fig.eps" hscale=50 vscale=30 hoffset=10 voffset=-20 angle=30
psfile=fig.eps llx=10 lly=20 urx=110 ury=95 rwi=1000
psfile=fig.eps llx=10 lly=20 urx=110 ury=95 rwi=1000 rhi=500 clip
psfile='fig.eps' hsize=20 vsize=30 junk=3 silly
psfile=nosuch.eps
psfile=dos.eps
PSFILE=fig.eps HSCALE=20
psfile=fig.eps.gz
psfile="`echo 0 0 moveto"
psfile=/etc/nosuch/x.eps
psfile=../x.eps
psfile
plotfile fig.eps
ps:plotfile fig.eps
ps:: plotfile fig.eps
ps:100 100 lineto
ps::200 300 moveto
ps::[begin] gsave
ps::[end] grestore
ps:[nobreak] 1 2 add pop
ps:: 
" 0 0 moveto 10 10 lineto stroke
"
! /mydef { 1 } def
!
!userdict begin /bop-hook { gsave } def end
header=fig.eps
header=special.pro
header=nosuch.pro
header={fig.eps} pre={/a 1 def} post={/b 2 def}
header=/etc/passwd
landscape
papersize=5in,7in
papersize=5in
papersize= 10cm , 20cm
papersize=0in,0in
Papersize=5in,7in
background gray 0.5
background Red
color push Red
color push rgb 1 0 0
color push cmyk 0.1 0.2 0.3 0.4
color push gray 0.5
color push hsb 0.5 0.5 0.5
color push " 0.1 0.2 0.3 setrgbcolor
color pop
color Blue
color rgb 0 1 0
color
color push Nosuch
em:linewidth 2pt
em:moveto
em:lineto
em:point 1,10pt,20pt
em:line 1,2,3pt
em:line 1h,2v
em:line 1p,2v
em:graph fig.pcx
em:graph fig.bmp
em:graph fig.msp
em:graph nosuch.pcx
em:message hello there
em:silly
html:<a href="http://example.org/">
html:</a>
html:<a name="here">
html:<A HREF="#here">
html:<base href="http://example.org/">
html:<img src="x.gif">
html:<b>
html:
pn 8
pa 100 200
pa 300 400
fp
ip
da .1
dt .05
sp
sp .05
sh
sh .3
wh
bk
tx aaaa5555
tx 0f
ar 500 500 300 200 0 3.14
ia 500 500 300 200 0 6.4
ar 1 2 3
pn
pa x
unknown special
unknown=special
x
0 0 moveto
ps: a very long line that is longer than the space that there is in one line of output, so that it has to go somewhere else, 0 0 moveto (string with \( and spaces) pop % comment
ps:/x{1 2 3}def/y[1 2]def <abcd> pop
psfile=fig.eps hscale=x
xtex: something
src:12file.tex
pdf: something
dvipdfmx: x
postscriptbox{3in}{2in}{fig.eps}
postscriptbox {100.5pt}{200pt}{fig.eps}
postscriptbox{3in}{2in
psfile = fig.eps hscale = 40
psfile=fig.eps	hscale=40
/L1 { 2 } def
ps::[asis] x y z
ps::[inline] x y z
ps:[silly] x
'''.strip('\n').split('\n')

SEQUENCES = {
    'tpic': ['pn 10', 'pa 0 0', 'pa 500 100', 'pa 300 700', 'sh .5', 'fp', 'pa 0 0', 'pa 100 100', 'pa 200 0', 'pa 300 100', 'sp', 'pa 1 1', 'pa 50 50', 'da .1', 'pa 3 3', 'pa 400 400', 'dt .1',
             'sh', 'ar 100 100 50 50 0 7', 'wh', 'ia 100 100 50 50 0 7', 'bk', 'pa 1 1', 'pa 5 5', 'pa 9 1', 'ip', 'tx ffff0000', 'pa 1 1', 'pa 5 5', 'fp', 'pa 1 1', 'fp', 'pa 1 1', 'sp', 'fp', 'pn 20', 'pa 0 0', 'pa 10 10', 'sp 0.1', 'pa 0 0', 'pa 10 10', 'pa 20 0', 'sp -0.1',
             'pa 0 0', 'pa 10 10', 'pa 20 0', 'da -.2'],
    'em': ['em:linewidth 1pt', 'em:point 1', 'em:moveto', 'em:point 2', 'em:lineto', 'em:line 1,2', 'em:line 1,2,3pt', 'em:line 1h,2v,.4mm', 'em:point 3,1in,2in', 'em:line 2,3', 'em:line 7,8', 'em:lineto', 'PAGE', 'em:lineto', 'em:line 1,2'],
    'emgraph': ['em:graph fig.pcx', 'em:graph fig.pcx,2in', 'em:graph fig.pcx,2in,3in', 'em:graph fig.msp', 'em:graph fig.bmp', 'em:graph big.bmp,1in,1in', 'em:graph bad.bmp', 'em:graph fig16.pcx'],
    'color': ['color push Red', 'color push rgb 0 1 0', 'color pop', 'PAGE', 'color push Blue', 'PAGE', 'color pop', 'color pop', 'color pop', 'background gray .7', 'PAGE', 'color gray 0.2', 'PAGE', 'background White'],
    'ps': ['! /a 1 def', '! /b 2 def', 'ps::[begin] x', 'ps:: 1 0 0', 'ps::[end] y', 'ps: z', '" 1 1 moveto', 'ps: plotfile fig.eps', 'psfile=fig.eps', 'PAGE', 'landscape', 'ps:gsave currentpoint', '! /late 1 def'],
    'paper': ['papersize=5in,7in', 'PAGE', 'papersize=7in,5in', 'PAGE', 'PAGE', 'papersize=3in,3in', 'papersize=4in,4in'],
    'html': ['html:<a href="#there">', 'html:</a>', 'html:<a name="there">', 'html:</a>', 'PAGE', 'html:<a href="http://example.org/">', 'PAGE', 'html:</a>', 'html:<a name="x">', 'html:</a>', 'html:<a href="#x">', 'html:</a>', 'html:<a href="#none">', 'html:</a>', 'html:</a>', 'html:<a href="x.dvi#y">', 'html:<a href="z">', 'html:</a>'],
    'headers': ['header=one.pro', 'header={two.pro} pre={/p 1 def} post={/q 2 def}', 'header=one.pro', 'PAGE', 'header=big.pro'],
    'include': ['psfile=many.eps', 'PAGE', 'psfile=many.eps', 'psfile=needs.eps', 'psfile=binary.eps', 'psfile=cr.eps', 'psfile=crlf.eps', 'psfile=ctrl.eps', 'psfile=short.eps', 'psfile=supplied.eps', 'psfile=noend.eps'],
}

EPS = {
    'many.eps': '%!PS-Adobe-2.0 EPSF-2.0\n%%BoundingBox: (atend)\n%%DocumentNeededResources: font Times-Roman Courier\n%%+ font Symbol\n%%EndComments\n%%BeginFont: foo\n% keep\n%%EndFont\n1 1 moveto % x\n%%Trailer\n%%BoundingBox: 0 0 10 10\n%%EOF\n',
    'needs.eps': '%!PS\n%%BoundingBox: 0 0 9 9\n%%DocumentFonts: CMR10 CMMI10\n%%+ CMSY10 NoSuchFont\n%%EndComments\n/CMR10 findfont pop\n%%IncludeFont: CMR10\nshowpage\n',
    'binary.eps': b'%!PS\n%%BoundingBox: 0 0 9 9\n%%BeginBinary: 20\n' + bytes(range(5, 25)) + b'\n%%EndBinary\n%%BeginData: 3 Hex Lines\nab\ncd\nef\n%%EndData\n%%BeginData: 12\nab\n%%cd\nef\n%%EndData\n%%BeginBinary: 9999\nabc\n',
    'cr.eps': '%!PS\r%%BoundingBox: 0 0 9 9\r%%EndComments\r1 2 add pop\r% x\rshowpage\r',
    'crlf.eps': '%!PS\r\n%%BoundingBox: 0 0 9 9\r\n%%EndComments\r\n1 2 add pop\r\n% x\r\nshowpage\r\n',
    'ctrl.eps': '\x04%!PS\n%%BoundingBox: 0 0 9 9\n\x041 2 \x04add pop\nshowpage\n\x04',
    'short.eps': '%!PS',
    'supplied.eps': '%!PS\n%%BoundingBox: 0 0 9 9\n%%DocumentSuppliedFonts: CMTI10\n%%DocumentNeededFonts: CMTI10 CMBX10\n%%VMusage: 100 2000\n%*Font: cmr10 9.96265 9.96265 41:e0000008\n%*Font: cmmi7 6.97385 6.97385 61:8\n%*Font: nosuch 5 5 61:8\n%*Font: ptmr8r 10 10 41:ff\n%%EndComments\n/cmr10 findfont 10 scalefont setfont (ABC) show\n',
    'noend.eps': '%!PS\n%%BoundingBox: 0 0 9 9\n1 2 add pop',
    'one.pro': '%%VMusage: 10 20\n/one 1 def\n', 'two.pro': '/two 2 def', 'big.pro': '%%VMusage: 0 900000\n' + '% comment line\n' * 50,
}


def pictures():
    row = bytes((0xAA, 0x55, 0xF0, 0x0F))
    pcx = struct.pack('<4B6H', 10, 5, 1, 1, 0, 0, 31, 15, 300, 300) + b'\0' * 48 + b'\0\1' + struct.pack('<H', 4) + b'\0' * 58
    pcx16 = struct.pack('<4B6H', 10, 5, 1, 1, 0, 0, 31, 15, 300, 300) + bytes(i * 5 for i in range(48)) + b'\0\4' + struct.pack('<H', 4) + b'\0' * 58
    runs = b''.join(b'\xc1' + bytes([c]) if c >= 0xC0 else bytes([c]) for c in row)
    msp = struct.pack('<16H', 0x6144, 0x4D6E, 32, 16, 1, 1, 1, 1, 300, 300, 0, 0, 0, 0, 0, 0)
    def bmp(bits, wide, high, data, colors=0, packed=0):
        pal = b''.join(struct.pack('<4B', i * 37 & 255, i * 91 & 255, i * 13 & 255, 0) for i in range(1 << bits)) if bits < 24 else b''
        return b'BM' + struct.pack('<IHHI', 54 + len(pal) + len(data), 0, 0, 54 + len(pal)) + struct.pack('<IiiHHIIiiII', 40, wide, high, 1, bits, packed, len(data), 11811, 11811, colors, 0) + pal + data
    r = random.Random(3)
    return {'fig.pcx': pcx + runs * 16, 'fig16.pcx': pcx16 + b'\xc4\x12' * 64, 'fig.msp': msp + row * 16, 'fig.bmp': bmp(1, 32, 16, row * 16),
            'big.bmp': bmp(24, 20, 20, bytes(r.randrange(256) for _ in range(1200))), 'bmp4.bmp': bmp(4, 16, 9, bytes(r.randrange(256) for _ in range(72))),
            'bmp8.bmp': bmp(8, 16, 9, bytes(r.randrange(128) for _ in range(144))), 'rle8.bmp': bmp(8, 16, 4, b'\5\3\0\3\1\2\3\0\4\7\0\0' * 3 + b'\0\1', packed=1),
            'rle4.bmp': bmp(4, 16, 4, b'\5\x34\0\4\x12\x34\7\x7f\0\0' * 3 + b'\0\1', packed=2), 'bad.bmp': b'BMxx'}


def map_fonts():
    """TeX names of the font map with a TFM file, and the characters each has."""
    tfm = {}
    for base, _, names in os.walk(os.path.join(DIST, 'tfm')):
        for n in names:
            tfm.setdefault(n[:-4], os.path.join(base, n))
    out, step = [], 1 if os.environ.get('DVIPS_FONTS') else 40
    for line in read(os.path.join(ROOT, 'texlive-release/texmf-var/fonts/map/dvips/updmap/psfonts.map')).decode('latin-1').split('\n'):
        name = line.split(' ')[0]
        if line[:1] not in ('', '%', '*', '#', ';', ' ') and name in tfm:
            out.append(name)
    for name in out[::step]:
        chars = tfm_chars(tfm[name])
        if chars:
            yield name, chars


def virtual_fonts(n):
    all = []
    for base, _, names in os.walk(os.path.join(DIST, 'vf')):
        all += [os.path.join(base, x) for x in names]
    all.sort()
    for p in all[::max(1, len(all) // n)]:
        t = p.replace('/vf/', '/tfm/')[:-3] + '.tfm'
        if os.path.exists(t):
            yield os.path.basename(p)[:-3], tfm_chars(t)


def font_page(name, chars, at=10 * SP):
    d = Dvi().page().down(10 * SP).font(name, at)
    for i, c in enumerate(chars):
        d.text(bytes([c])).right((i % 5) * SP)
        if i % 30 == 29:
            d.push().down(i // 30 * 12 * SP)
    return d.done()


def pk(chars, design=10 << 20, ppp=600, check=0, preamble=None, flag=0):
    """A PK font: `chars` maps codes to lists of rows of '.' and '#', stored as bitmaps."""
    b = bytearray(b'\xf7\x59\x00' + u(design, 4) + u(check, 4) + u(round(ppp / 72.27 * 65536), 4) * 2)
    for code, rows in chars.items():
        w, h = len(rows[0]) if rows else 0, len(rows)
        bits = ''.join(rows).replace('.', '0').replace('#', '1')
        bits += '0' * (-len(bits) % 8)
        data = bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))
        body = u(code, 1) + u(500000, 3) + u(w + 2, 1) + u(w, 1) + u(h, 1) + u(-1, 1) + u(h - 1, 1) + data
        b += bytes([14 << 4 | len(body) - 1 >> 8 & 3]) + u(len(body) - 1, 1) + body
    b += b'\xf5' + b'\xf6' * (-len(b) % 4)
    return bytes(b)


GLYPHS = {65: ['..##..', '.#..#.', '######', '#....#'], 66: ['####', '#..#', '####'], 97: ['#' * 40] * 30, 98: ['#.' * 20, '.#' * 20] * 9, 99: [], 200: ['#']}


def cases():
    docs = dict(documents())
    for name, data in docs.items():
        yield 'doc-' + name, {'doc.dvi': data, **FILES}, ['doc'], EPOCH
        for flag in ('-q', '-Ppdf', '-z', '-K', '-E', '-D 300', '-t landscape', '-V', '-Z -V -D300', '-a', '-i -S1', '-r -N', '-R2', '-j0', '-noptex', '-noomega', '-G -U', '-m -s'):
            yield 'doc-%s %s' % (name, flag), {'doc.dvi': data, **FILES}, flag.split() + ['doc'], EPOCH

    for o in option_cases():
        args = [w.replace('#', ' ') for w in ([o[:2], o[3:]] if o.startswith('-o ') else o.split(' '))]
        for name in ('tex-counts', 'latex-graphics'):
            data = docs[name]
            files = {'doc.dvi': data, 'own.map': OWN_MAP, 'none.map': '% nothing\n', 'a': None, 'doc.xyz': data, 'doc.xyz.dvi': data, **FILES}
            if not any(w.startswith('doc') or w == 'nosuch' for w in args):
                args = args + ['doc']
            yield 'option-%s %s' % (name, o), files, args, EPOCH

    pics = {**FILES, **EPS, **pictures(), 'fig.eps.gz': gzip.compress(FIG.encode(), mtime=0)}
    for i, s in enumerate(SPECIALS):
        for flags in ([], ['-z', '-R2'], ['-R0', '-q'], ['-K', '-a']):
            yield 'special-%s %s' % (s[:50], ' '.join(flags)), {'doc.dvi': specials(s), **pics}, flags + ['doc'], EPOCH
    yield 'special-later', {'doc.dvi': specials('', 'PAGE', *(x for x in SPECIALS if 'nosuch.pro' not in x and 'passwd' not in x)), **pics}, ['doc'], EPOCH
    for name, s in SEQUENCES.items():
        for flags in ([], ['-z'], ['-r', '-S1'], ['-pp', '2'], ['-E'], ['-i', '-S1'], ['-D300', '-K'], ['-a', '-C2', '-S1']):
            yield 'sequence-%s %s' % (name, ' '.join(flags)), {'doc.dvi': specials(*s), **pics}, flags + ['doc'], EPOCH
    for p in pictures():
        yield 'picture-' + p, {'doc.dvi': specials('em:graph ' + p, 'em:graph %s,30mm,20mm' % p), **pics}, ['doc'], EPOCH
    for seed, p in enumerate(('fig.pcx', 'fig16.pcx', 'fig.msp', 'fig.bmp', 'big.bmp')):
        for i, b in enumerate(damaged(pictures()[p], seed, 5)):
            yield 'picture-damaged-%s-%d' % (p, i), {'doc.dvi': specials('em:graph x' + p[-4:]), 'x' + p[-4:]: b}, ['doc'], EPOCH
    for p in EPS:
        yield 'include-' + p, {'doc.dvi': specials('psfile=' + p), **pics}, ['doc'], EPOCH
        yield 'include-K-' + p, {'doc.dvi': specials('psfile=' + p), **pics}, ['-K', '-q', 'doc'], EPOCH

    for name, chars in map_fonts():
        r = random.Random(name)
        some = sorted(r.sample(chars, min(len(chars), 12)))
        yield 'font-' + name, {'doc.dvi': font_page(name, some)}, ['doc'], EPOCH
        yield 'font-all-' + name, {'doc.dvi': font_page(name, chars, 24 * SP)}, ['-q', 'doc'], EPOCH
    for name, chars in virtual_fonts(400 if os.environ.get('DVIPS_FONTS') else 40):
        yield 'virtual-' + name, {'doc.dvi': font_page(name, chars)}, ['doc'], EPOCH
    for name in ('cmr10', 'ptmr8r', 'pzdr'):
        yield 'font-missing-char-' + name, {'doc.dvi': font_page(name, [1, 65, 200, 255])}, ['doc'], EPOCH

    own = {'mine.600pk': pk(GLYPHS), 'mine.tfm': read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm'))}
    for flags in ([], ['-Z'], ['-D300'], ['-bitmapfontenc', 'off'], ['-bitmapfontenc', 'strict'], ['-S1', '-i'], ['-X600', '-Y300'], ['-E']):
        yield 'pk-own ' + ' '.join(flags), {'doc.dvi': font_page('mine', [65, 66, 97, 98, 99, 65, 200]), **own}, flags + ['doc'], EPOCH
    for i, b in enumerate(damaged(own['mine.600pk'], 5, 40)):
        yield 'pk-damaged-%d' % i, {'doc.dvi': font_page('mine', [65, 66, 97, 98]), **own, 'mine.600pk': b}, ['doc'], EPOCH
    for p in sorted(os.listdir(os.path.join(DIST, 'pk/ljfour/public/cm/dpi600'))) if os.path.isdir(os.path.join(DIST, 'pk/ljfour/public/cm/dpi600')) else []:
        name = p[:-3]
        t = os.path.join(DIST, 'tfm/public/cm', name + '.tfm')
        if os.path.exists(t):
            for flags in (['-V'], ['-V', '-Z'], ['-V', '-r']):
                yield 'pk-%s %s' % (name, ' '.join(flags)), {'doc.dvi': font_page(name, tfm_chars(t))}, flags + ['doc'], EPOCH

    for name, k in {'mag': dict(mag=2000), 'mag0': dict(mag=0), 'kind3': dict(kind=3), 'kind5': dict(kind=5), 'comment': dict(comment=b'(\\)\n\xe9 long' * 9), 'units': dict(num=1, den=1000)}.items():
        yield 'dvi-' + name, {'doc.dvi': sample(**k)}, ['doc'], EPOCH
    odd = Dvi().page().font('cmr10')
    odd.raw(b'\x89' + u(5 * SP, 4) + u(5 * SP, 4) + b'\x85\x41\x8f\x02' + b'\x93\x90\x00\x01\x94\x99\x01\x02\x03\x9d\x05\x98\xa1\xa2\x7f\xa6\xa7\xff\xab')
    yield 'dvi-commands', {'doc.dvi': odd.rule(-1, 5).rule(5 * SP, 0).rule(1, 1).push().push().pop().pop().text('xyz').done()}, ['doc'], EPOCH
    deep = Dvi().page().font('cmr10')
    yield 'dvi-deep', {'doc.dvi': deep.raw(b'\x8d' * 60 + b'A' + b'\x8e' * 60).done()}, ['doc'], EPOCH
    yield 'dvi-pop-too-often', {'doc.dvi': Dvi().page().pop().done()}, ['doc'], EPOCH
    yield 'dvi-no-pages', {'doc.dvi': Dvi().done()}, ['doc'], EPOCH
    yield 'dvi-empty-pages', {'doc.dvi': Dvi().page().page().page().done()}, ['doc'], EPOCH
    yield 'dvi-many-pages', {'doc.dvi': sample(pages=150)}, ['doc'], EPOCH
    many = Dvi().page()
    for i in range(300):
        many.font('cmr10', (10 + i) * SP // 4).text('A')
    yield 'dvi-many-fonts', {'doc.dvi': many.done()}, ['doc'], EPOCH
    yield 'dvi-many-fonts-S', {'doc.dvi': many.done()}, ['-S1', '-V', 'doc'], EPOCH
    yield 'font-nosuch', {'doc.dvi': sample(name='nosuchfont')}, ['doc'], EPOCH
    yield 'font-area', {'doc.dvi': sample(name='somewhere/cmr10')}, ['doc'], EPOCH
    yield 'font-checksum', {'doc.dvi': Dvi().page().font('cmr10', check=12345).text('A').done()}, ['doc'], EPOCH
    yield 'font-checksum-hushed', {'doc.dvi': Dvi().page().font('cmr10', check=12345).text('A').done()}, ['doc'], {**EPOCH, 'TEX_HUSH': 'checksum'}
    for hush in ('all', 'readable', 'special', 'lostchar'):
        yield 'hush-' + hush, {'doc.dvi': specials('silly', 'em:silly', 'html:x', 'psfile=nosuch'), **pics}, ['doc'], {**EPOCH, 'TEX_HUSH': hush}

    small = docs['latex-graphics']
    for i, b in enumerate(damaged(small, 1, 150)):
        yield 'damaged-graphics-%d' % i, {'doc.dvi': b, **FILES}, ['doc'], EPOCH
    for i, b in enumerate(damaged(docs['platex-tate'], 2, 80)):
        yield 'damaged-tate-%d' % i, {'doc.dvi': b}, ['doc'], EPOCH
    for i, b in enumerate(damaged(specials(*SEQUENCES['tpic'], *SEQUENCES['color']), 3, 80)):
        yield 'damaged-specials-%d' % i, {'doc.dvi': b}, ['doc'], EPOCH
    for n in (0, 1, 14, 40, 100, len(small) // 2, len(small) - 10, len(small) - 200):
        yield 'cut-%d' % n, {'doc.dvi': small[:n], **FILES}, ['doc'], EPOCH
    pfb = read(os.path.join(DIST, 'type1/public/amsfonts/cm/cmr10.pfb'))
    for i, b in enumerate(damaged(pfb, 4, 100)):
        yield 'damaged-pfb-%d' % i, {'doc.dvi': sample(), 'cmr10.pfb': b}, ['doc'], {**EPOCH, 'T1FONTS': '.', 'TEXPSHEADERS': '.:'}
    vf = read(os.path.join(DIST, 'vf/adobe/times/ptmr7t.vf'))
    for i, b in enumerate(damaged(vf, 6, 80)):
        yield 'damaged-vf-%d' % i, {'doc.dvi': sample(name='ptmr7t'), 'ptmr7t.vf': b}, ['doc'], EPOCH

    for name, conf in CONFIGS.items():
        yield 'config-' + name, {'doc.dvi': docs['tex-counts'], 'config.own': conf, 'own.map': OWN_MAP, **FILES}, ['-Pown', 'doc'], EPOCH
        yield 'config-home-' + name, {'doc.dvi': docs['tex-counts'], '.dvipsrc': conf, 'own.map': OWN_MAP, **FILES}, ['doc'], {**EPOCH, 'HOME': '.', 'DVIPSRC': './.dvipsrc'}
    yield 'config-printer', {'doc.dvi': docs['tex-counts'], 'config.mine': 'o x.out\nt a3\n'}, ['doc'], {**EPOCH, 'PRINTER': 'mine'}
    yield 'config-printer-none', {'doc.dvi': docs['tex-counts']}, ['doc'], {**EPOCH, 'PRINTER': 'mine'}
    yield 'config-debug', {'doc.dvi': docs['tex-counts']}, ['doc'], {**EPOCH, 'DVIPSDEBUG': '1'}
    yield 'config-nul-line', {'doc.dvi': docs['tex-counts'], '.dvipsrc': b'\x00:2\n'}, ['doc'], {**EPOCH, 'HOME': '.', 'DVIPSRC': './.dvipsrc'}
    yield 'special-kpath-raw-warn', {'doc.dvi': specials(b'$.\xb3:</a>')}, ['-R0', '-q', 'doc'], EPOCH

    yield from upstream()


CONFIGS = {
    'all': 'b 2\nm 300000\nM cx landscape\no out%d.ps\nO 1in,1in\np own.map\nr\nR 300 600\nD 300\nX 300\nY 300\nK\nL0\nU\ne 5\nq0\nf0\nG\nh special.pro\nN0\nZ\nj0\nt a4\n',
    'bad': 'b\nb 5000\nm\nM\nD\nD 5\nX\nX 5\nY\nY 5\nx\ne\ne -3\nh\nt\nc\nP\nT\nV\nS\nH\np\np +\nQ\n$ what\n@+ x\n\n',
    'paper': '@\n@ mine 5in 7in\n@+ ! %%DocumentPaperSizes: mine\n@+ %%BeginPaperSize: mine\n@+ mine\n@+ %%EndPaperSize\n@ other 7in 5in\n@+ other\n',
    'scale': 'x 500\n', 'scale-y': 'y 500\n', 'secure': 'z0\nE echo hello > made.txt\n', 'secure1': 'z1\nE echo hello > made.txt\n', 'secure2': 'z2\nh /etc/passwd\n',
    'sections': 'i 1\n', 'warning': 'W this is a warning\n', 'encoding': 'bitmapfontenc strict\n', 'encoding-bad': 'bitmapfontenc x\n', 'rotate': 'landscaperotate\nt landscape\n', 'l-bad': 'lx\n',
    'filter': 'f\n', 'reverse': 'r\ns\na\nF\n', 'quoted': 'o "out put.ps"\n', 'pipe': 'o |cat > made.ps\n', 'paths': 'T .\nP .\nV .\nS .\nH .:\n', 'extra': 'p +own.map\n', 'comment': '% x\n* y\n# z\n; a\n= b\n x\n', 'c': 'c pdf\n', 'I': 'I\n', 'n': 'n\n',
}


def upstream():
    """What the programs' own tests run."""
    data = {n: read(os.path.join(UP, n)) for n in os.listdir(UP) if os.path.isfile(os.path.join(UP, n))}
    here = {**EPOCH, 'TEXFONTS': '.:', 'VFFONTS': '.:', 'TEXPSHEADERS': '.:', 'TEXPICTS': '.', 'ENCFONTS': '.:', 'TEXFONTMAPS': '.:'}
    for n in sorted(data):
        if n.endswith(('.dvi', '.xdv')):
            fonts = {k: v for k, v in data.items() if not k.endswith(('.tex', '.xps', '.ps')) or k in ('config.ps',)}
            for flags in ([],) if n.startswith('overflow') else ([], ['-K1'], ['-Ppdf'], ['-D', '300'], ['-u', 'lm.map'], ['-u', 'upjf.map'], ['-u', 'psfonts.map', '-Z'], ['-noptex'], ['-noomega']):
                yield 'upstream-%s %s' % (n, ' '.join(flags)), fonts, flags + [n, '-o', 'out.ps'], here
                yield 'upstream-system-%s %s' % (n, ' '.join(flags)), {n: data[n]}, flags + [n, '-o', 'out.ps'], EPOCH
