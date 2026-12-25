"""dvisvgm: documents from TeX, LaTeX, pTeX and XeTeX, DVI files written here for each special and odd
command, outline, bitmap, virtual and native fonts in every format, every option, page hashes, the
optimiser, upstream's own test files, and broken files.

DVIPS_FONTS=1 in the environment tries every font of the font map instead of one in forty."""
import os, random, re, struct, zlib
from fonts import damaged, read
from run import ROOT
import dvipdfmx
import dvipng     # has programs that make missing fonts
from dvips import DIST, EPS, FILES, GLYPHS, SP, SRC, Dvi, documents, font_page, map_fonts, pk, sample, specials, tfm_chars, u, virtual_fonts

HOME = {'HOME': '.'}
UPSTREAM = os.path.join(SRC, 'dvisvgm')


def mask(b):
    b = re.sub(rb'converted in [\d.e+-]+ seconds', b'converted in T seconds', b)
    return re.sub(rb'(temporary folder: ).*', rb'\1T', b)


def to_woff(sfnt):
    flavor, ntables = struct.unpack('>IH', sfnt[:6])
    recs = []
    for i in range(ntables):
        tag, csum, off, length = struct.unpack('>4sIII', sfnt[12 + i * 16:28 + i * 16])
        data = sfnt[off:off + length]
        comp = zlib.compress(data, 6)
        if len(comp) >= len(data): comp = data
        recs.append((tag, csum, length, comp))
    out = bytearray(44 + 20 * len(recs))
    body = bytearray()
    for i, (tag, csum, orig_len, comp) in enumerate(recs):
        struct.pack_into('>4sIIII', out, 44 + 20 * i, tag, len(out) + len(body), len(comp), orig_len, csum)
        body += comp
        body += bytes((-len(body)) & 3)
    total_sfnt = 12 + 16 * len(recs) + sum((orig_len + 3) & ~3 for _, _, orig_len, _ in recs)
    struct.pack_into('>4sIIHHIHHIIIII', out, 0, b'wOFF', flavor, len(out) + len(body), len(recs), 0, total_sfnt, 1, 0, 0, 0, 0, 0, 0)
    return bytes(out + body)


NATIVE = [os.path.join(DIST, p) for p in ('opentype/public/lm/lmroman10-regular.otf', 'opentype/public/tex-gyre/texgyreheros-bold.otf', 'type1/public/amsfonts/cm/cmr10.pfb', 'type1/public/amsfonts/cm/cmsy10.pfb',
                                          'opentype/public/haranoaji/HaranoAjiMincho-Regular.otf', 'truetype/public/dejavu/DejaVuSans.ttf', 'truetype/public/dejavu/DejaVuSansMono-BoldOblique.ttf')] + \
    ['/System/Library/Fonts/Supplemental/' + p for p in ('Arial.ttf', 'Songti.ttc', 'Zapfino.ttf', 'Webdings.ttf', 'Wingdings.ttf')]

COLORS = ['Black', 'White', 'Red', 'red', 'JungleGreen', 'nosuch', '', 'gray .5', 'gray 0', 'gray 1', 'gray 1.5', 'gray -.5', 'gray', 'gray x', 'gray .5 .4', 'Gray 15',
          'rgb 1 0 0', 'rgb .1 .2 .3', 'rgb 1 2 3', 'rgb 1 0', 'rgb 1,0,0', 'rgb  .5   .25  .125 ', 'rgb', 'RGB 255 128 0', 'RGB 1 2 3', 'RGB 300 0 0', 'HTML ff8000', 'HTML FF8', 'HTML xyzzyx', 'HTML',
          'cmyk 0 1 1 0', 'cmyk .1 .2 .3 .4', 'cmyk 1 1 1 1', 'cmyk 0 1', 'cmyk 0.5 0 0 .5', 'cmy 1 0 0', 'cmy .1 .2 .3', 'hsb 0 1 1', 'hsb .5 .5 .5', 'hsb 1 1 1', 'hsb .9 .3 .7', 'hsb 2 1 1', 'HSB 120 240 240',
          'lab 1 2 3', 'lab 50 20 -30', 'transparent', 'rgb 1e-1 .5 1.0', 'BLACK', 'rgb 0.0039 0.0059 0.998', 'Apricot', 'AliceBlue', 'green', 'MidnightBlue', '#ff0000', '#f00', 'rgb .5 .5 .5 x', 'Red Blue']

