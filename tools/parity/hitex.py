#!/usr/bin/env python3
"""Parity tests for hitex against the program built from TeX Live's own source (texlive-release/bin/ref).

usage: hitex.py [-k SUBSTRING] [-v] [--new DIR]
The documents are those of tex.py and more with HiTeX's own primitives. The HINT files have to be equal in every
byte; so fonts are taken whole (-no-subset). What `-subset` leaves of a font is up to the
program, but its characters must look as in the whole font.
"""
import argparse, os, random, re, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tex, texprof

ROOT, REF = tex.ROOT, texprof.REF
SOURCE = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/hitexdir/tex')
PLAIN = '\\catcode`\\{=1 \\catcode`\\}=2 \\catcode`\\$=3 \\catcode`\\&=4 \\catcode`\\#=6 \\catcode`\\^=7 \\catcode`\\_=8 '

WORDS = ('it is a truth universally acknowledged that every single man in possession of good fortune must be wanting for difficult '
         'efficient offices waffle AVAST Typography, hyphenation; international -- communication --- representative ``quoted\'\' text').split()


def prose(n, seed=1):
    r = random.Random(seed)
    return ' '.join(r.choice(WORDS) for _ in range(n)) + '.\n'


SHOW = '\\tracingoutput=1 \\showboxbreadth=9999 \\showboxdepth=99 \\tracingonline=0 '
DOCS = {
    'hello': 'Hello world!\\bye\n',
    'prose': prose(400) + '\n' + prose(300, 2) + '\\bye\n',
    'sections': '\\beginsection One\n\n' + prose(80) + '\\medskip\\noindent{\\bf Bold} {\\it italic text\\/} {\\sl slanted} {\\tt typewriter}\\par\\bigskip\\hrule\\vskip 3pt plus 1fil ' + prose(40, 3) + '\\bye\n',
    'math': prose(20) + '$a+b=\\sqrt{x^2+y_1^2}$, $\\sum_{i=0}^n {i\\over 2}$ ' + prose(20, 4) + '$$\\int_0^\\infty e^{-x^2}\\,dx={\\sqrt\\pi\\over2}\\eqno(1)$$ ' + prose(20, 5)
            + '$$\\left(\\matrix{a&b\\cr c&d}\\right)\\leqno{\\rm(ii)}$$' + '$$\\eqalign{a&=b\\cr c&=d+e+f\\cr}$$' + '$$\\displaylines{x\\cr\\hfill y\\cr}$$\n\n$$z$$' + prose(9, 6) + '\\bye\n',
    'math-skips': '\\abovedisplayskip=20pt \\belowdisplayshortskip=3pt plus 1fill \\predisplaypenalty=77 \\postdisplaypenalty=-20000 x$$y$$ \\hangindent=20pt \\hangafter=1 ' + prose(50) + '$$w$$' + prose(20) + '\\bye\n',
    'tables': '\\halign{#\\hfil&\\quad\\hfil#\\cr one&two\\cr three&four\\cr\\noalign{\\hrule}\\multispan2 wide\\hfil\\cr}\n\\halign to\\hsize{#\\hfil\\tabskip=0pt plus 1fil&#\\cr a&b\\cr}\\halign spread 20pt{#&#\\cr a&b\\cr}\\settabs 4\\columns\n\\+a&b&c&d\\cr\n\\valign{\\hbox{#}&\\vfil\\hbox{#}\\cr a&b\\cr c&d\\cr}\\bye\n',
    'leaders': '\\line{a\\dotfill b}\\line{a\\hrulefill b\\cleaders\\hbox{xy}\\hskip 40pt\\xleaders\\hbox{zw}\\hskip 50pt plus 1fil}\\leaders\\hrule\\vskip 10pt \\bye\n',
    'boxes': '\\setbox1\\hbox to 100pt{a\\hfil b}\\copy1 \\hbox spread 10pt{\\copy1}\\hbox to 20pt{wide words}\\hbox to 200pt{a b c}\\vbox to 50pt{a\\vfil b}\\vtop{x\\hbox{y}}z\\vtop{\\hbox{x}\\hbox{y}}\\vbox{\\hsize=100pt '
             + prose(40) + '}\\raise 3pt\\hbox{r}\\lower2pt\\vbox{\\hrule height 2pt width 3pt depth 4pt}\\moveleft 3pt\\hbox{m}\\vrule height 9pt \\ \\vrule width 3pt \\unhcopy1 \\par\\unvbox2 \\bye\n',
    'relative': '\\hbox to 0.5\\hsize{half\\hfil}\\hbox to \\hsize{all\\hfil x}\\hbox spread .1\\hsize{x\\hfil}\\vbox to .3\\vsize{a\\vfil b}\\vbox{\\hsize=.5\\hsize ' + prose(50)
                + '}\\dimen1=.25\\hsize \\advance\\dimen1 by 3pt \\hbox to\\dimen1{\\hfil}\\advance\\hsize by -30pt ' + prose(40) + '\\bye\n',
    'relative-show': '\\setbox1\\hbox to 0.5\\hsize{half\\hfil\\hbox to 2\\vsize{}}\\showbox1 \\dimen0=.5\\hsize \\advance\\dimen0 by .25\\vsize \\multiply\\dimen0 by 3 \\divide\\dimen0 by 2 \\showthe\\dimen0 {\\global\\dimen2=\\dimen0 \\dimen0=1pt}'
                     '\\setbox2\\vbox to\\dimen0{\\hbox to\\dimen2{}}\\showbox2 \\vbadness=0 \\hbadness=0 \\setbox3\\vbox to 1.2\\vsize{\\unvbox2}\\showbox3 \\bye\n',
    'paragraphs': '\\leftskip=10pt \\rightskip=0pt plus 20pt ' + prose(50) + '\\par\\parshape 3 0pt 200pt 10pt 190pt 20pt .5\\hsize ' + prose(80, 7) + '\\par\\hangindent=-30pt\\hangafter=-3 ' + prose(80, 8)
                  + '\\par\\looseness=1 ' + prose(60, 9) + '\\par{\\baselineskip=20pt plus 1pt\\lineskip=3pt\\lineskiplimit=2pt ' + prose(60) + '\\par}\\offinterlineskip ' + prose(50) + '\\par\\nointerlineskip\\hbox{x}\\hbox{y}\\bye\n',
    'hyphens': '\\tolerance=10 inter\\-national dis\\discretionary{-}{q}{ab}cc ' * 5 + '\\hyphenation{type-writer un-usual}\\pretolerance=-1 \\showhyphens{difficult hyphenation typewriter} \\hsize=100pt ' + prose(90) + '\\bye\n',
    'showpar': SHOW + '\\hsize=150pt \\pretolerance=-1 \\setbox1\\vbox{' + prose(40) + '}\\showbox1 \\tracingparagraphs=1 ' + prose(30) + '\\par\\showlists x$y$z\\showlists\\bye\n',
    'insertions': 'A\\footnote*{A note.} b\\footnote{$^2$}{Another ' + prose(30) + '}\\topinsert\\centerline{Top}\\endinsert\\midinsert mid\\endinsert\\pageinsert page\\endinsert ' + prose(30) + '\\vadjust{\\kern 3pt}x\\vadjust{\\hbox{y}}\\bye\n',
    'penalties': 'a\\penalty100 b\\break c\\nobreak d\\penalty-30000 e\\penalty 30000 f\\allowbreak\\par\\penalty-500\\eject\\vfill\\eject\\supereject\\goodbreak\\smallbreak x\\mark{m}y\\kern3pt z\\/\\kern1em w\\mskip3mu\\bye\n',
    'whatsits': '\\openout3=side \\write3{a \\number\\pageno}\\immediate\\write3{b}\\closeout3 x\\special{hello}\\special shipout{later \\number\\pageno}\\message{\\number\\pageno}\\language=3 abc \\language0 \\setlanguage2 q'
                '\\openout4=other\\immediate\\write4{x}\\write16{\\the\\baselineskip}\\vfill\\write-1{log}\\bye\n',
    'colors': 'a\\HINTcolor{FG \\#102030}b\\HINTendcolor c \\HINTcolor{FG{1 0 0}BG{0 1 0}}d\\HINTendcolor ' + prose(30) + '\\HINTcolor{fg rgb {255 0 0}}' + prose(100) + '\\HINTendcolor\\bye\n',
    'color-words': r'''\HINTdefaultcolor{day{fg rgb{0.1 0.2 0.3}bg rgb{1 1 1}}night{fg rgb{0.9 0.9 1}bg rgb{0 0 0}}}
\HINTdefaultlinkcolor{day{fg rgb{0 0 1}}}\HINTlinkcolor{day{fg cmyk{0 1 1 .5}}}\HINTcolor{fg gray .5}a\HINTendcolor
\HINTcolor{day{normal{fg rgb{1 0 0}}mark{fg rgb{0 1 0}bg rgb{0 0 1}}focus{fg rgb{0.5 .5 .5 }}}night{normal{fg RGB{10 20 30}}}}b\HINTendcolor
\HINTcolor{rgb{-1 2 3}}c\HINTendcolor\HINTcolor{rgb{.1,.2,.3,.4}}d\HINTendcolor\HINTdefaultcolor{rgb{0 0 0}}\HINTdefaultlinkcolor{x}\HINTcolor{}\HINTcolor x \HINTcolor{nonsense}\bye
''',
    'links': 'x\\HINTdest name{one}glue x \\HINTstartlink goto name{one}go\\HINTendlink\\ \\HINTstartlink goto num 3 there\\HINTendlink\\HINTdest num 3 top\\HINTdest num 4 bot\\HINTdest name{one}\\par\\HINTdest name{v}y '
             '\\HINToutline goto name{one} depth 0{First}\\HINToutline goto name{v} depth 1{Second $x$}\\HINToutline goto num 3 0{Third}\\HINToutline goto name{nowhere} depth 300{Fourth}\\bye\n',
    'links-bad': '\\HINTdest x\\HINToutline name{x} y{t}a\\HINTendlink\\bye\n',
    'links-nested': 'a\\HINTstartlink goto name{x}b\\HINTstartlink goto name{y}c\\bye\n',
    'links-vertical': '\\HINTstartlink goto name{x}\\bye\n',
    'labels-many': ''.join('x\\HINTdest num %d \\HINTstartlink goto num %d y\\HINTendlink\n\n' % (i, 299 - i) for i in range(300)) + '\\bye\n',
    'images': 'x\\HINTimage=pic.png \\HINTimage=pic.png width 100pt \\HINTimage pic.png height .5\\vsize \\HINTimage=pic.jpg width 20pt height 30pt \\par\\HINTimage=pic.jpg \\showlists\\bye\n',
    'template': r'''\HINTsetpage 2 = second priority 7 width 1.2\hsize height 1.1\vsize {\maxdepth=3pt\topskip=8pt\HINTstream0 \vfil\hbox to\hsize{foot\hfil}\HINTstream\footins
\HINTsetstream\footins=preferred 0 next 0 ratio 500{\hsize=200pt\count\footins=800 \skip\footins=5pt plus 1pt\dimen\footins=2in \HINTbefore={\vskip3pt\hrule}\HINTafter={x\par}\topskip=2pt}}
\HINTsetpage 1 = {\HINTstream0}\showlists a\footnote*{b}\HINTsetpage 0 = zero {}\HINTsetpage 300 = x{}\HINTsetstream 3 = {}\HINTbefore={}\HINTstream 0 \bye
''',
    'many-values': ''.join('\\hbox{a\\kern%dpt b\\penalty%d c\\hskip %dpt plus %dpt}\\vskip%dpt\n' % (i, i * 7 + 3, i, i, i) for i in range(290)) + '\\bye\n',
    'many-shapes': ''.join('{\\leftskip=%dpt\\baselineskip=%dpt ' % (i, i + 9) + prose(14, i) + '\\par}\n' for i in range(120)) + '\\bye\n',
    'many-extents': ''.join('\\hbox to %d.5pt{a}\\hbox to .%03d\\hsize{\\hfil}\n' % (i, i) for i in range(200)) + '\\bye\n',
    'many-discs': '\\hsize=3in ' + ''.join('a\\discretionary{x}{%d}{%d}b ' % (i, i * i) for i in range(300)) + '\\bye\n',
    'fonts': '\\font\\a=cmr7 scaled 1500 \\font\\b=cmr10 at 12.5pt \\font\\c=cmsy10 \\font\\d=nosuch \\a Seven {\\b Twelve ff} \\c AB\\spaceskip=4pt plus 2pt \\tenrm a b\\font\\e=cmtt10 \\hyphenchar\\e=-1 \\e x y\\fontdimen2\\e=9pt \\nullfont z\\bye\n',
    'utf8': '\\catcode`é=11 \\catcode`→=13 \\def→{arrow}\\defé#1é{[#1]}\\def\\été{summer}→ \\été \\é éxé \\message{é→\\string→\\meaning→\\été\\number`é \\uppercase{éà}\\lowercase{ÉÀ}}\\lccode`é=233 \\showthe\\lccode`Я \\char233 \\char"416 é^^c3^^a9\\bye\n',
    'utf8-bad': 'a\\message{x\xff\xc3(}\\catcode`\\\xc3=11 \xe2\x82 b\xf8\\bye\n',
    'codes': '\\mathcode"100="1234567 \\showthe\\mathcode"100 \\delcode"200="12345 \\showthe\\delcode"200 \\sfcode"300=1500 \\showthe\\sfcode"300 \\mathchardef\\q="1234 \\showthe\\q\\chardef\\p="1F600 \\showthe\\p\\show\\p\\show\\q\\catcode"110000=1 $\\mathcode`a="7161 a\\mathchar"7141$\\catcode"FFFF=16 \\bye\n',
    'state': '\\showthe\\HINTversion\\showthe\\HINTminorversion\\show\\HINTcolor\\show\\HINTimage\\showthe\\prevdepth\\hbox{x}\\showthe\\prevdepth\\nointerlineskip\\showthe\\hsize\\showthe\\vsize{\\hsize=3in\\showthe\\hsize}\\global\\hsize=4in\\showthe\\hsize\\showthe\\pagetotal\\showthe\\pagegoal\\showthe\\lastskip\\bye\n',
    'state-late': 'x\\vfill\\penalty3 \\showthe\\lastpenalty\\kern3pt\\showthe\\lastkern\\vskip3pt\\showthe\\lastskip\\showthe\\pagetotal\\showlists\\setbox1\\vsplit255 to 3pt \\setbox2\\vbox{a\\vskip3pt b\\vskip 4pt c}\\setbox3\\vsplit2 to 12pt \\showbox2\\showbox3 \\unskip\\unpenalty x\\hskip3pt\\unskip\\showlists\\bye\n',
    'nothing': '\\end\n',
    'only-write': '\\immediate\\write16{x}\\end\n',
}
WIDE = {
    'wide-fonts': r'''\tracingfonts=1 \tracinglostchars=2
\font\a=lmroman10-regular at 11pt
\font\b=lmroman10-regular
\font\c=[YinshuiZhuqueFang-Regular] scaled 1200
\font\d=file:texgyretermes-italic.otf at 9.3pt
\font\e=lmroman10-regular:liga
\font\f=nosuchfont
\font\g=cmr10 at 12pt
\font\h={texgyretermes-italic} at 14pt
\font\i=[cmr10
\message{\fontname\a:\fontname\c:\fontname\f:\the\fontdimen1\d:\the\fontdimen2\a:\the\fontdimen5\a:\the\fontdimen6\d}
\message{\the\fontdimen1\a:\the\fontdimen2\c:\the\fontdimen5\c:\the\fontdimen6\c:\the\fontdimen7\d:\the\fontdimen5\d:\the\fontdimen5\b}
\message{\the\fontcharwd\d`f:\the\fontcharht\d`f:\the\fontchardp\d`f:\the\fontcharic\d`f}
\a Hello AVAV To fi ffl office, W. A. Tö äöü “quotes” — dash. Ελλάδα
\b More text of the same font, naïve façade.\par
\c DejaVu: AVAWA fi Ελλάδα Жук → ∞ \char"1D400 \par
\d Italics f\/f \'e \"o T.V. AV office \char"E9 \par
\setbox0=\hbox{\a AVfi\d ff\/\c \char"1D400 x\char"1D401 é}
\showboxbreadth=100 \showboxdepth=10
\tracingonline=1
\showbox0
\hbox{\a \accent"60 a \accent`^ o}
$\textfont1=\d a+b$
\bye
''',
    'wide-text': r'''\font\a=lmroman10-regular at 11pt
\font\c=[YinshuiZhuqueFang-Regular] scaled 1200
\font\ci=[YinshuiZhuqueFang-Regular](0) at 7pt
\font\cx=[YinshuiZhuqueFang-Regular](0:foo at 7pt
\font\l=lmmono10-regular
\tracinglostchars=2 \tracingonline=1
\c x中y\char"6587 \char"4E2D z \ci 中. Mixed \c a\ci b\a c\tenrm d\a e
\setbox1\hbox{\c 中x\char"6587 }\showboxbreadth99 \showboxdepth9 \showbox1
\message{\the\wd1:\the\fontcharwd\c"4E2D:\the\fontcharwd\c"1E400:\iffontchar\c"4E2D yes\else no\fi:\iffontchar\a"4E2D yes\else no\fi}
\a before missing漢after and漢 more\par
\hsize=2in Typographical hyphenation considerations necessitate extraordinarily complicated paragraphs, notwithstanding e\'tude \"Uber. \hyphenchar\a=-1 Typographical hyphenation.\par
\def\x{abcdefghijklmnopqrstuvwxyzabcdef}\x\x\x\x\x\x\x\x\x\x\par
\fontdimen2\a=5pt \fontdimen8\a=1pt \a a b \fontdimen9\cx=1pt
\textfont0=\a \scriptfont0=\ci \scriptscriptfont0=\ci
$x+(2^3_a) \mathaccent"0060 a \mathaccent"0060 A \sqrt{2} \left(\vbox to 30pt{}\right)$
$$\sum_{i=1}^n x_i = 0 \eqno(1)$$
\a\accent"C5 a \accent"2C6 o \accent96 E f\/f \char102\char105 \c\accent"4E2D a
\l mono text -- done. \hbox to 3in{\c spread out\hfil}
\a e^^^^0301 x \par e\char"0301 \char"0327 z \c e\char"0301 x\char"0327 \char"0308 Q
\discretionary{\a a-}{\c b}{\l c}
\bye
''',
    'wide-truetype': r'''\font\m=marvosym at 12pt \font\n=mpchessfont \font\y=YinshuiHei-Regular scaled 900
\m ABCabc123 \n KQRBNPkqrbnp \y 中文AV To 𠀀𠀁𪛖 中𠀀
\setbox0\hbox{\y 𠀀a}\showbox0 \message{\the\fontdimen1\m\the\fontdimen5\m\the\fontdimen5\n\the\fontdimen2\n}
\font\k=Kinnari-Italic at 13pt \font\f=FontAwesome5Free-Solid-900 \k กำที่ปิ้ ภาษาไทย fi \f ^^^^f000^^^^f001
\font\g=GFSDidot \g Ἀρχή fi \ae
\bye
''',
}
DOCS.update(WIDE)
DOCS['tracing'] = '\\tracingstats=2 \\tracingpages=1 \\tracingcommands=2 \\tracingmacros=1 \\tracingrestores=1 \\tracinglostchars=1 \\tracingonline=0 \\showboxdepth=9 \\showboxbreadth=99 ' + DOCS['insertions']
PNG = bytes.fromhex('89504e470d0a1a0a0000000d494844520000001000000008080200000000000000') + b'\0\0\0\x09pHYs\0\0\x0b\x13\0\0\x0b\x13\x01' + b'\0' * 4 + b'\0\0\0\0IEND\xaeB`\x82'
JPG = bytes.fromhex('ffd8ffe000104a46494600010101004800480000ffc0000b080020004001011100ffd9')