OPTIONS = """-p 1-;-p 2;-p 9;-p 2-3;-p 3-2;-p 1,3;-p 1-2,4-;-p -2;-p x;-p 1-x;-p;-p even;-p odd;-p 1-:odd;-p 2,2,1;-p 0;-p1,,2;-p 1:2;-p=2;--page=2;--page 2;--page;--pag=2;--p=2;--page=1-;-p0-;
-m lm.map;-m +own.map;-m =own.map;-m -own.map;-m own.map;-m nosuch.map;-m own;-m own.map,+lm.map;-m +own.map,nosuch.map;-m;--fontmap=own.map;-m own.map -n;
-E;-P;-E fig.eps;-P fig.pdf;-P real.pdf;--eps fig.eps;--pdf nosuch.pdf;--eps nosuch;-E -p 2 fig.eps;-P -p 1-3 real.pdf;-E fig;--libgs=x;--libgs=x -E fig.eps;--stdin;--stdin -E;-;- x;
-b min;-b none;-b dvi;-b preview;-b papersize;-b a4;-b A4;-b a4-l;-b A4-landscape;-b a4-portrait;-b a4-p;-b letter;-b legal;-b executive;-b invoice;-b b5;-b c6;-b d3;-b a11;-b x;-b;-b 1;-b 5pt;-b 5pt,6mm;-b 0,0,5in,6in;-b 1cm,2cm,3cm,4cm;
-b 1,2,3;-b 1,2,3,4,5;-b 5xx;-b=a4;-b {5pt,6mm};-b "1 2 3 4";-b -1in,-1in,3in,3in;-b 5pt#6pt;-b a4 -R;-b 10 -T r30;-b papersize -T r30;-b dvi -T r30;-b preview -T s2;-b a4 -T t1,2;-bmin;--bbox=min;--bbox=1cm;
-B png;-B jpeg;-B x;-B jpeg:50;-B jpeggray;-B none;-B png16m;-B;-B "png";-B psdraw;-j;--colornames;--comments;--comments -n;--currentcolor;--currentcolor=#f00;--currentcolor=red;--currentcolor=x;--currentcolor=#000 -n;--currentcolor=#ff0000 --colornames;
--embed-bitmaps;-f svg;-f ttf;-f woff;-f woff2;-f x;-f;-f ttf,autohint;-f woff,ah;-f woff,x;-f svg,autohint;-fwoff;-f TTF;-f woff2 --no-styles;-f ttf --no-merge;--font-format=woff;-f woff2,autohint -p 1-;-f woff --comments;
--grad-overlap;--grad-segments=5;--grad-segments=x;--grad-segments=0;--grad-simplify=.1;-L none;-L line;-L box;-L yellow;-L box:red;-L line:blue;-L line:x;-L x;-L;-L #ff0;-L box:#0f0;-L none:red;--linkmark=line;-L:red;
-O;-Oall;-Onone;-Olist;-Ox;-Osimplify-text;-Osimplify-transform;-Ogroup-attributes;-Ocollapse-groups;-Oremove-clippaths;-Oreassign-clippaths;-Oall,-simplify-text;-O-simplify-text;-O+simplify-text;-Ogroup-attributes,collapse-groups;
--optimize;--optimize=all;--optimize=none;--optimize=group-attributes -n;-O -n;-O --no-styles;-O --no-merge;-O -p 1-;-O --comments;-O --currentcolor;-O -f woff;-O -d 2;-O -T r30;-O -b none;-Onone -n;-O all;-Oall,x;
-o x.svg;-o x;-o x%p;-o x%p.svg -p 1-;-o %f;-o %f-%p;-o %f-%P;-o %f-%3p;-o %f-%03p.svg;-o %n-%N.svg;-o %4n;-o %hd;-o %hc -H;-o %ho -H;-o %hd -H;-o %(p+1);-o %(p*2)x -p 1-;-o %(p;-o %(x);-o %(P-p+1).svg -p 1-;-o %x;-o %;-o %%;-o a/x;-o a/%f;
-o nosuch/x.svg;-o x.svgz -z;-o x.y;-o;-o .;-o a;-ox;--output=x%p;-o x~y;-o "x y";-o %3(p+1);-o %5hd -H;-o %2hd -H;-o /nosuch/x;-o x.svg -p 1-;-o %P%p%n%N%f;
-d 0;-d 1;-d 2;-d 3;-d 6;-d 7;-d -1;-d x;-d;-d2 -n;-d 1.5;-d1 -T r30;-d 3 -R -n;-R;-R -n;-R -n -d 1;-s;--stdout;-s -p 1-;-s -z;-s -v0;-s -o x;--tmpdir;--tmpdir=.;--tmpdir=nosuch;--tmpdir=a -v7;
-n;-n0;-n1;-n2;-n x;-n -p 1-;-nx;-n --no-merge;-n1 -p 1-;-n --no-styles;--no-fonts;--no-fonts=1;--no-fonts=0;--no-fonts=x;--no-merge;--no-styles;--no-styles --no-merge;--no-merge -p 1-;
-z;-z0;-z1;-z2;-z3;-z4;-z5;-z6;-z7;-z8;-z9;-z10;-zx;-z -p 1-;--zip;--zip=3;-z -s;-z -n;-z -o x.svg;-z 5;
-r 0;-r 90;-r 45;-r -30;-r 180;-r x;-r;-r 30.5 -n;-c 2;-c 2,3;-c .5;-c -1;-c 0;-c 1,1;-c x;-c;-c 1,2,3;-t 10;-t 1cm,2cm;-t 0;-t 5,6;-t x;-t;-t -5;-t 1in;-T r30;-T r30,1,2;-T s2;-T s2,3;-T sx2;-T sy2;-T t1cm,2cm;-T tx5;-T ty5;-T k10;-T kx10;-T ky10;
-T sky5;-T fh;-T fv;-T fh10;-T fv1cm;-T m1,2,3,4,5,6;-T m1,2,3;-T r30s2;-T "r 30 s 2,3 t 1,2";-T x;-T r;-T rx;-T "s(1+1)";-T tux,uy;-T "tw/2,h/2";-T "r30,ux+w/2,uy+h/2";-T s2,;-T t1#2;-T T5,5;-T S2;-T R90;-T K9;-T fh(ux+w/2);-T kx95;-T s0;
-T t1cm;-T tx1in;-T r1/0;-T r5%3;-T r5^2;-T s2*(1+x);-c 2 -r 30 -t 5;-t 5 -c 2;-r 30 -T s2;-T t1,2;-T t-1,-2;-T t5pt,3bp;-Z 2;-Z 0.5;-Z 0;-Z -1;-Z x;-Z;-Z1.5 -b a4;-Z 2 -T r30;
-C;-Cnone;-C none;-Cnosuch;-Ca;--cache;--cache=a;--cache=none -n;-Ca -v7;-e;-e -n;-e -b 5;--exact-bbox -p 1-;--keep;--mag=5;-M 5;-M x;-M 0;-M;-Mx;--no-mktexmf;-S;-Scolor;-Sps;-Scolor,html;-S ps;-Sx;-S -n;--no-specials;--no-specials=color;
-H;-Hmd5;-Hxxh64;-Hxxh32;-Hxxh128;-Hx;-Hlist;-H -p 1-;-Hreplace;-Hmd5,replace;-Hreplace,md5;-Hmd5,x;-H -o %hc-%p;-Hmd5 -o %hd%p -p 1-;--page-hashes;--page-hashes=md5;-Hxxh128 -o x%hd;-Hxxh32 -o x%hd-%ho-%hc;-Hmd5 -v15;-H -n -v15;
-a;-ayes;-ano;-ax;--trace-all;--trace-all=yes;-a -n;--color;--color -p 9;--color -v15 -m nosuch;-h;-h0;-h1;-h2;-h3;-hx;--help;--help=1;--help=2;-l;--list-specials;--message=x;--message=;--message;--message={?pageno}-{?x}-{?svgfile};
--message=a{?nl}b{?svgpath} -p 1-;--message={?(1+2)};--message={?color}{?bbox#a}{?matrix}{?nosuch};--progress;--progress=0;--progress=.1;--progress=x;-v 0;-v 1;-v 2;-v 3;-v 4;-v 7;-v 8;-v 15;-v 16;-v x;-v;-v -1;--verbosity=7;-v12;
-V;-V0;-V1;-Vyes;-Vno;-Vx;--version;--version=yes;--version=no;-x;-i;-q;-A;-D;-F;-G;-I;-J;-K;-k;-N;-Q;-u;-U;-w;-W;-X;-y;-Y;-g;--;-- -x;--nosuch;--nosuch=1;--no;--no-;--no-s;--no-m;--c;--co;--col;--cu;--e;--z=1;--l;--r;-n -v7 --bbox=min;
-ns;-sn;-nz;-ez;-eO;-zn;-p1-;-?;nosuch;doc;doc.dvi;./doc;doc doc;doc other;doc other nosuch -p 1-;doc.xyz;a;a/doc;=doc;a/other/../doc;doc -n;text.dvi;empty.dvi;-n doc -v7;-p 2 other doc -o %f%p;two words;--output=y doc;doc -v7 -s""".replace('\n', '').split(';')

SPECIALS = r'''
silly
color
color push
color push Red
color pop
color Red
background Red
background gray .8
background
bgcolor
papersize=5in,7in
papersize= 3in , 4in
papersize=5in
papersize=x
papersize
!papersize=5in,7in
psfile=fig.eps
PSfile="fig.eps" llx=0 lly=0 urx=30 ury=20 rwi=300
PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rwi=300 clip
psfile=nosuch.eps
pdffile=fig.pdf
pdffile="fig.pdf" page=2
" 0 0 moveto 30 30 lineto stroke
ps:gsave
ps::[begin] x
ps: plotfile fig.eps
! /x 1 def
header=nosuch.pro
header=x.pro
ps:SDict begin H.S end
ps:SDict begin [/View [/XYZ H.V]/Dest (page.1) cvn /DEST pdfmark end
em:moveto
em:lineto
em:linewidth 1mm
em:linewidth 2
em:linewidth x
em:point 1
em:line 1,2
em:line 1v,2h,1mm
em:point 1,3cm,4cm
em:nosuch
em:graph fig.pcx
html:<a href="http://a.b/c?d=1&e">
html:<a href="http://a.b/c?d=1&e">x</a>
html:</a>
html:<a name="top">
html:<a href="#top">
html:<A HREF='x'>
html:<a href=x>
html:<a>
html:<base href="http://x.y/">
html:<img src="x.png">
html:<b>
html:x
pdf:dest (x) [@thispage /XYZ @xpos @ypos null]
pdf: dest (a\(b) [@page1 /Fit]
pdf:bann << /Subtype /Link /A << /S /URI /URI (http://x.y/z) >> >>
pdf:bann << /Subtype /Link /Dest (x) >>
pdf:beginann << /Subtype /Link /A << /S /GoTo /D (x) >> >>
pdf:bann << /Subtype /Link /A << /S /GoToR /F (y.pdf) /D (x) >> >>
pdf:bann << /Subtype /Link /A << /S /Named /N /NextPage >> >>
pdf:bann << /Type /Annot >>
pdf:bann x
pdf:bann <<
pdf:eann
pdf:endann
pdf:mapfile own.map
pdf:mapfile +own.map
pdf:mapline cmr10 cmr10 <cmr10.pfb
pdf:mapline +cmr10 ptmr8a
pdf:mapline
pdf:mapfile
pdf:pagesize width 5in height 6in
pdf:pagesize default
pdf:pagesize width 5in
pdf: pagesize width 210truemm height 297mm
pdf:pagesize x
pdf:docinfo << /Title (x) >>
pdf:out 1 << >>
pdf:nosuch
pdf:
x:pagesize width 5in height 6in
x:bann x
pn 5
pn 0
pn x
pn
pa 100 200
pa 100
pa x y
fp
ip
da .1
dt .05
sp
sp .1
sp -.2
sp 0
ar 100 200 50 60 0 1
ar 100 200 50 50 0 6.3
ar 100 200 50 60 1 0.5
ar 1 2 3
ia 100 200 50 60 0 3
sh
sh .5
sh 1.5
wh
bk
tx 80402010
tx ffffffff
tx
tpic
dvisvgm:raw <g>
dvisvgm:raw </g>
dvisvgm:raw <circle cx="{?x}" cy='{?y}' r="5"/>
dvisvgm:raw <!-- comment -->
dvisvgm:raw <![CDATA[a<b]]>
dvisvgm:raw <?pi x?>
dvisvgm:raw text &amp; {?nl}
dvisvgm:raw <g
dvisvgm:raw <g><a></g></a>
dvisvgm:raw </nosuch>
dvisvgm:raw <g x=1/>
dvisvgm:raw <g x='a"b' y=''/>
dvisvgm:raw
dvisvgm:raw {?color} {?matrix} {?pageno} {?svgfile} {?svgpath}
dvisvgm:raw {?(x+1)} {?(2*(3+4))} {?(1/0)}
dvisvgm:raw {?(nosuch)}
dvisvgm:raw {?cmyk(0,1,1,0)} {?cmyk(1)}
dvisvgm:raw {?bbox a}
dvisvgm:raw {?nosuch} {?x
dvisvgm:rawdef <linearGradient id="g"/>
dvisvgm:rawdef <g>
dvisvgm:rawdef text
dvisvgm:rawset a
dvisvgm:rawset
dvisvgm:endrawset
dvisvgm:rawput a
dvisvgm:rawput nosuch
dvisvgm:bbox 10 20
dvisvgm:bbox 10 20 5
dvisvgm:bbox 10 20 5 t
dvisvgm:bbox abs 0 0 100 200
dvisvgm:bbox a 1 2 3 4
dvisvgm:bbox fix 0 0 100 200
dvisvgm:bbox f 0 0 100 200 transform
dvisvgm:bbox rel 10 20
dvisvgm:bbox r 10 20 3
dvisvgm:bbox n name
dvisvgm:bbox new name
dvisvgm:bbox lock
dvisvgm:bbox unlock
dvisvgm:bbox 10mm 20mm
dvisvgm:bbox 10
dvisvgm:img 20 30 fig.png
dvisvgm:img 20mm 30bp fig.png
dvisvgm:img 20 30
dvisvgm:img x
dvisvgm:currentcolor on
dvisvgm:currentcolor off
dvisvgm:currentcolor #f00
dvisvgm:currentcolor x
dvisvgm:currentcolor
dvisvgm:message hello {?pageno} {?x}
dvisvgm:message
dvisvgm:nosuch x
dvisvgm:
dvisvgm:raw:x
src:12file.tex
landscape
'''.strip('\n').split('\n') + ['', ' ', '\xe9\xff', 'dvisvgm:raw \xe9\xff', 'a\nb', 'dvisvgm:raw <g>\n<a/>\n</g>', '  color push Red']