def random_doc(seed):
    """Paragraphs, boxes and settings in any order."""
    r = random.Random(seed)
    dim = lambda: r.choice(['%dpt' % r.randint(0, 90), '-%dpt' % r.randint(1, 20), '%.2f\\hsize' % r.random(), '%.2f\\vsize' % r.random(), '%.1fin' % r.random(), '\\dimen%d' % r.randint(1, 3)])
    glue = lambda: dim() + r.choice(['', ' plus %dpt' % r.randint(1, 9), ' plus 1fil', ' minus 2pt', ' plus 1fill minus 1fil'])

    def inline(d):
        k = r.randrange(16)
        if k < 6: return prose(r.randint(3, 40), r.random())
        if k == 6: return '$a_%d+{b\\over c}^2$ ' % r.randint(0, 9)
        if k == 7 and d: return '\\hbox %s{%s}' % (r.choice(['', 'to ' + dim(), 'spread ' + dim()]), inline(d - 1))
        if k == 8 and d: return '\\%s{%s}' % (r.choice(['vbox', 'vtop', 'vbox to 80pt', 'vcenter' if 0 else 'vbox to .2\\vsize']), block(d - 1))
        if k == 9: return '\\kern%s \\hskip%s ' % (dim(), glue())
        if k == 10: return '{\\%s %s}' % (r.choice(['bf', 'it', 'sl', 'tt']), prose(5, r.random()))
        if k == 11: return '\\footnote*{%s}' % prose(6, r.random()) if d == 2 else 'q'
        if k == 12: return '$$x^%d%s$$' % (r.randint(0, 9), r.choice(['', '\\eqno(1)', '\\leqno(2)'])) if d == 2 else 'z'
        if k == 13: return 'a\\discretionary{%s}{b}{}c\\-d ' % r.choice('xyz')
        if k == 14: return '\\HINTcolor{rgb{%.1f 0 1}}%s\\HINTendcolor ' % (r.random(), prose(8, r.random()))
        return '\\line{l\\%s r}' % r.choice(['dotfill', 'hrulefill', 'hfil']) if d else 'e'

    def block(d):
        out = ''
        for _ in range(r.randint(1, 4)):
            k = r.randrange(12)
            if k < 5: out += inline(d) + inline(d) + '\\par\n'
            elif k == 5: out += '\\vskip%s ' % glue()
            elif k == 6: out += '\\%s=%s ' % (r.choice(['parindent', 'hangindent', 'dimen1', 'dimen2', 'dimen3', 'emergencystretch', 'hsize']), dim())
            elif k == 7: out += '\\%s=%s ' % (r.choice(['baselineskip', 'lineskip', 'parskip', 'leftskip', 'rightskip', 'abovedisplayskip', 'parfillskip']), glue())
            elif k == 8: out += '\\%s=%d ' % (r.choice(['hangafter', 'looseness', 'widowpenalty', 'tolerance', 'pretolerance', 'hyphenpenalty']), r.randint(-3, 900))
            elif k == 9 and d: out += '{%s}' % block(d - 1)
            elif k == 10: out += '\\halign %s{#\\hfil&\\hfil#\\cr %s&b\\cr c&%s\\cr}\n' % (r.choice(['', 'to 200pt', 'spread 9pt']), 'x' * r.randint(1, 9), 'long words')
            else: out += '\\hrule\\penalty%d ' % r.randint(-99, 99)
        return out
    return '\\hbadness=9999 \\vbadness=9999 ' + ''.join(block(2) + '\n\n' for _ in range(5)) + '\\bye\n'