def anchor(i):
    return '%s.%d' % (('page', 'section', 'theorem*', 'a rather long name of an equation in chapter', 'l' * 70, 'm' * 131, 'i')[i % 7], i)


SEQUENCES = {
    'anchors': [t for i in range(90) for t in ('html:<a name="%s">' % anchor(i), 'html:</a>', 'html:<a href="#%s">' % anchor(i * 7 % 90), 'html:</a>')],
    'colors': ['color push Red', 'color push rgb 0 1 0', 'color Blue', 'color pop', 'color pop', 'color pop', 'PAGE', 'background Yellow', 'color push Blue', 'PAGE', 'background gray .5', 'PAGE'],
    'deep': ['color push gray .%d' % (i % 10) for i in range(40)],
    'raw': ['dvisvgm:raw <g class="a">', 'color push Red', 'dvisvgm:raw <rect width="{?x}" height="5"/>', 'color pop', 'dvisvgm:raw </g>', 'PAGE', 'dvisvgm:raw <g>', 'dvisvgm:raw <g', 'dvisvgm:raw  x="1">', 'dvisvgm:raw text', 'dvisvgm:raw </g></g>'],
    'raw-open': ['dvisvgm:raw <g><a>', 'PAGE', 'dvisvgm:raw <b>'],
    'rawset': ['dvisvgm:rawset one', 'dvisvgm:raw <a x="{?x}">', 'dvisvgm:raw </a>', 'dvisvgm:rawdef <defs2/>', 'dvisvgm:endrawset', 'dvisvgm:rawput one', 'dvisvgm:rawput one', 'PAGE', 'dvisvgm:rawput one', 'dvisvgm:rawset one', 'dvisvgm:raw <b/>',
               'dvisvgm:endrawset', 'dvisvgm:rawput one'],
    'rawset-open': ['dvisvgm:rawset one', 'dvisvgm:raw <a/>', 'dvisvgm:rawset two', 'dvisvgm:raw <b/>', 'dvisvgm:rawput two'],
    'bbox': ['dvisvgm:bbox new a', 'dvisvgm:bbox 100 200', 'dvisvgm:raw <r x="{?bbox a}" y="{?bbox b}"/>', 'dvisvgm:bbox lock', 'dvisvgm:bbox 1000 2000', 'dvisvgm:bbox unlock', 'dvisvgm:bbox 10 20 30', 'PAGE', 'dvisvgm:bbox fix 0 0 50 50', 'PAGE', 'x'],
    'current': ['dvisvgm:currentcolor #f00', 'color push Red', 'dvisvgm:raw <a f="{?color}"/>', 'color pop', 'dvisvgm:currentcolor off', 'color push Red', 'PAGE', 'x'],
    'html': ['html:<base href="http://b/c/">', 'html:<a href="x">', 'html:</a>', 'html:<a href="#n">', 'html:</a>', 'html:<a name="n">', 'html:</a>', 'PAGE', 'html:<a href="http://q/#z">', 'PAGE', 'html:</a>', 'html:<a href="//m">', 'html:<a href="n">', 'html:</a>'],
    'pdf': ['pdf:bann << /Subtype /Link /A << /S /URI /URI (http://x.y/z) >> >>', 'pdf:eann', 'pdf:dest (p) [@thispage /XYZ @xpos @ypos null]', 'pdf:bann << /Subtype /Link /A << /S /GoTo /D (p) >> >>', 'pdf:eann', 'PAGE',
            'pdf:bann << /Subtype /Link /A << /S /GoTo /D (p) >> >>', 'pdf:eann', 'pdf:bann << /Subtype /Link /A << /S /GoTo /D (nosuch) >> >>', 'pdf:eann'],
    'links': ['ps:SDict begin H.S end', 'ps:SDict begin 12 H.A end', 'ps:SDict begin [/Rect [1 2 3 4] /ANN pdfmark end'],
    'em': ['em:linewidth 1mm', 'em:moveto', 'em:lineto', 'em:point 1', 'em:point 2,3cm,4cm', 'em:line 1,2', 'em:line 1h,2v,2mm', 'em:line 1p,3', 'em:point 3,1in,2in', 'color push Red', 'em:lineto', 'PAGE', 'em:line 1,2', 'em:lineto'],
    'tpic': ['pn 10', 'pa 0 0', 'pa 500 0', 'pa 500 500', 'fp', 'pa 0 0', 'pa 300 300', 'da .1', 'pa 0 0', 'pa 300 100', 'dt .05', 'pa 0 0', 'pa 300 100', 'pa 500 500', 'pa 600 100', 'sp', 'pa 0 0', 'pa 300 100', 'pa 200 200', 'sh .3', 'ip',
             'ar 100 200 50 60 0 1', 'sh', 'ar 100 200 50 50 0 6.3', 'color push Red', 'wh', 'ar 100 200 50 50 0 6.3', 'pa 5 5', 'sp .1', 'pa 5 5', 'fp', 'pa 0 0', 'pa 5 9', 'PAGE', 'fp', 'tx aa55aa55', 'ia 0 0 500 500 1 2', 'bk',
             'pa 0 0', 'pa 100 0', 'pa 100 100', 'pa 0 0', 'fp'],
    'paper': ['papersize=5in,7in', 'PAGE', 'papersize=3in,2in', 'PAGE', 'pdf:pagesize width 5in height 6in', 'PAGE', 'x'],
    'clips': ['dvisvgm:rawdef <clipPath id="clip1"><path d="M0 0H9V9Z"/></clipPath>', 'dvisvgm:rawdef <clipPath id="clip2"><path d="M0 0H9V9Z"/></clipPath>', 'dvisvgm:rawdef <clipPath id="clip3" clip-path="url(#clip2)"><path d="M0 0H9V8Z"/></clipPath>',
              'dvisvgm:raw <g clip-path="url(#clip1)"><g clip-path="url(#clip3)"><path d="M0 0"/></g></g>'],
    'groups': ['dvisvgm:raw <g fill="red"><g stroke="blue"><path d="M0 0" fill="green"/><path d="M1 1" fill="green"/><path d="M1 1" fill="green" transform="translate(1 2)"/></g></g><g></g><g><g><a/></g></g>', 'color push Red',
               'dvisvgm:raw <g transform="matrix(1 0 0 1 5 6)"/><g transform="matrix(2 0 0 3 0 0)"/><g transform="translate(0)rotate(30)"/><g transform="rotate(30 1 2) scale(2)"/><g transform="matrix(.866 .5 -.5 .866 0 0)"/><g transform="x"/>'],
    'mixed': ['color push Blue', 'dvisvgm:raw <g>', 'html:<a href="x">', 'color push Red', 'html:</a>', 'dvisvgm:raw </g>', 'color pop', 'pa 0 0', 'pa 500 500', 'fp', 'PAGE', 'papersize=5in,5in', 'dvisvgm:img 5 6 x.png'],
}