def patterns_doc(seed):
    """Random patterns, in most cases with more than 255 kinds of output in a language, of which HiTeX keeps 8 bits."""
    r = random.Random(seed)
    letters = 'etaoinshrdlu'
    word = lambda a, b: ''.join(r.choice(letters) for _ in range(r.randint(a, b)))
    out = '\\input plain \\savinghyphcodes=%d \\lccode`\\`=`\\` \\lccode`q=%d \\lccode`L=`t \\lccode"3B1="3B1 ' % (seed % 3 != 0, r.choice([0, 97, 256 + 97]))
    for lang in 1, 2:
        found = {}
        for _ in range(r.choice([0, 30, 3000])):
            w = r.choice(['', '', '.']) + word(1, 6) + r.choice(['', '', '.', '`'])
            found[w] = ''.join(r.choice(['', '', str(r.randint(1, 9))]) + c for c in w)
        out += '\\language=%d \\patterns{%s}\n' % (lang, '\n'.join(found.values()))
    out += '\\lccode`u=0 \\lefthyphenmin=1 \\righthyphenmin=2 \\hbadness=10000 '
    for lang in 1, 2, 1:
        out += '\\language=%d\n' % lang + ''.join('\\showhyphens{%s %sq%s %sL%s %s`}\n' % (word(4, 20), word(2, 5), word(2, 5), word(2, 5), word(2, 5), word(3, 8)) for _ in range(20))
    return out + '\\language=2 \\hsize=100pt \\pretolerance=-1 ' + ' '.join(word(3, 12) for _ in range(200)) + '\\bye\n'