FEW = ([], ['-n'], ['-O', '-v7'], ['-n1', '-O', '-d2', '-p', '1-'], ['--no-merge', '--colornames', '-p', '1-', '-v15'], ['--no-styles', '--comments', '-L', 'line:blue', '-b', 'papersize'], ['--currentcolor=red', '-e', '-R', '-n'], ['-S', '-p', '1-'])
FORMATS = ([], ['-n'], ['-f', 'ttf'], ['-f', 'woff'], ['-f', 'woff2'])


def words(o):
    return [w.replace('#', ' ') if '#' in w and not re.search('#[0-9a-f]{3}', w) else w for w in o.split(' ')]


def cases():
    tfm = read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm'))
    docs = [(n, 'doc.dvi', d) for n, d in documents()] + [(n, 'doc.xdv', d) for n, d in
            (('xelatex-' + n, dvipdfmx.xdv(s)) for n, s in dvipdfmx.XETEX.items())]
    for name, file, data in docs:
        for flags in ('', '-n', '-p1- -v7', '-n -O -e', '-n1 -O -d3 -p1-', '-f woff2', '-f woff -O', '-f ttf -s', '--no-merge -T r30 -Z2', '--no-styles --comments -R -d1', '-b papersize -L line -z', '-H -p1- -o %hd', '-Olist'):
            yield 'doc-%s %s' % (name, flags), {file: data, **FILES}, flags.split() + [file], HOME

    five = Dvi()
    for i, n in enumerate((1, 2, 2, -3, 5)):
        five.page(n, i).down((20 + 9 * i) * SP).font('cmr10').text('page %d' % i).rule(3 * SP, 9 * SP).font('cmti10').text('more').special('color push Red').text('red').special('color pop')
        five.special('html:<a href="x">').text('link').special('html:</a>')
    five = five.done()
    pdf = '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n'
    more = {**FILES, **EPS, 'fig.eps': '%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 30 20\n0 0 moveto 30 20 lineto stroke\n', 'fig.pdf': 'no pdf', 'real.pdf': pdf, 'text.dvi': 'no dvi file at all, only text.\n' * 9, 'empty.dvi': b'',
            'own.map': 'cmr10 CMR10 <cmti10.pfb\ncmti10 CMTI10 <cmr10.pfb\n'}
    files = {'doc.dvi': five, 'other.dvi': dict(documents())['tex-counts'], 'doc.xyz': five, 'a': None, 'a/doc.dvi': five, **more}
    for o in OPTIONS:
        args = [w.strip('"') for w in re.findall(r'"[^"]*"|[^ "]+', o)]
        args = [w.replace('#', ' ') if w.startswith('--message') or w == '5pt#6pt' or w == 't1#2' else w for w in args]
        if not any(w.strip('./=').split('.')[0].split('/')[0] in ('doc', 'a', 'nosuch', 'fig', 'real', 'text', 'empty', 'two') and args[max(0, i - 1)] not in ('-o', '-m') for i, w in enumerate(args)):
            args = args + ['doc']
        yield 'option %s' % o, files, args, HOME
    yield 'option-none', files, [], HOME

    for c in COLORS:
        for flags in ([], ['--colornames', '-n']):
            yield 'color-special %s %s' % (c, ' '.join(flags)), {'doc.dvi': specials('color push ' + c, 'color pop', 'color ' + c)}, flags + ['doc'], HOME
            yield 'color-background %s %s' % (c, ' '.join(flags)), {'doc.dvi': specials('background ' + c)}, flags + ['doc'], HOME
        yield 'color-current ' + c, {'doc.dvi': specials('color push ' + c)}, ['--currentcolor=' + c, 'doc'], HOME
        yield 'color-link ' + c, {'doc.dvi': specials('html:<a href="x">', 'html:</a>')}, ['-L', 'box:' + c, 'doc'], HOME
    for s in SPECIALS:
        for flags in FEW:
            yield 'special-%s %s' % (s[:70], ' '.join(flags)), {'doc.dvi': specials(s), **more}, flags + ['doc'], HOME
    for name, s in SEQUENCES.items():
        for flags in FEW + (['-Oall', '-p', '1-', '-b', '5'], ['-Osimplify-text', '-n'], ['-Oremove-clippaths,group-attributes'], ['-Onone', '-v15'], ['-Oreassign-clippaths'], ['-Ocollapse-groups'], ['-Osimplify-transform']):
            yield 'sequence-%s %s' % (name, ' '.join(flags)), {'doc.dvi': specials(*s), **more}, flags + ['doc'], HOME
            yield 'sequence-bare-%s %s' % (name, ' '.join(flags)), {'doc.dvi': specials(*s, text=False), **more}, flags + ['doc'], HOME

    for name, chars in map_fonts():
        some = sorted(random.Random(name).sample(chars, min(len(chars), 12)))
        for flags in FORMATS:
            yield 'font-%s %s' % (name, ' '.join(flags)), {'doc.dvi': font_page(name, some)}, flags + ['doc'], HOME
        yield 'font-all-' + name, {'doc.dvi': font_page(name, chars, 24 * SP)}, ['-n', '-e', '-d', '2', 'doc'], HOME
        yield 'font-all-svg-' + name, {'doc.dvi': font_page(name, chars, 24 * SP)}, ['-e', 'doc'], HOME
    for name, chars in virtual_fonts(400 if os.environ.get('DVIPS_FONTS') else 40):
        yield 'virtual-' + name, {'doc.dvi': font_page(name, chars)}, ['doc'], HOME
        yield 'virtual-n-' + name, {'doc.dvi': font_page(name, chars)}, ['-n', '-O', 'doc'], HOME
    for name in ('cmr10', 'ptmr8r', 'pzdr'):
        yield 'font-missing-char-' + name, {'doc.dvi': font_page(name, [1, 65, 200, 255])}, ['doc'], HOME
    for i, path in enumerate(p for p in NATIVE if os.path.exists(p)):
        for flags in FORMATS:
            yield 'native-%s %s' % (os.path.basename(path), ' '.join(flags)), {'doc.xdv': dvipdfmx.glyphs(path, i)}, flags + ['doc.xdv'], HOME
    for name, k in {'slant': (0x2000, u(13107, 4)), 'extend': (0x1000, u(80000, 4)), 'bold': (0x4000, u(2000, 4)), 'color': (0x200, b'\x80\x40\x20\xff'), 'vertical': (0x100, b''),
                    'all': (0x7200, b'\x80\x40\x20\xff' + u(80000, 4) + u(13107, 4) + u(2000, 4))}.items():
        for path in (DIST + '/opentype/public/lm/lmroman10-regular.otf', DIST + '/truetype/public/dejavu/DejaVuSans.ttf'):
            for flags in FORMATS:
                yield 'native-%s-%s %s' % (name, os.path.basename(path), ' '.join(flags)), {'doc.xdv': dvipdfmx.glyphs(path, 3, flags=k[0], more=k[1])}, flags + ['doc.xdv'], HOME

    # Metrics and Metafont sources made when they are missing
    for flags in ([], ['--no-mktexmf'], ['-n'], ['-v7']):
        for value in (None, '0', '1'):
            for files in ({'mine.tfm.source': tfm}, {'mine.source': tfm}, {}, {'mine.tfm.source': tfm, 'mine.mf.source': b'end'}):
                yield 'made-%s-%d %s' % (value, len(files), ' '.join(files) + ' '.join(flags)), {'doc.dvi': font_page('mine', [65, 66]), **files}, flags + ['doc'], {**HOME, **({'MKTEXTFM': value, 'MKTEXMF': value} if value else {})}

    # Many characters: the packer of WOFF2 refuses outlines of 64 to 128 KB
    for n in (300, 450, 600, 750, 800, 1700, 2600):
        path = DIST + ('/opentype/public/lm/lmroman10-regular.otf' if n < 820 else '/truetype/public/dejavu/DejaVuSans.ttf')
        define = dvipdfmx.native_font(path)
        d = Dvi(kind=7).page().down(30 * SP).raw(define + b'\xac')
        for g in range(1, n):
            d.raw(dvipdfmx.show_glyphs([g]))
        d.fonts['native'] = 1, define
        for flags in (['-f', 'ttf'], ['-f', 'woff2']):
            yield 'native-many-%d %s' % (n, ' '.join(flags)), {'doc.xdv': d.done()}, flags + ['doc.xdv'], HOME

    # Fonts of Metafont, traced
    for name in ('logo10', 'cmr10', 'cmsy10', 'cmex10', 'cmmi5', 'ecrm1000', 'manfnt', 'wsuipa10', 'bbm10', 'nosuchfont'):
        for flags in ([], ['-n'], ['-M', '8'], ['-a', '-f', 'woff2'], ['-Cnone', '-v15'], ['--no-mktexmf']):
            # Without a Metafont next to it dvisvgm loses its temporary directory, and then fails to write the font.
            if '-a' in flags and len({os.path.exists(os.path.join(DIST, '../../bin', d, 'mf-nowin')) for d in ('ref', 'new')}) == 2: continue
            yield 'metafont-%s %s' % (name, ' '.join(flags)), {'doc.dvi': font_page(name, [65, 66, 97, 98, 99, 65, 120]), 'none.map': 'xyz xyz\n'}, ['-m', 'none.map'] + flags + ['doc'], HOME

    for name, k in {'mag': dict(mag=2000), 'mag0': dict(mag=0), 'mag707': dict(mag=707), 'kind3': dict(kind=3), 'kind5': dict(kind=5), 'kind7': dict(kind=7), 'kind9': dict(kind=9), 'comment': dict(comment=b'(\\)\n\xe9 long' * 9), 'units': dict(num=1, den=1000)}.items():
        for flags in ([], ['-v', '7'], ['-n', '-e'], ['-b', 'dvi']):
            yield 'dvi-%s %s' % (name, ' '.join(flags)), {'doc.dvi': sample(**k)}, flags + ['doc'], HOME
    odd = Dvi().page().font('cmr10')
    odd.raw(b'\x89' + u(5 * SP, 4) + u(5 * SP, 4) + b'\x85\x41\x8f\x02' + b'\x93\x90\x00\x01\x94\x99\x01\x02\x03\x9d\x05\x98\xa1\xa2\x7f\xa6\xa7\xff\xab')
    odd = odd.rule(-1, 5).rule(5 * SP, 0).rule(1, 1).push().push().pop().pop().text('xyz').done()
    many = Dvi().page()
    for i in range(300):
        many.font('cmr10', (10 + i) * SP // 4).text('A')
    for name, data in {'commands': odd, 'deep': Dvi().page().font('cmr10').raw(b'\x8d' * 60 + b'A' + b'\x8e' * 60).done(), 'pop-too-often': Dvi().page().pop().done(), 'no-pages': Dvi().done(), 'empty-pages': Dvi().page().page().page().done(),
                       'many-pages': sample(pages=40), 'many-fonts': many.done(), 'font-nosuch': sample(name='nosuchfont'), 'font-area': sample(name='somewhere/cmr10'), 'font-checksum': Dvi().page().font('cmr10', check=12345).text('A').done(),
                       'font-size0': sample(at=0), 'font-huge': sample(at=2000 * SP), 'font-tiny': sample(at=SP // 9), 'font-design': Dvi().page().font('cmr10', design=5 * SP).text('A').done(),
                       'far': Dvi().page().right(1 << 30).font('cmr10').text('A').down(1 << 30).text('B').done(), 'up': Dvi().page().down(-90 * SP).right(-90 * SP).font('cmr10').text('A').rule(9 * SP, 9 * SP).done(),
                       'opcode': Dvi().page().raw(b'\xfa').text('A').done(), 'no-font': Dvi().page().text('A').done(), 'bad-font': Dvi().page().raw(b'\xab\xac').text('A').done(),
                       'rules': Dvi().page().down(50 * SP).rule(SP // 5, 100 * SP, True).rule(40 * SP, SP // 7, True).rule(1, 1, True).right(5 * SP).rule(3 * SP, 4 * SP).rule(-5, 9 * SP).done()}.items():
        for flags in ([], ['-n', '-p1-'], ['-v7', '-O'], ['-b', 'dvi', '-e']):
            yield 'dvi-%s %s' % (name, ' '.join(flags)), {'doc.dvi': data}, flags + ['doc'], HOME

    small = dict(documents())['latex-graphics']
    for i, b in enumerate(damaged(small, 1, 100)):
        yield 'damaged-graphics-%d' % i, {'doc.dvi': b, **FILES}, ['doc'], HOME
    for i, b in enumerate(damaged(specials(*SEQUENCES['colors'], *SEQUENCES['raw'], *SEQUENCES['tpic']), 3, 80)):
        yield 'damaged-specials-%d' % i, {'doc.dvi': b}, ['-p1-', 'doc'], HOME
    for n in (0, 1, 14, 40, 100, len(small) // 2, len(small) - 10, len(small) - 200):
        yield 'cut-%d' % n, {'doc.dvi': small[:n], **FILES}, ['doc'], HOME
    for path, name, font, env in (('type1/public/amsfonts/cm/cmr10.pfb', 'cmr10.pfb', 'cmr10', 'T1FONTS'), ('vf/adobe/times/ptmr7t.vf', 'ptmr7t.vf', 'ptmr7t', 'VFFONTS'), ('tfm/public/cm/cmr10.tfm', 'cmr10.tfm', 'cmr10', 'TFMFONTS')):
        for i, b in enumerate(damaged(read(os.path.join(DIST, path)), 4, 60)):
            yield 'damaged-%s-%d' % (name, i), {'doc.dvi': sample(name=font), name: b}, ['doc'], {**HOME, env: '.:'}

    data = os.path.join(UPSTREAM, 'dvisvgm-src/tests/data')
    here = {n: read(os.path.join(data, n)) for n in os.listdir(data) if os.path.isfile(os.path.join(data, n)) and not n.endswith(('.cpp', '.am', '.in'))}
    env = {**HOME, 'TFMFONTS': '.:', 'T1FONTS': '.:', 'TEXFONTMAPS': '.:'}
    for n in sorted(here):
        if n.endswith(('.dvi', '.xdv')):
            for flags in ([], ['-n'], ['-O', '-p1-'], ['-f', 'woff2'], ['-n', '-O', '-d', '2', '-R']):
                yield 'upstream-%s %s' % (n, ' '.join(flags)), here, ['-v7', '-m', 'dvips_test.map', *flags, n], env
                yield 'upstream-plain-%s %s' % (n, ' '.join(flags)), here, [*flags, n], HOME
    data = os.path.join(UPSTREAM, 'tests')
    here = {n: read(os.path.join(data, n)) for n in os.listdir(data) if not n.endswith(('.svg', '.test'))}
    env = {**HOME, 'TFMFONTS': '.:', 'OFMFONTS': '.:', 'VFFONTS': '.:', 'TEXFONTMAPS': '.:'}
    for m in ('upjf.map', 'upjf-hara.map'):
        for flags in ([], ['-n'], ['-f', 'woff']):
            yield 'upstream-upjf %s %s' % (m, ' '.join(flags)), here, ['-v7', '-m', m, *flags, 'upjf.dvi'], env

    # WOFF 1.0 input files (OTF, TTF, and damaged WOFF) via XDV and LuaTeX [path]
    woff_srcs = [
        ('lm.woff', DIST + '/opentype/public/lm/lmroman10-regular.otf', list(range(1, 35))),
        ('marvo.woff', DIST + '/truetype/public/marvosym/marvosym.ttf', list(range(1, 35))),
    ]
    for wname, src_path, gids in woff_srcs:
        if not os.path.exists(src_path): continue
        wdata = to_woff(read(src_path))
        define = dvipdfmx.native_font(wname)
        d = Dvi(kind=7).page().down(30 * SP).raw(define + b'\xac' + dvipdfmx.show_glyphs(gids))
        d.fonts['native'] = 1, define
        xdv = d.done()
        for flags in FORMATS + (['-e', '-n'],):
            yield 'woff-xdv-%s %s' % (wname, ' '.join(flags)), {wname: wdata, 'doc.xdv': xdv}, flags + ['doc.xdv'], HOME
        # LuaTeX-style [path] in standard DVI
        ld = Dvi().page().down(30 * SP).font('[%s]' % wname).text('Hello')
        for flags in ([], ['-n'], ['-f', 'woff2']):
            yield 'woff-lua-%s %s' % (wname, ' '.join(flags)), {wname: wdata, 'doc.dvi': ld.done()}, flags + ['doc.dvi'], HOME
    if os.path.exists(DIST + '/opentype/public/lm/lmroman10-regular.otf'):
        bad_w = to_woff(read(DIST + '/opentype/public/lm/lmroman10-regular.otf'))[:120]
        define = dvipdfmx.native_font('bad.woff')
        d = Dvi(kind=7).page().down(30 * SP).raw(define + b'\xac' + dvipdfmx.show_glyphs([1, 2, 3]))
        d.fonts['native'] = 1, define
        yield 'woff-truncated', {'bad.woff': bad_w, 'doc.xdv': d.done()}, ['doc.xdv'], HOME

    # Variable fonts: default shape + named instances (fvar/avar/gvar/MVAR/CFF2, TTF/TTC/WOFF)
    var_fonts = [
        ('/System/Library/Fonts/Supplemental/STIXTwoText.ttf', [0, 0x10000, 0x20000, 0x30000, 0x40000], list(range(1, 40))),
        ('/System/Library/Fonts/Supplemental/Skia.ttf', [0, 0x10000, 0x20000], list(range(1, 40))),
        ('/System/Library/Fonts/SFIndia.ttc', [0, 1, 0x10000, 0x20000, 0x10001], list(range(1, 35))),
        ('/System/Library/Fonts/ADTNumeric.ttc', [0, 0x10000, 0x20001], list(range(1, 30))),
    ]
    for path, indices, gids in var_fonts:
        if not os.path.exists(path): continue
        base = os.path.basename(path)
        for idx in indices:
            define = dvipdfmx.native_font(path, index=idx)
            d = Dvi(kind=7).page().down(30 * SP).raw(define + b'\xac' + dvipdfmx.show_glyphs(gids))
            d.fonts['native'] = 1, define
            xdv = d.done()
            for flags in FORMATS:
                yield 'var-%s-%x %s' % (base, idx, ' '.join(flags)), {'doc.xdv': xdv}, flags + ['doc.xdv'], HOME
        # LuaTeX-style [path]:index=N for named instance
        ld = Dvi().page().down(30 * SP).font('[%s]:index=%d' % (path, indices[1])).text('AB')
        yield 'var-lua-%s' % base, {'doc.dvi': ld.done()}, ['-n', 'doc.dvi'], HOME
    stix = '/System/Library/Fonts/Supplemental/STIXTwoText.ttf'
    if os.path.exists(stix):
        wdata = to_woff(read(stix))
        for idx in (0, 0x20000):
            define = dvipdfmx.native_font('stix.woff', index=idx)
            d = Dvi(kind=7).page().down(30 * SP).raw(define + b'\xac' + dvipdfmx.show_glyphs(list(range(1, 30))))
            d.fonts['native'] = 1, define
            yield 'var-woff-%x' % idx, {'stix.woff': wdata, 'doc.xdv': d.done()}, ['-n', 'doc.xdv'], HOME