def cases(count):
    for c in texprof.cases():
        if c.get('fmt') in ('latex', 'pdflatex') or any('ltx' in a or a == '-pdf' or a.startswith('-prof') for s in c['two_step'] or [] for a in s[1]) if 'two_step' in c else c.get('fmt') in ('latex', 'pdflatex') or '-pdf' in c['args']:
            continue
        steps = c.get('two_step') or [(c['prog'], c['args'], c.get('stdin', b''))]
        c = dict(c, two_step=[('hitex', ['-no-subset'] + args, stdin) for _, args, stdin in steps])
        yield c
    files = {'pic.png': PNG, 'pic.jpg': JPG}
    for name, text in DOCS.items():
        data = text.encode('latin-1') if name == 'utf8-bad' else text
        for fmt in ('hitex', 'plain') if name in ('prose', 'math', 'insertions', 'links') else ('hitex',):
            yield {'name': 'hint-%s-%s' % (name, fmt), 'files': dict(files, **{'doc.tex': data}), 'fmt': fmt, 'two_step': [('hitex', ['-no-subset', '-interaction=nonstopmode', '-fmt=' + fmt, 'doc.tex'], b'')]}
    for flags in ('-compress', '-no-empty-page', '-empty-page', '-no-hyphenate-first-word', '-hyphenate-first-word', '-recorder', '-resolution=300', '-help', '-version', '-output-directory=out'):
        yield {'name': 'option' + flags, 'files': {'doc.tex': DOCS['sections'], 'out': None}, 'fmt': 'hitex', 'two_step': [('hitex', ['-no-subset', '-interaction=nonstopmode', flags, 'doc.tex'], b'')]}
    for seed in range(max(4, count // 5)):
        yield {'name': 'patterns-%d' % seed, 'files': {'doc.tex': patterns_doc(seed), 'dump.tex': patterns_doc(seed).rsplit('\\language=1', 1)[0] + '\\dump'}, 'fmt': None,
               'two_step': [('hitex', ['-no-subset', '-ini', '-etex', '-interaction=nonstopmode', f], b'') for f in ('doc.tex', 'dump.tex')]}
    for seed in range(count):
        yield {'name': 'random-%d' % seed, 'files': {'doc.tex': random_doc(seed)}, 'fmt': 'hitex', 'two_step': [('hitex', ['-no-subset', '-interaction=nonstopmode', 'doc.tex'], b'')]}


def clean(data):
    data = re.sub(rb'(parameter 2,[0-9]+:)[0-9]+', rb'\1POINTER', data)
    # the original keeps the quotes of a job's name in the names of files
    data = re.sub(rb'(written on )"([^"]*)"', rb'\1\2', data)
    return re.sub(rb'(?m)^( *)[0-9]+ words of memory( out of .*)?$', b' N words of memory', data)


def formats(bin_dir, where):
    import subprocess
    os.makedirs(where)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
    env.update(tex.FIXED_ENV, PATH=bin_dir + ':/usr/bin:/bin')
    out = {}
    for name, args in (('hitex', ['-etex', os.path.join(SOURCE, 'hitex.ini')]), ('plain', ['plain.tex', '\\dump']), ('etex', ['-etex', 'etex.src', '\\dump'])):
        p = subprocess.run(['hitex', '-ini', '-no-subset', '-jobname=' + name, '-interaction=nonstopmode'] + args, executable=os.path.join(bin_dir, 'hitex'), cwd=where,
                           env=dict(env, TEXINPUTS=SOURCE + ':'), stdin=subprocess.DEVNULL, capture_output=True)
        out[name + '.stdout'] = clean(p.stdout.replace(where.encode(), b'FMTS'))
        with open(os.path.join(where, name + '.log'), 'rb') as f:
            out[name + '.log'] = clean(f.read())
    return out


def cut_fonts(new, fmts):
    """Compares the characters of the fonts that -subset cuts down with those of the whole fonts."""
    import subprocess
    tool = os.path.join(ROOT, 'build/subset')
    source = os.path.join(HERE, 'subset.swift')
    if not os.path.exists(tool) or os.path.getmtime(tool) < os.path.getmtime(source):
        subprocess.run(['swiftc', '-O', '-o', tool, source], check=True, capture_output=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
    env.update(tex.FIXED_ENV, PATH=new + ':/usr/bin:/bin', TEXFORMATS=fmts + ':')
    bad = 0
    with tempfile.TemporaryDirectory() as t:
        for name, text in WIDE.items():
            with open(os.path.join(t, name + '.tex'), 'w', encoding='utf8') as f:
                f.write(text)
            subprocess.run(['hitex', '-interaction=nonstopmode', name + '.tex'], executable=os.path.join(new, 'hitex'), cwd=t, env=env, stdin=subprocess.DEVNULL, capture_output=True)
            subprocess.run([os.path.join(ROOT, 'texlive-release/bin/new/histretch'), '-f', '-a', '-o', name + '.hint', name + '.hnt'], cwd=t, capture_output=True)
            top = os.path.join(t, name + '.abs')
            pairs = [os.path.join(d, f) for d, _, files in os.walk(top) for f in files if '.subset.' in f]
            args = [a for p in pairs for a in (p, p[len(top):].replace('.subset', ''))]
            p = subprocess.run([tool] + args, capture_output=True, text=True)
            if p.returncode or len(pairs) < 2:
                print('subset %s: %d fonts\n%s' % (name, len(pairs), p.stdout))
                bad += 1
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--new', default=os.path.join(ROOT, 'texlive-release/bin/new'))
    ap.add_argument('--random', type=int, default=100, help='how many random documents')
    o = ap.parse_args()
    todo = [c for c in cases(o.random) if o.k in c['name'] and not c.get('alone')]
    bad = 0
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(6) as pool:
        dirs = [os.path.join(top, x) for x in ('ref', 'new')]
        bins = (REF, os.path.abspath(o.new))
        bad += texprof.compare('formats', *pool.map(formats, bins, dirs), o.v)

        def run(c):
            got = []
            with tempfile.TemporaryDirectory() as t:
                for i, (b, f) in enumerate(zip(bins, dirs)):
                    g = tex.run_case_one(b, f, os.path.join(t, 'w%d' % i), c)
                    got.append({re.sub('^hitex[0-9]+', 'hitex', k.replace('"', '')): clean(v) if k.endswith('.log') or k.startswith('stdout') else v for k, v in g.items()})
            return got
        for c, (a, b) in zip(todo, pool.map(run, todo)):
            bad += texprof.compare(c['name'], a, b, o.v)
        if o.k in 'subset':
            bad += cut_fonts(bins[1], dirs[1])
            todo += WIDE
    print('%d cases, %d differ' % (len(todo) + 1, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
