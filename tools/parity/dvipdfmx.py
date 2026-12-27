"""xdvipdfmx: documents from TeX, LaTeX, pLaTeX, upLaTeX and XeLaTeX, files written here for each special and each kind
of font, images of every format, encryption, every option, upstream's own test files, and broken files.

DVIPDFMX_FONTS=1 in the environment tries every font of the font map instead of one in sixty."""
import hashlib, os, random, re, shutil, struct, subprocess, tempfile, zlib
import dvips
from dvips import SP, WORDS, Dvi, made, specials, tfm_chars, u
from fonts import DIST, damaged, read
from run import BINS, ROOT

UP = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/dvipdfm-x')
KEEP = os.path.join(ROOT, 'build/parity/dvipdfmx')
SYSTEM = '/System/Library/Fonts/'
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'MKTEXPK': '0', 'MKTEXTFM': '0', 'HOME': '/nonexistent', 'TMPDIR': '..'}

# ---- Documents ----

LATEX = {
    'hyper': r'''\documentclass{article}\usepackage[dvipdfmx,bookmarksopen,bookmarksnumbered,pdftitle={A (title) \\ é},pdfauthor=Me,pdfpagemode=UseOutlines]{hyperref}\begin{document}\tableofcontents
\section{One α}\label{a}See \ref{b}, \href{http://example.org/x?y=1&z=%20}{this place}, \url{https://example.org/a_b}, \href{file:other.pdf}{file}, \hyperref[c]{''' + WORDS * 3 + r'''}
\subsection{Deeper}\subsubsection{Deepest}\newpage\section{Two}\label{b}\ref{a}\footnote{A note.}\pdfbookmark[1]{Extra}{x}\newpage\section{Three}\label{c}\cite{k}
\begin{thebibliography}{9}\bibitem{k}Book\end{thebibliography}\end{document}''',
    'form': r'''\documentclass{article}\usepackage[dvipdfmx]{hyperref}\begin{document}\begin{Form}\TextField[name=a,value=x]{Name}\CheckBox[name=b]{Yes}\PushButton[name=c,onclick={app.beep()}]{Go}\ChoiceMenu[name=d]{Pick}{one,two}\end{Form}\end{document}''',
    'graphics': r'''\documentclass{article}\usepackage[dvipdfmx]{graphicx,color,rotating}\begin{document}
Text \rotatebox{30}{turned $x^2$} \scalebox{2}[1.5]{big} \resizebox{5cm}{1cm}{wide} \reflectbox{mirror}
\textcolor{red}{red} {\color[rgb]{.1,.2,.7}blue\footnote{\textcolor{green}{green}}} \colorbox{yellow}{box} \fcolorbox{black}[gray]{.9}{box}
\begin{sidewaystable}\caption{Side}\begin{tabular}{l}a\\b\end{tabular}\end{sidewaystable}
\newpage \color{magenta} over \newpage more \pagecolor{cyan} \newpage last \end{document}''',
    'tikz': r'''\documentclass{article}\def\pgfsysdriver{pgfsys-dvipdfmx.def}\usepackage{tikz}\usetikzlibrary{shadings,patterns,decorations.pathmorphing,fadings}\begin{document}
\begin{tikzpicture}\draw[->,thick](0,0)--(3,2) node[above]{$x$};\shade[ball color=red](1,1)circle(.5);\shade[left color=blue,right color=green](0,0)rectangle(1,2);\fill[pattern=dots](0,0)rectangle(1,1);
\draw[decorate,decoration=snake,rotate=20](0,3)--(4,3);\node[draw,fill=blue!20,opacity=.5,rotate=30]at(2,2){node};\begin{scope}[transparency group,opacity=.3]\fill(0,0)circle(1);\fill[red](1,0)circle(1);\end{scope}\end{tikzpicture}
\pgfimage[width=2cm]{nosuch}\end{document}''',
    'beamer': r'''\documentclass[dvipdfmx]{beamer}\usetheme{Warsaw}\begin{document}\begin{frame}{T}\begin{itemize}\item a\pause\item b\end{itemize}\begin{block}{x}y\end{block}\end{frame}\section{S}\begin{frame}\frametitle{U}\structure{z}$\sum$\end{frame}\end{document}''',
    'geometry': r'''\documentclass{article}\usepackage[dvipdfm,a5paper,landscape,margin=1cm]{geometry}\begin{document}''' + WORDS * 30 + r'\end{document}',
    'fonts': r'''\documentclass{article}\usepackage[T1,T2A,OT1,TS1]{fontenc}\usepackage{lmodern,textcomp,marvosym,amssymb,fontawesome5}\begin{document}''' + WORDS +
             ''.join(r'\par{\fontencoding{T1}\fontfamily{%s}\selectfont %s \textit{%s} \textbf{%s} \"a\ss\o\k a\v s}' % (f, WORDS, WORDS, WORDS)
                     for f in ('lmr', 'lmss', 'lmtt', 'cmr', 'qtm', 'qhv', 'qpl', 'ptm', 'phv', 'pcr', 'pzc')) +
             r'\texteuro\textmu\Lightning\faIcon{home}$\mathbb{ABC}\mathfrak{abc}\varnothing$\end{document}',
}
JAPANESE = {
    'yoko': ('jarticle', r'\usepackage[dvipdfmx]{graphicx,color}', '日本語の文章です。「かぎ括弧」、句読点。カタカナと漢字と English を混ぜた段落。' * 12 + r'{\gt ゴシック体の文字}{\Large 大きな文字}$x^2$\rotatebox{30}{回転}'),
    'tate': ('tarticle', r'\usepackage[dvipdfmx]{hyperref}', '縦書きの文章です。「かぎ括弧」、句読点。' * 12 + r'\hbox{\yoko 横組み abc}\rensuji{12}月 \href{http://x.org}{太字の長い文字です}{\gt 太字}\section{節}\newpage 次の頁'),
    'hyper': ('jarticle', r'\usepackage[dvipdfmx,pdftitle=題名]{hyperref}\AtBeginDvi{\special{pdf:tounicode UTF8-UTF16}}', r'\section{日本語の節}文章\section{二つ目}文章\ref{x}'),
}
XETEX = {
    'latin': r'''\documentclass{article}\usepackage{fontspec}\setmainfont{texgyretermes-regular.otf}[BoldFont=texgyretermes-bold.otf]\begin{document}''' + WORDS * 9 + r'''\textbf{Bold ffi} é Ω ß\par
{\fontspec{texgyreheros-regular.otf}[Letters=SmallCaps,Numbers=OldStyle] Small Capitals 123}{\fontspec{lmmono10-regular.otf}typewriter}{\fontspec{lmroman10-regular.otf}[FakeSlant=.2,FakeBold=2,FakeStretch=1.3] fake}\end{document}''',
    'math': r'''\documentclass{article}\usepackage{unicode-math}\setmathfont{latinmodern-math.otf}\begin{document}\[\int_0^\infty e^{-x^2}dx=\frac{\sqrt\pi}2\quad\left(\sum_{k=1}^n\frac1k\right)^2\]\[\left\{\begin{matrix}a\\b\\c\\d\end{matrix}\right\}\]\setmathfont{xits-math.otf}$\mathbb{R}\mathcal{L}\mathfrak{g}$\end{document}''',
    'truetype': r'''\documentclass{article}\usepackage{fontspec}\begin{document}''' +
                ''.join(r'{\font\f="[%s%s]" at 11pt \f %s fi fl 0123 éüß\par}' % (SYSTEM, f, WORDS) for f in
                        ('Supplemental/Arial.ttf', 'Supplemental/Georgia Italic.ttf', 'Supplemental/Courier New.ttf', 'Geneva.ttf', 'Supplemental/Impact.ttf', 'Symbol.ttf')) + r'\end{document}',
    'collection': r'''\documentclass{article}\usepackage{fontspec}\begin{document}''' +
                  ''.join(r'{\font\f="[%s%s]" at 11pt \f Some words 日本語\par}' % (SYSTEM, f) for f in
                          ('Helvetica.ttc:0', 'Helvetica.ttc:2', 'Times.ttc:1', 'Menlo.ttc:0', 'Supplemental/Songti.ttc:1', 'Hiragino Sans GB.ttc:0', 'Palatino.ttc:0')) + r'\end{document}',
    'cjk': r'''\documentclass{article}\usepackage{fontspec}\begin{document}{\font\f="[%sSupplemental/Songti.ttc]" at 12pt \f 日本語の文章、中文字符「引号」。}{\font\f="[%sSupplemental/Songti.ttc]:vertical" at 12pt \f 日本語の文章、中文字符「引号」。}
{\font\f="[YinshuiSong-Regular.ttf]:script=hani;color=FF0000" at 12pt \f 天地玄黄宇宙洪荒}\end{document}''' % (SYSTEM, SYSTEM),
    'arabic': r'''\documentclass{article}\usepackage{fontspec}\TeXXeTstate=1\begin{document}{\font\f="[%sSupplemental/Arial.ttf]:script=arab" at 12pt \f \beginR السلام عليكم abc\endR}{\font\f="[%sSupplemental/Arial.ttf]:mapping=tex-text;color=00FF0080;letterspace=5" at 12pt \f shaded}\end{document}''' % (SYSTEM, SYSTEM),
    'hyper': r'''\documentclass{article}\usepackage{fontspec,hyperref,xcolor,graphicx}\hypersetup{pdftitle={Tïtle Ω},colorlinks}\begin{document}\tableofcontents\section{Ōne}\label{a}\ref{b}\textcolor{blue!50}{x}\href{http://x.org}{link}\rotatebox{45}{turn}\newpage\section{Two}\label{b}\ref{a}\end{document}''',
    'tikz': r'''\documentclass{article}\usepackage{tikz}\begin{document}\begin{tikzpicture}\draw(0,0)--(1,1)node{x};\shade[inner color=red](1,1)circle(1);\node[opacity=.5,fill=blue]at(2,2){t};\end{tikzpicture}\end{document}''',
    'cm': r'''\documentclass{article}\begin{document}''' + WORDS * 3 + r'''$\alpha+\beta$ \textbf{bold} \end{document}''',
}


def xdv(source):
    """The XDV file that XeLaTeX makes of `source`. It is kept for the next time."""
    data = source.encode()
    path = os.path.join(KEEP, hashlib.sha1(data).hexdigest()[:16] + '.xdv')
    if not os.path.exists(path):
        os.makedirs(KEEP, exist_ok=True)
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'doc.tex'), 'wb') as f:
                f.write(data)
            env = {'PATH': BINS[0] + ':/usr/bin:/bin', 'HOME': d, 'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'MKTEXPK': '0', 'MKTEXTFM': '0'}
            for _ in range(2):
                subprocess.run(['xelatex', '-no-pdf', '-interaction=batchmode', 'doc'], cwd=d, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            if not os.path.exists(os.path.join(d, 'doc.xdv')):
                raise SystemExit('xelatex made no XDV file of ' + source[:200])
            shutil.copy(os.path.join(d, 'doc.xdv'), path)
    return read(path)


def native_font(path, size=12 * SP, index=0, number=1, flags=0, more=b''):
    """The command that defines a font by its file in an XDV file."""
    name = path.encode()
    return b'\xfc' + u(number, 4) + u(size, 4) + u(flags, 2) + u(len(name), 1) + name + u(index, 4) + more


def show_glyphs(ids, wide=8 * SP, x=0, y=0):
    return b'\xfd' + u(wide, 4) + u(len(ids), 2) + b''.join(u(x, 4) + u(y, 4) for _ in ids) + b''.join(u(g, 2) for g in ids)


def type1_size(b):
    """How many glyphs a Type 1 font in PFB form says it has."""
    at, key, out = 6 + int.from_bytes(b[2:6], 'little'), 55665, bytearray()
    while b[at:at + 2] == b'\x80\2':
        n = int.from_bytes(b[at + 2:at + 6], 'little')
        for c in b[at + 6:at + 6 + n]:
            out.append(c ^ key >> 8)
            key = (c + key) * 52845 + 22719 & 0xffff
        at += 6 + n
    m = re.search(rb'/CharStrings\s+(\d+)', out)
    return len(re.findall(rb'\n/[^ ]+ \d+ (?:RD|-\|) ', out[m.start():])) if m else 0


def glyphs(path, seed=0, index=0, flags=0, more=b''):
    """An XDV file with some glyphs of a font."""
    # XeTeX never asks for glyphs that a font lacks, and the original reads beyond its table for Type 1 fonts
    r, most = random.Random(seed), min(200, type1_size(read(path)) - 1) if path.endswith('.pfb') else 200
    d = Dvi(kind=7).page().down(30 * SP)
    define = native_font(path, index=index, flags=flags, more=more)
    d.raw(define + b'\xac')
    for _ in range(8):
        most = max(2, most)
        for g in sorted(r.sample(range(1, most), min(6, most - 1))) if seed % 3 and most > 1 else range(1, most, most // 8 + 1):
            d.raw(show_glyphs([g]))
    d.fonts['native'] = 1, define
    return d.done()


def documents():
    for name, data in dvips.documents():
        yield 'dvips-' + name, 'doc.dvi', data
    for name, s in LATEX.items():
        yield 'latex-' + name, 'doc.dvi', made('latex', s)
    for name, (cls, pre, s) in JAPANESE.items():
        yield 'platex-' + name, 'doc.dvi', made('platex', r'\documentclass{%s}%s\begin{document}%s\end{document}' % (cls, pre, s))
        yield 'uplatex-' + name, 'doc.dvi', made('uplatex', r'\documentclass{%s}%s\begin{document}%s 𠮷野家 한국어 简体 ①②\end{document}' % ('u' + cls, pre, s))
    for name, s in XETEX.items():
        yield 'xelatex-' + name, 'doc.xdv', xdv(s)


def alive(files, args):
    """Whether the program of the release doesn't crash or end at a fixed limit, which ours has not."""
    with tempfile.TemporaryDirectory() as d:
        for n, b in files.items():
            with open(os.path.join(d, n), 'wb') as f:
                f.write(b)
        r = subprocess.run([os.path.join(BINS[0], 'xdvipdfmx')] + args, cwd=d, env={**ENV, 'PATH': BINS[0]}, capture_output=True)
        return r.returncode >= 0 and b'STACK_DEPTH_MAX' not in r.stderr


# ---- Images ----

SUITE = os.path.join(ROOT, 'vendor/texlive-20260301-source/libs/libpng/libpng-src/contrib/pngsuite')
CONVERT = ['-D', "/bin/cp conv.pdf '%o'"]
SAMPLES = {n: read(os.path.join(UP, 'tests', n)) for n in ('image.bmp', 'image.jp2', 'image.jpeg', 'image.pdf', 'image.png')}


def image(name, more='', **k):
    return specials('pdf:image %s(%s)' % (more, name), **k)


def chunk(kind, data=b''):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def profile(space=b'RGB ', size=None, version=0x02100000, kind=b'mntr', intent=0):
    tags = struct.pack('>I', 1) + b'desc' + struct.pack('>II', 144, 12)
    body = tags + b'desc' + b'\0' * 8
    h = struct.pack('>I4sI4s4s4s', 128 + len(body), b'test', version, kind, space, b'XYZ ') + struct.pack('>6H', 2020, 1, 2, 3, 4, 5) + b'acspAPPL' + b'\0\0\0\x81' + b'mnfcmodl' + b'\0' * 8
    h += struct.pack('>I', intent) + bytes.fromhex('0000f6d6000100000000d32d') + b'crea'
    return h.ljust(128, b'\0') + body


CHUNKS = {
    'gama': chunk(b'gAMA', struct.pack('>I', 45455)), 'gamb': chunk(b'gAMA', struct.pack('>I', 100000)), 'gamc': chunk(b'gAMA', struct.pack('>I', 700)),
    'gamd': chunk(b'gAMA', struct.pack('>I', 30000)), 'chrm': chunk(b'cHRM', struct.pack('>8I', 31270, 32900, 64000, 33000, 30000, 60000, 15000, 6000)),
    'chrb': chunk(b'cHRM', struct.pack('>8I', 31270, 0, 64000, 33000, 30000, 60000, 15000, 6000)), 'chrc': chunk(b'cHRM', struct.pack('>8I', *[30000] * 8)),
    'srgb': chunk(b'sRGB', b'\2'), 'srgx': chunk(b'sRGB', b'\7'), 'sbit': chunk(b'sBIT', b'\5\6\7'), 'phys': chunk(b'pHYs', struct.pack('>IIB', 3000, 6000, 1)),
    'phyz': chunk(b'pHYs', struct.pack('>IIB', 3, 6, 0)), 'iccp': chunk(b'iCCP', b'name\0\0' + zlib.compress(profile())),
    'iccg': chunk(b'iCCP', b'gray\0\0' + zlib.compress(profile(b'GRAY'))), 'icc4': chunk(b'iCCP', b'four\0\0' + zlib.compress(profile(version=0x04200000, intent=1))),
    'xmp': chunk(b'iTXt', b'XML:com.adobe.xmp\0\0\0\0\0<x/>'), 'xmpz': chunk(b'iTXt', b'XML:com.adobe.xmp\0\1\0\0\0' + zlib.compress(b'<x/>')),
    'text': chunk(b'tEXt', b'XML:com.adobe.xmp\0<x/>'), 'junk': chunk(b'teSt', b'junk'), 'bad': struct.pack('>I', 4) + b'gAMA' + b'\0\0\1\0junk',
}


def png(wide, high, depth, kind, extra=b'', palette=b'', seed=0, lace=0):
    r = random.Random(seed)
    n = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind]
    raw = b''
    for x, y, dx, dy in ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)) if lace else ((0, 0, 1, 1),):
        w = (wide - x + dx - 1) // dx
        if w > 0:
            for _ in range(y, high, dy):
                raw += bytes((r.randrange(5),)) + bytes(r.choice((0, 0, 255, r.randrange(256))) for _ in range((w * depth * n + 7) // 8))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', wide, high, depth, kind, 0, 0, lace)) + extra + palette + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND'))


def pngs():
    for base, _, names in sorted(os.walk(SUITE)):
        for n in sorted(names):
            if n.endswith('.png'):
                yield n[:-4], read(os.path.join(base, n))
    colors = chunk(b'PLTE', bytes(i * 37 & 255 for i in range(48)))
    clear = {0: (b'\0\5', b'\0\5'), 2: (b'\0\5\0\6\0\7',) * 2, 3: (b'\0\xff\0', b'\0\x80\xff\x30')}
    r = random.Random(5)
    for i in range(90):
        kind, depth = r.choice([(0, 1), (0, 2), (0, 4), (0, 8), (0, 16), (2, 8), (2, 16), (3, 1), (3, 2), (3, 4), (3, 8), (4, 8), (4, 16), (6, 8), (6, 16)])
        some = r.sample(sorted(CHUNKS), r.choice((1, 1, 2, 3)))
        late = b''
        if kind == 3:
            late = colors if depth >= 4 else chunk(b'PLTE', bytes(100 + i * 7 & 255 for i in range(3 << depth)))
        if kind in clear and r.random() < .5:
            late += chunk(b'tRNS', r.choice(clear[kind])[:1 << depth if kind == 3 else 6])
        wide, high = r.choice(((9, 7), (70, 5), (5, 70), (66, 66)))
        yield 'made%d-%d-%d-%s' % (i, kind, depth, '-'.join(some)), png(wide, high, depth, kind, b''.join(CHUNKS[c] for c in some), late, i, i % 4 == 0)


def segment(kind, data):
    return b'\xff' + bytes((kind,)) + struct.pack('>H', len(data) + 2) + data


def exif(order='>', x=(300, 1), y=(300, 1), unit=2, more=()):
    tags = [(282, 5, 1, None), (283, 5, 1, None), (296, 3, 1, struct.pack(order + 'HH', unit, 0))] + list(more)
    at = 8 + 2 + 12 * len(tags) + 4
    b = (b'MM' if order == '>' else b'II') + struct.pack(order + 'HIH', 42, 8, len(tags))
    for t, k, n, v in tags:
        if v is None:
            v = struct.pack(order + 'I', at + (0 if t == 282 else 8))
        b += struct.pack(order + 'HHI', t, k, n) + v
    return segment(0xe1, b'Exif\0\0' + b + b'\0\0\0\0' + struct.pack(order + '4I', *x, *y))


def jpegs():
    def head(n, wide=20, high=30, bits=8):
        return b'\xff\xc0' + struct.pack('>HBHHB', 8 + 3 * n, bits, high, wide, n) + b''.join(bytes((i + 1, 0x11, 0)) for i in range(n))
    tail = b'\xff\xda\0\3xdata\xff\0more\xff\xd9'
    jfif = lambda u, x, y: segment(0xe0, b'JFIF\0\1\1' + struct.pack('>BHHBB', u, x, y, 0, 0))
    icc = lambda i, n, d: segment(0xe2, b'ICC_PROFILE\0' + bytes((i, n)) + d)
    p, g = profile(), profile(b'GRAY')
    xmp = segment(0xe1, b'http://ns.adobe.com/xap/1.0/\0<x/>')
    many = {
        'plain': b'', 'inch': jfif(1, 300, 200), 'cm': jfif(2, 100, 90), 'none': jfif(0, 1, 1), 'zero': jfif(1, 0, 0), 'exif': exif(), 'exifcm': exif('<', unit=3),
        'both': jfif(1, 72, 72) + exif(), 'same': jfif(1, 300, 300) + exif(), 'exifzero': exif(x=(3, 0)), 'ms': exif(x=(0, 1), more=[(0x5110, 1, 1, b'\1\0\0\0'), (0x5111, 4, 1, struct.pack('>I', 5000)), (0x5112, 4, 1, struct.pack('>I', 4000))]),
        'exifbad': exif(more=[(0x5110, 3, 1, b'\1\0\0\0')]), 'exifcut': segment(0xe1, b'Exif\0\0MM\0*\0\0\0\x08\0\3\1\x1a'), 'exifodd': segment(0xe1, b'Exif\0\0MZ\0*\0\0\0\x08\0\3\1\x1a\0\5\0\0'),
        'icc': icc(1, 1, p), 'icc2': icc(1, 2, p[:60]) + icc(2, 2, p[60:]), 'iccmiss': icc(1, 3, p[:60]) + icc(3, 3, p[60:]), 'iccgray': icc(1, 1, g), 'iccbad': icc(1, 1, p[:100] + b'x' + p[101:]),
        'icc4': icc(1, 1, profile(version=0x05000000, intent=2)), 'iccid': icc(1, 1, p[:84] + b'0123456789abcdef' + p[100:]), 'iccclass': icc(1, 1, profile(kind=b'link')), 'iccsize': icc(1, 1, p + b'\0\0\0\0'),
        'iccodd': icc(1, 1, p + b'\0'), 'icclong': icc(1, 1, p[:36] + b'abcd' + p[40:]), 'xmp': xmp, 'xmp2': xmp * 2, 'adobe': segment(0xee, b'Adobe\0\x64\0\0\0\0\2'), 'app13': segment(0xed, b'Photoshop'), 'com': segment(0xfe, b'comment'),
        'short': segment(0xe0, b'JF'), 'jfxx': segment(0xe0, b'JFXX\0\x10abc'), 'other1': segment(0xe1, b'something'), 'fill': b'\xff\xff\xff' + segment(0xfe, b'x')[1:],
    }
    for name, b in many.items():
        for n in (1, 3, 4) if name in ('plain', 'adobe', 'icc', 'iccgray') else (3,):
            yield '%s-%d' % (name, n), b'\xff\xd8' + b + head(n) + tail
    yield 'two', b'\xff\xd8' + head(2) + tail
    yield 'cut', b'\xff\xd8' + head(3)[:9]
    yield 'cut2', b'\xff\xd8\xff\xe0\0'
    yield 'cut3', b'\xff\xd8\xff\xe0\0\x20JF'
    yield 'end', b'\xff\xd8\xff\xd9'
    yield 'sips', SAMPLES['image.jpeg']


def jp2s():
    box = lambda kind, data: struct.pack('>I', len(data) + 8) + kind + data
    start = box(b'jP  ', b'\r\n\x87\n') + box(b'ftyp', b'jp2 \0\0\0\0jp2 ')
    ihdr = box(b'ihdr', struct.pack('>IIHBBBB', 30, 40, 3, 7, 7, 0, 0))
    res = lambda k: box(k, struct.pack('>4HBB', 300, 1, 200, 3, 2, 1))
    cdef = lambda *a: box(b'cdef', struct.pack('>H', len(a)) + b''.join(struct.pack('>3H', *x) for x in a))
    code = box(b'jp2c', b'codestream')
    for name, inner in {'plain': b'', 'resc': box(b'res ', res(b'resc')), 'resd': box(b'res ', res(b'resd') + res(b'resc')), 'resx': box(b'res ', res(b'resx')), 'alpha': cdef((0, 0, 1), (1, 1, 0)), 'alpha2': cdef((0, 1, 1), (9, 2, 0)),
                        'colr': box(b'colr', b'\1\0\0\0\0\0\x10'), 'unknown': box(b'what', b'x'), 'zero': b'\0\0\0\0colr'}.items():
        yield name, start + box(b'jp2h', ihdr + inner) + code
    yield 'nohead', start + code
    yield 'noihdr', start + box(b'jp2h', res(b'colr')) + code
    yield 'last', start + box(b'jp2h', ihdr) + b'\0\0\0\0jp2cdata'
    yield 'long', start + box(b'jp2h', ihdr) + b'\0\0\0\1jp2c' + struct.pack('>II', 0, 20) + b'data'
    yield 'cut', start + box(b'jp2h', ihdr)[:20]
    yield 'jpx', box(b'jP  ', b'\r\n\x87\n') + box(b'ftyp', b'jpx \0\0\0\0jp2 jpxb') + box(b'jp2h', ihdr) + code
    yield 'jpm', box(b'jP  ', b'\r\n\x87\n') + box(b'ftyp', b'jpm \0\0\0\0jp2 jpxb') + box(b'jp2h', ihdr) + code
    yield 'sample', SAMPLES['image.jp2']


def bmps():
    yield from ((n[:-4], b) for n, b in dvips.pictures().items() if n.endswith('.bmp'))
    b = dvips.pictures()['bmp8.bmp']
    yield 'sample', SAMPLES['image.bmp']
    yield 'down', b[:22] + struct.pack('<i', -9) + b[26:]
    yield 'cut', b[:-5]
    yield 'cuthead', b[:30]
    yield 'cutcolors', b[:100]
    yield 'bits', b[:28] + b'\x10\0' + b[30:]
    yield 'bits2', b[:28] + b'\x20\0' + b[30:]
    yield 'planes', b[:26] + b'\2\0' + b[28:]
    yield 'packing', b[:30] + b'\3\0\0\0' + b[34:]
    yield 'reserved', b[:6] + b'\1' + b[7:]
    yield 'header', b[:14] + b'\x29' + b[15:]
    yield 'os2', b'BM' + struct.pack('<IHHIIHHHH', 0, 0, 0, 32, 12, 5, 6, 1, 1) + bytes(range(6)) + b'\xa8\0\0\0' * 6
    r = random.Random(1)
    yield 'tall', b'BM' + struct.pack('<IHHIIiiHHIIiiII', 0, 0, 0, 54, 40, 7, 70, 1, 24, 0, 0, 0, 0, 0, 0) + bytes(r.randrange(256) for _ in range(24 * 70))
    for i in range(8):
        four = i % 2
        yield 'rle%d' % i, b'BM' + struct.pack('<IHHIIiiHHIIiiII', 0, 0, 0, 54 + 64, 40, 9, 5, 1, 4 if four else 8, 1 + four, 0, 0, 0, 0, 0) + bytes(64) + b''.join(
            r.choice((b'\3\x25\2\x41', b'\5\x67\0\3\x12\x34' + (b'' if four else b'\x56\0'), b'\0\2\1\0\2\x33')) + b'\0\0' for _ in range(5)) + b'\0\1' + bytes(20)


def image_cases():
    for n, b in pngs():
        for v in ('3', '4', '5', '7') if n.startswith('made') else ('3', '5'):
            yield 'png-%s -V %s' % (n, v), {'doc.dvi': image('i.png'), 'i.png': b}, ['-V', v, 'doc.dvi'], ENV
    for kind, all in (('jpeg', jpegs()), ('jp2', jp2s()), ('bmp', bmps())):
        for n, b in all:
            for flags in ('', '-V 3 -v', '--dvipdfm -v'):
                yield '%s-%s %s' % (kind, n, flags), {'doc.dvi': image('i.' + kind), 'i.' + kind: b, 'conv.pdf': SAMPLES['image.pdf']}, flags.split() + CONVERT + ['doc.dvi'], ENV
    for n in SAMPLES:
        for more in ('width 3cm ', 'height 20pt depth 5pt ', 'scale 2 ', 'xscale 2 yscale .5 rotate 30 ', 'bbox 0 0 50 50 clip 1 ', '@name width 3cm ', 'matrix 1 0 .2 1 3 4 ', 'page 1 pagebox mediabox ', 'pagebox artbox ', 'page 9 ', 'hide width 1in ', 'width 1in height 2in rotate 90 '):
            yield 'image-%s %s' % (n, more), {'doc.dvi': specials('pdf:image %s(%s)' % (more, n), 'pdf:uxobj @name', 'PAGE', 'pdf:image (%s)' % n, 'pdf:image (%s) << /Interpolate true >>' % n), n: SAMPLES[n]}, ['doc.dvi'], ENV
    # Differs: the original takes a converter's failure for success, so that it stops later with "pdf_link_obj(): passed invalid object."
    yield 'convert-fails', {'doc.dvi': image('i.eps'), 'i.eps': b'%!PS\n'}, CONVERT + ['doc.dvi'], ENV
    for n, b in SAMPLES.items():
        for i, d in enumerate(damaged(b, 7, 30)):
            files = {'doc.dvi': image(n), n: d, 'conv.pdf': SAMPLES['image.pdf']}
            if alive(files, ['doc.dvi']):
                yield 'image-damaged-%s-%d' % (n, i), files, CONVERT + ['doc.dvi'], ENV


def included_pdfs():
    """PDF files of the distribution, of all sizes."""
    all = []
    for base, _, names in os.walk(os.path.join(ROOT, 'texlive-release/texmf-dist')):
        all += [os.path.join(base, n) for n in names if n.lower().endswith('.pdf')]
    all.sort()
    step = 1 if os.environ.get('DVIPDFMX_FONTS') else max(1, len(all) // 120)
    for p in all[::step]:
        yield os.path.relpath(p, os.path.join(ROOT, 'texlive-release/texmf-dist')), read(p)


def pdf_cases():
    for n, b in included_pdfs():
        if len(b) < 3 << 20:
            yield 'pdf-' + n, {'doc.dvi': specials('pdf:image (i.pdf)', 'pdf:image page 2 pagebox cropbox (i.pdf)', 'PAGE', 'pdf:image page 1 clip 1 (i.pdf)'), 'i.pdf': b, 'conv.pdf': SAMPLES['image.pdf']}, ['-V', '7'] + CONVERT + ['doc.dvi'], ENV
            yield 'pdf-one-' + n, {'doc.dvi': specials('pdf:image (i.pdf)'), 'i.pdf': b, 'conv.pdf': SAMPLES['image.pdf']}, CONVERT + ['doc.dvi'], ENV


# ---- Specials ----

# Each entry is one page, with the specials apart by a bar.
SPECIALS = r"""pdf:pagesize width 100bp height 200bp|pdf:pagesize width 300bp height 200bp
pdf:pagesize default
papersize=100mm,200mm
papersize=5in,3in|landscape
papersize a4
landscape
pdf:bcolor [1 0 0]|pdf:bcolor 0.5|pdf:ecolor|pdf:ecolor
pdf:bcolor [.1 .2 .3 .4] [1 0 0]|pdf:scolor [0 1 0]|pdf:ec|pdf:ec
pdf:bc red|pdf:bgray .3|pdf:egray|pdf:ec
pdf:bcolor rgb 1 0 0|pdf:endcolor
pdf:bcolor cmyk 1 0 0 .5|pdf:ecolor|pdf:begincolor gray .3|pdf:endcolor
pdf:bgcolor [1 1 0]
pdf:bbc [.1 .2 .3]|PAGE|pdf:bgc 1
color push rgb 1 0 0|color push cmyk 0 1 0 0|color pop|color push gray .5|color pop|color pop
color push Red|color Blue|color push BrickRed|color pop|color pop
color push hsb .3 .5 .7|color pop|color pop
color push nosuch|color push|color|color pop
color push spot MySpot 1 0 0 0|color pop
background rgb 1 1 0|PAGE|background gray 1
background White|background nosuch
pdf:content 1 0 0 RG 10 w 0 0 m 100 100 l S
pdf:literal direct 1 0 0 RG|pdf:literal 5 w 0 0 m 50 50 l S|pdf:literal reset
pdf:code q 1 0 0 rg|pdf:code Q
pdf:literal page q|pdf:literal page Q
pdf:bcontent|pdf:literal 0 0 10 10 re f|pdf:econtent
pdf:econtent
pdf:btrans matrix 1 0 0 1 10 20|pdf:etrans
pdf:btrans rotate 30 scale 2|pdf:btrans xscale 2 yscale .5|pdf:etrans|pdf:etrans
pdf:begintransform width 3in|pdf:endtransform
pdf:etrans
x:gsave|x:rotate 30|x:scale 2 .5|x:grestore|x:bscale 2|x:escale
x:gsave|x:gsave
x:backgroundcolor FF0000|x:textcolor 00FF00|x:textcolorpush 0000FF|x:textcolorpop|x:rulecolor 112233|x:rulecolorpush 445566|x:rulecolorpop
x:renderingmode 1|x:renderingmode 2 .5 1 0 0 RG|x:renderingmode 9|x:renderingmode 0
x:shadow(2,3)|x:colorshadow(1,2,.5)|x:fontmapline cmr10 cmr10 <cmr10.pfb|x:initoverlay foo|x:clipoverlay foo
x:nosuch thing
pdf:dest (one) [@thispage /XYZ @xpos @ypos null]|pdf:ann width 50bp height 10bp depth 2bp << /Type /Annot /Subtype /Link /A << /S /GoTo /D (one) >> >>
pdf:dest (a) [@thispage /Fit]|pdf:dest (b) [@page1 /XYZ 1 2 3]|pdf:dest <6162> [@nextpage /FitH @ypos]|PAGE|pdf:dest (a) [@prevpage /FitR @xpos @ypos @xpos @ypos]
pdf:dest nothing|pdf:dest (x)|pdf:dest (x) 5
pdf:ann bbox 10 20 30 40 << /Subtype /Text /Contents (hello) >>|pdf:ann @note width 10bp height 5bp << /Subtype /Text /Contents <feff0041> >>|pdf:put @note << /Open true >>
pdf:annot width 1in << /Subtype /Link /A << /S /URI /URI (http://a.b/c\)d) >> /Border [0 0 1] /C [1 0 0] >>
pdf:ann width 1in
pdf:bann << /Subtype /Link /A << /S /URI /URI (http://x.y) >> >>|pdf:eann|pdf:bann << /Subtype /Link /Dest (one) >>|PAGE|pdf:eann|pdf:eann
pdf:link << /Subtype /Link >>|pdf:nolink|pdf:link|pdf:eann
pdf:bann << /Subtype /Link >>|pdf:xannot|pdf:eann
pdf:outline 1 << /Title (One) /A << /S /GoTo /D (a) >> >>|pdf:outline 2 << /Title (Two) >>|pdf:outline 3 << /Title <feff00e9> >>|pdf:out [-] 1 << /Title (Three) >>|pdf:out 5 << /Title (Deep) >>
pdf:outline [] 1 << /Title (A) >>|pdf:outline [-] 2 << /Title (B) >>|pdf:outline 3 << /Title (C) >>|pdf:outline [] 2 << /Title (D) /C [1 0 0] /F 2 >>
pdf:out 0 << /Title (Zero) >>|pdf:out x|pdf:out 1 << /Title >>
pdf:article @art << /Title (Story) >>|pdf:bead @art width 1in height 1in|PAGE|pdf:bead @art bbox 0 0 100 100|pdf:thread @art width 1in
pdf:bead @none width 1in
pdf:docinfo << /Title (A title) /Author (Me) /Custom (x) /CreationDate (D:20200101000000Z) >>|pdf:docinfo << /Title (Other) /Keywords <feff3042> >>
pdf:docinfo << /Title 5 /Trapped /True >>|pdf:docview << /PageMode /UseOutlines /ViewerPreferences << /FitWindow true >> >>|pdf:docview << /Names << /X 1 >> /PageLayout /TwoColumn >>
pdf:docinfo nothing|pdf:docview|pdf:docinfo << /Title (unfinished
pdf:object @a << /X 1 /Y [1 2 @b] >>|pdf:obj @b [ 1 2.50 -3 (x\)y\101\n) <4142> /N#20ame true null ]|pdf:put @a << /Z @page1 >>|pdf:put @b 5 6|pdf:put @a /Q 7
pdf:object @a 5|pdf:close @a|pdf:object @a 6|pdf:put @a 7|pdf:put @nope << >>|pdf:close @nope
pdf:object << /X 1 >>|pdf:object @x|pdf:object @y [ 1 << /A >> ]
pdf:object @thispage << >>|pdf:put @thispage << /Rotate 90 >>|pdf:put @catalog << /Lang (en) >>|pdf:put @docinfo << /Foo (bar) >>|pdf:put @pages << /X 1 >>|pdf:put @names << /Y 2 >>|pdf:put @resources << /ExtGState << /G << /CA .5 >> >> >>
pdf:put @prevpage << /A 1 >>|pdf:put @nextpage << /B 1 >>|pdf:put @page3 << /C 1 >>|PAGE
pdf:stream @s (0 0 10 10 re f) << /Type /XObject /Subtype /Form /BBox [0 0 10 10] >>|pdf:stream @t (abc)|pdf:put @s << /Matrix [1 0 0 1 0 0] >>|pdf:obj @u @s
pdf:fstream @f (data.txt) << /X 1 >>|pdf:fstream @g (nosuch.txt)|pdf:fstream @h (data.txt)
pdf:stream @s <414243> << /Filter /ASCIIHexDecode >>
pdf:names @d (a) << /X 1 >> (b) @d|pdf:names @d [ (c) 1 (d) 2 ]
pdf:pageresources << /ExtGState << /G1 << /CA .5 >> >> >>|PAGE|pdf:pageresources << /ExtGState << /G2 << /ca .5 >> >> /ColorSpace << /C [/Separation /X /DeviceGray << >>] >> >>
pdf:trailerid [ (0123456789abcdef) (fedcba9876543210) ]
pdf:trailerid (0123456789abcdef)
pdf:trailerid x
pdf:minorversion 7|pdf:majorversion 2
pdf:minorversion 4
pdf:tounicode 90ms-RKSJ-UCS2|pdf:docinfo << /Title (abc) >>
pdf:tounicode nosuch
pdf:bxobj @f width 100bp height 50bp depth 10bp|pdf:content 1 0 0 rg 0 0 50 50 re f|pdf:exobj|pdf:uxobj @f|pdf:uxobj @f width 50bp rotate 20|pdf:uxobj @f << >>
pdf:bxobj @f bbox 0 0 100 50|pdf:exobj << /Group << /S /Transparency >> >>|pdf:uxobj @f|pdf:bxobj @g width 1in|pdf:uxobj @f|pdf:exobj|pdf:uxobj @g
pdf:exobj|pdf:uxobj @nothing|pdf:bxobj @k|pdf:bxobj @l width 1in height 1in
pdf:uxobj @later|pdf:bxobj @later width 1in height 1in|pdf:exobj
pdf:bxgstate << /CA .5 >>|pdf:exgstate
pdf:bgstate|pdf:config z 3
pdf:mapline cmr10 cmr12 <cmr12.pfb|pdf:mapline + cmti10 cmti10 " .3 SlantFont " <cmti10.pfb|pdf:mapline - cmbx10|pdf:mapfile own.map
pdf:bop << >>|pdf:eop
pdf:bop 1 w|PAGE|pdf:eop (x)|PAGE|pdf:bop
pdf:nosuch command|pdf:|pdf: bcolor [1 0 0]|PDF:ecolor
pdf:encrypt ownerpw (own) userpw (use) length 40 perm 20
pdf:encrypt ownerpw (own) userpw () length 128 perm 4
pdf:encrypt ownerpw () userpw (use) length 256 perm 2052
pdf:encrypt userpw (use)|pdf:docinfo << /Title (secret) >>
pdf:bcolor [1 0 0
pdf:pagesize width 100bp height 200bp xoffset 3cm yoffset 2cm
pdfcolorstackinit 1 page direct (0 g)|pdfcolorstack 1 push (1 0 0 rg)|pdfcolorstack 1 current|pdfcolorstack 1 set (0 1 0 rg)|pdfcolorstack 1 pop
pdffontattr f1 << /X 1 >>
dvipdfmx:config z 3|dvipdfmx:config C 0x40|dvipdfmx:config V 4
dvipdfmx:config p a5|dvipdfmx:config d 5|dvipdfmx:config nosuch 5|dvipdfmx:config
pn 10|pa 0 0|pa 100 100|fp|pa 0 0|pa 100 0|pa 100 100|sh .3|fp|pa 0 0|pa 50 50|da .1|pa 0 0|pa 50 90|dt .05|pa 0 0|pa 50 50|pa 100 0|sp|ar 100 100 50 50 0 3|ia 100 100 50 50 0 6.3
bk|pa 0 0|pa 100 0|pa 100 100|pa 0 0|fp|wh|pa 0 0|pa 100 0|pa 100 100|pa 0 0|ip|sh|ar 0 0 90 40 1 2|tx ff|pa 0 0|pa 9 9|pa 9 0|fp
pn 0|pa 1 1|fp|pa|pn|sh 2|ar 1 2|pn 5|ar 50 50 50 50 0 6.283|sp .2|sp
html:<a href="http://x.y/z">|html:</a>|html:<a name="here">|html:</a>|html:<a href="#here">|html:</a>|html:<img src="image.png">|html:<base href="http://base/">
html:<a href="other.pdf#n">|PAGE|html:</a>|html:</a>|html:<nosuch>|html:<a>|html:junk
src:12file.tex|pos:fxy abc|om: x
ps:0 0 moveto|ps: gsave 1 0 0 setrgbcolor 10 0 rlineto stroke|ps: grestore
ps::[begin] 72 72 translate|ps::[end] 1 setgray|ps::[nobreak] 30 rotate|ps:: 2 2 scale
ps: currentpoint currentpoint translate 1.5 1.5 scale neg exch neg exch translate|ps: currentpoint currentpoint translate 1 1.5 div 1 1.5 div scale neg exch neg exch translate
ps: gsave currentpoint currentpoint translate 30 neg rotate neg exch neg exch translate|ps: currentpoint grestore moveto
ps: 1 0 0 setrgbcolor|ps: .5 setgray|ps: 1 2 3|ps: nosuch|ps: (string) pop|ps: 5 dict begin /a 1 def end
"0 0 moveto 100 0 rlineto 2 setlinewidth stroke 10 10 50 0 360 arc fill
"newpath 0 0 moveto 1 0 0 setrgbcolor 100 100 lineto closepath gsave fill grestore 0 setgray stroke
"/x 5 def x x moveto {1 2} exec [ 3 2 ] 0 setdash 1 setlinecap 1 setlinejoin 5 setmiterlimit 10 10 20 20 30 0 curveto stroke
!/foo 1 def|header=nosuch.pro
psfile=image.png|PSfile="image.pdf" llx=0 lly=0 urx=100 ury=100 rwi=500 clip|psfile=image.jpeg hoffset=10 voffset=20 hscale=50 vscale=50 angle=30
ps: plotfile image.pdf
pdf:image (nosuch.png)|pdf:image nosuch|pdf:image page 0 (image.pdf)
postscriptbox{10pt}{20pt}{image.pdf}
em:message hello|em:line 1,2|
pdf:put @ << >>|pdf:object @ 5|pdf:object @a << /A @ /B 1 >>|pdf:object @b [ @ 1 ]
pdf:object @a << /A 1|pdf:object @b [ 1 2|pdf:object @c (abc|pdf:object @d <41|pdf:object @e /|pdf:object @f 1 0 R|pdf:object @g +-1|pdf:object @h 1e5|pdf:object @i .
pdf:object @a << /Length 5 >> stream\nabcde\nendstream|pdf:object @b << /X @a /Length 16 >> stream\naaaaaaaaaaaaaaaa endstream|pdf:obj @c << /Length 16 /Y 2 >>stream aaaaaaaaaaaaaaaaendstream more|pdf:put @a << /Z @b >>
pdf:object @a << /Filter /ASCIIHexDecode /Length 24 /N [1 @thispage] >>  stream\n414243444546474849505152endstream|pdf:object @b << /Length 11 >> stream\n01234567890\nendstream|pdf:put @b << /S @a >>|pdf:put @a << /T @b >>|pdf:close @a
pdf:object @a << /Length 9 >> stream\nabcde\nendstream|pdf:object @b << >> stream\nabcde\nendstream|pdf:object @c << /Length -1 >> stream\nabcde\nendstream|pdf:object @d << /Length 99 >> stream\nabcde\nendstream|pdf:object @e << /Length 5 >> stream\nabcdendstream
pdf:object @n 5|pdf:object @a << /Length @n >> stream\nabcde\nendstream|pdf:object @b << /Length 0 >> stream\nendstream|pdf:object @c << /Length 0 >>streamendstream|pdf:object @d << /Length 1 >>stream|pdf:object @e << /Length 5.7 >> stream\nabcde\r\nendstream|pdf:put @thispage << /A @a /B @b /C @c /D @d /E @e >>
pdf:docinfo << /Title (\xe9\xff\x80) >>|pdf:dest (\xe9) [@thispage /Fit]|pdf:nosuch\xe9 x"""

# The same for files of XeTeX.
OPTIONS = """-c|-l|-l -p a5|-m 1.5|-m .5 -x 2cm -y 3cm|-m 0|-o out.pdf|-o -|-p a4|-p a3|-p letter|-p b5|-p jisb5|-p 10cm,20cm|-p 100bp,3in|-p nosuch|-p 5|-p executive|-p ledger
-s 1|-s 2|-s 1-2|-s 2-1|-s -2|-s 2-|-s 1,3|-s -|-s 3|-s 1-2,1|-s x|-s 1x|-x 1in|-y -1cm|-x 5|-x 3truecm|-y 1zz|-g 5pt|-g 1cm|-g x
-z 0|-z 1|-z 2|-z 3|-z 4|-z 5|-z 6|-z 7|-z 8|-z 9|-z 10|-z x|-d 0|-d 1|-d 2|-d 4|-d 5|-d 6|-d 9|-V 2|-V 3|-V 4|-V 5|-V 6|-V 7|-V 8|-V 1.4|-V 1.7|-V 2.0|-V 2.1|-V 1.2|-V 0|-V x
-C 2|-C 4|-C 8|-C 0x10|-C 0x20|-C 0x40|-C 0x7e|-C -1|-C x|-O 0|-O 1|-O 2|-O 9|-r 300|-r 1200|-r 0|-q|-qq|-v|-vv|-vvv|-vvvv|-t|-E|-e|-I 0|-I -1|-I 5|-K 128|-K 40|-P 0x14|-P 20
-f own.map|-f nosuch.map|-f own|-f +own.map|-i own.cfg|-i nosuch.cfg|-i bad.cfg|-i a/b.cfg|-M|--dvipdfm|--dvipdfm -r 300|--dvipdfmx|--kpathsea-debug 0|--mvorigin|--pdfm-str-utf8
--help|-h|--version|--showpaper|--help x|--vers|--nosuch|-Q|-W 5|-o|-p|--kpathsea-debug|doc2.dvi doc.dvi|-D true|-D|-S|--help=5|--dvipdfm -q|-- |-"""
CFG = '% a comment\nz 3\n\nd  4\np a5 \nC 0x40\nx 1.5in % more\nV 6\nf own.map\n'
OWN = {'own.map': 'cmr10 cmr10 <cmr10.pfb\n% comment\ncmti10 default Times-Italic\ncmbx10 cmbx10 " .9 ExtendFont .2 SlantFont " <cmbx10.pfb\n', 'own.cfg': CFG, 'bad.cfg': 'nosuch 5\nz\nq\n"\nz "3"\n%',
       'data.txt': 'some data ' * 20}


def special_cases():
    for i, line in enumerate(SPECIALS.split('\n')):
        for flags in ('', '-V 4 -C 0x40 -z 0') if 'encrypt' not in line else ('', '-V 4', '-V 7', '-V 6', '-V 2.0'):
            yield 'special-%d %s' % (i, flags), {'doc.dvi': specials(*line.split('|')), **SAMPLES, **OWN}, flags.split() + ['doc.dvi'], ENV
        yield 'special-old-%d' % i, {'doc.dvi': specials(*line.split('|')), **SAMPLES, **OWN}, ['--dvipdfm', 'doc.dvi'], ENV


def three_pages():
    d = dvips.sample(pages=3)
    e = Dvi().page(5).down(30 * SP).font('cmr10').text('one').special('pdf:out 1 << /Title (A) >>').special('pdf:out 2 << /Title (B) >>').special('pdf:out 3 << /Title (C) >>').rule(5 * SP, 9 * SP).font('cmti10').text('two')
    e.special('pdf:dest (x) [@thispage /Fit]').special('pdf:bann << /Subtype /Link /Dest (x) >>').text('link').special('pdf:eann').special('pn 5').special('pa 0 0').special('pa 9 9').special('sh .5').special('fp').special('color push rgb 1 0 0')
    return d, e.page(6).down(30 * SP).font('cmbx10').text('three').special('color pop').page(7).down(9 * SP).font('cmr10').text('end').done()


def option_cases():
    a, b = three_pages()
    for o in OPTIONS.replace('\n', '|').split('|'):
        yield 'option %s' % o, {'doc.dvi': b, 'doc2.dvi': a, 'doc.1': SAMPLES['image.png'], **OWN}, o.split() + ([] if o in ('--help', '-') else ['doc.dvi']), ENV
    yield 'option no file', {}, [], ENV
    yield 'option missing file', {}, ['nosuch'], ENV
    yield 'option suffix', {'doc.dvi': b}, ['doc'], ENV
    yield 'option xdv', {'doc.xdv': b}, ['doc'], ENV
    yield 'option dots', {'a.b.dvi': b}, ['a.b'], ENV
    yield 'option directory', {'x/doc.dvi': b}, ['x/doc'], ENV
    yield 'option no directory', {'doc.dvi': b}, ['-o', 'no/out.pdf', 'doc'], ENV


# ---- Fonts ----

def with_rights(b, rights):
    """An OpenType font that allows only this kind of embedding."""
    for k in range(int.from_bytes(b[4:6], 'big')):
        if b[12 + 16 * k:16 + 16 * k] == b'OS/2':
            at = int.from_bytes(b[20 + 16 * k:24 + 16 * k], 'big') + 8
            return b[:at] + u(rights, 2) + b[at + 2:]


def font_cases():
    dist = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/')
    fonts = {'otf': dist + 'opentype/public/lm/lmroman10-regular.otf', 'heros': dist + 'opentype/public/tex-gyre/texgyreheros-bold.otf', 'arial': SYSTEM + 'Supplemental/Arial.ttf',
             'songti': SYSTEM + 'Supplemental/Songti.ttc', 'pfb': dist + 'type1/public/amsfonts/cm/cmr10.pfb', 'haranoaji': dist + 'opentype/public/haranoaji/HaranoAjiMincho-Regular.otf',
             'dejavu': dist + 'truetype/public/dejavu/DejaVuSans.ttf'}
    for n, p in fonts.items():
        if not os.path.exists(p):
            continue
        for what, flags, more in (('plain', 0, b''), ('vertical', 0x100, b''), ('color', 0x200, bytes((255, 0, 0, 128))), ('extend', 0x1000, u(0x18000, 4)), ('slant', 0x2000, u(0x4000, 4)), ('bold', 0x4000, u(0x8000, 4)), ('all', 0x7300, bytes(range(16)))):
            if n == 'songti' and flags & 0x100:
                continue  # the release writes numbers it never set
            for args in ('', '-V 4 -vv', '-C 0x44'):
                yield 'font-%s-%s %s' % (n, what, args), {'doc.xdv': glyphs(p, 0, flags=flags, more=more)}, args.split() + ['doc.xdv'], ENV
        if n == 'songti':
            for i in (1, 3, 20):
                yield 'font-%s-index%d' % (n, i), {'doc.xdv': glyphs(p, 1, index=i)}, ['doc.xdv'], ENV
    for n in ('arial', 'otf'):
        f = 'f.' + os.path.splitext(fonts[n])[1][1:]
        for rights in (0, 2, 4, 8, 0x100, 0x200):
            for args in ('', '-vv', '-E', '-E -vv'):
                yield 'rights-%s-%d %s' % (n, rights, args), {'doc.xdv': glyphs('./' + f, 0), f: with_rights(read(fonts[n]), rights)}, args.split() + ['doc.xdv'], ENV
    # one glyph alone, some of which have a text only as a ligature
    for n, some in (('fontawesome5/FontAwesome5Brands-Regular-400.otf', range(90, 106)), ('lm/lmroman10-regular.otf', range(560, 580))):
        for g in some:
            d = Dvi(kind=7).page().down(30 * SP)
            define = native_font(dist + 'opentype/public/' + n)
            d.raw(define + b'\xac' + show_glyphs([g]))
            d.fonts['native'] = 1, define
            yield 'alone-%s-%d' % (n[:2], g), {'doc.xdv': d.done()}, ['doc.xdv'], ENV
    yield 'font-missing', {'doc.xdv': glyphs('/nosuch.otf')}, ['doc.xdv'], ENV
    names = [n for n, _ in dvips.map_fonts()]
    for i, (n, chars) in enumerate(dvips.map_fonts()):
        d = Dvi().page().down(30 * SP).font(n, 10 * SP)
        for c in chars[:120:1 if i % 3 else 9]:
            d.text(bytes((c,)))
        yield 'type1-%s' % n, {'doc.dvi': d.done()}, ['-vv'] if i % 4 == 0 else ['-V', '4'] if i % 4 == 1 else [], ENV
    for path, data in virtual_dvis():
        yield 'vf-%s' % path, {'doc.dvi': data}, [], ENV


def virtual_dvis():
    for name, chars in dvips.virtual_fonts(60):
        d = Dvi().page().down(30 * SP).font(name, 10 * SP)
        for c in chars[:60]:
            d.text(bytes((c,)))
        yield name, d.done()


def map_cases():
    """Ways to say in a font map where a font is."""
    text = dvips.sample('Some words, fi fl 012')
    lines = r"""cmr10 default cmr12|cmr10 8r Times-Roman|cmr10 8r utmr8a|cmr10 default Helvetica|cmr10 none cmr12 -s .2|cmr10 none cmr12 -e 1.5 -b 2|cmr10 default cmr12 -r|cmr10 default !cmr12|cmr10 default cmr12 -i 1
cmr10 UniKS-UTF16-H HYSMyeongJo-Medium|cmr10 H Ryumin-Light|cmr10 UniJIS-UTF16-H HaranoAjiMincho-Regular.otf|cmr10 Identity-H HaranoAjiMincho-Regular.otf|cmr10 Identity-H HaranoAjiMincho-Regular.otf/AJ1|cmr10 Identity-V DejaVuSans.ttf|cmr10 unicode DejaVuSans.ttf -l frac|cmr10 unicode HaranoAjiMincho-Regular.otf -w 1
cmr10 unicode lmroman10-regular.otf|cmr10 unicode :0:Songti.ttc|cmr10 8r DejaVuSans.ttf|cmr10 default DejaVuSans.ttf|cmr10 T1-WGL4 DejaVuSans.ttf|cmr10 8r lmroman10-regular.otf|cmr10 cork-lmr lmroman10-regular.otf|cmr10 default lmroman10-regular.otf|cmr10 nosuch cmr12|cmr10 default nosuch
cmr10 cmr12|cmr10|cmr10 H Ryumin-Light,Bold|cmr10 H Ryumin-Light,Italic -v 50|cmr10 default cmr12 -u nosuch|cmr10 default cmr12 -p 0xA0|cmr10 unicode DejaVuSans.ttf -p 1|cmr10 " .2 SlantFont " <cmr12.pfb|cmr10 CMR12 " 1.2 ExtendFont T1Encoding ReEncodeFont " <cork-lmr.enc <cmr12.pfb|cmr10 CMR10 <<cmr10.pfb
cmr10 H :0:msgothic.ttc|cmr10 90ms-RKSJ-H GothicBBB-Medium|cmr10 GBK-EUC-H STSong-Light|cmr10 UniCNS-UTF16-H MSung-Light|cmr10 UniJIS2004-UTF16-H HaranoAjiGothic-Bold.otf|cmr10 ./own.enc cmr12|cmr10 own.enc cmr12|cmr10 bad.enc cmr12|cmr10 UniJIS-UCS2-H !HiraMinPro-W3|cmr10 EUC-H !Osaka -v 5"""
    own = {'own.enc': '/Own [' + ' '.join('/a%d' % i if i % 2 else '/%c' % (65 + i % 26) for i in range(256)) + '] def\n', 'bad.enc': '/Bad [ /a /b '}
    for l in lines.replace('\n', '|').split('|'):
        for flags in ([], ['-V', '4', '-vv']):
            yield 'map %s %s' % (l, ' '.join(flags)), {'doc.dvi': text, 'a.map': l + '\n', **own}, flags + ['-f', 'a.map', 'doc.dvi'], ENV


# ---- extractbb ----

def measure_cases():
    """The names `extractbb` and `ebb` of TeX Live are Lua scripts; the program itself takes them as options."""
    t = os.path.join(UP, 'tests')
    files = {n: read(os.path.join(t, n)) for n in ('image.pdf', 'image.png', 'image.jpeg') if os.path.exists(os.path.join(t, n))}
    files.update(SAMPLES)
    seen = {}
    for name, fs, args, env in image_cases():
        for n, b in fs.items():
            if not n.endswith(('.dvi', '.map')) and b is not None and b not in seen:
                seen[b] = n
    for k, (b, n) in enumerate(list(seen.items())):
        base = os.path.basename(n)
        yield 'xbb-%d-%s' % (k, base), {base: b}, ['--xbb', base] if k % 3 else ['--ebb', '-v', base], ENV
    for flags in ('', '-O', '-m -O', '-x -O', '-v', '-vv -O', '-q', '-b', '-O -B cropbox', '-O -B MediaBox', '-O -B artbox', '-O -B trimbox', '-O -B bleedbox', '-B x', '-B', '-O -p 1', '-O -p 2', '-O -p 0', '-O -p -1', '-O -p 99', '-O -p x', '-p', '-Z', '--help', '-h', '--version', '--nosuch', '--he', '--help=1', '-O nosuch.pdf', '-O a.txt'):
        for me in ('--xbb', '--ebb', '--extractbb'):
            for n in sorted(files):
                yield 'xbb %s %s %s' % (me, flags, n), {**files, 'a.txt': 'hello'}, [me] + flags.split() + [n], ENV
    for me in ('--xbb', '--ebb'):
        yield 'xbb none ' + me, files, [me], ENV
        yield 'xbb all ' + me, files, [me] + sorted(files), ENV
    b = next(iter(files.values()))
    for n in ('x.JPG', 'x', '.png', 'dir/x.png', 'a.Pdf', 'x.png.pdf', 'x y.bmp'):
        yield 'xbb name ' + n, {n: b}, ['--xbb', n], ENV


# ---- Upstream's tests, and broken files ----

def upstream_cases():
    t = os.path.join(UP, 'tests')
    files = {n: read(os.path.join(t, n)) for n in sorted(os.listdir(t))}
    files.update({n.replace('_full.vf', '.vf'): b for n, b in files.items() if n.endswith('_full.vf')})
    for n in [n for n in files if n.endswith(('.dvi', '.xdv'))]:
        for flags in ('-v -z0', '-vv --pdfm-str-utf8 -f upjf.map', '-f upjf-hara.map -f lm.map', '-f upjf-noto.map -V 4', '--dvipdfm'):
            yield 'upstream %s %s' % (n, flags), files, flags.split() + ['-o', 'out.pdf', n], {**ENV, 'TEXINPUTS': '.:', 'TEXFONTMAPS': '.:'}


def broken_cases():
    good = {n: d for n, _, d in documents()}
    some = {'text': three_pages()[1], 'images': specials('pdf:image (image.pdf)', 'pdf:ann width 5bp << /Subtype /Link >>'), 'xelatex': good['xelatex-latin'], 'platex': good['platex-yoko'], 'hyper': good['latex-hyper']}
    for n, data in some.items():
        for i, d in enumerate(damaged(data, 11, 60)):
            files = {'doc.dvi': d, **SAMPLES}
            if alive(files, ['doc.dvi']):
                yield 'broken-%s-%d' % (n, i), files, ['doc.dvi'], ENV
    for n in (0, 1, 14, 15, 40, 99):
        yield 'broken-short-%d' % n, {'doc.dvi': some['text'][:n]}, ['doc.dvi'], ENV


def cases():
    for name, file, data in documents():
        eps = CONVERT if name in ('dvips-latex-graphics', 'dvips-latex-psfrag') else []
        # what -vv says of a converted file has the name of the directory in it
        for flags in ('', '-v' if eps else '-vv', '-q -z 1 -d 5', '-V 4 -C 0x7a', '--dvipdfm -r 300 -c'):
            yield 'doc-%s %s' % (name, flags), {file: data, 'conv.pdf': SAMPLES['image.pdf'], **dvips.FILES}, flags.split() + eps + [file], ENV
    yield from image_cases()
    yield from pdf_cases()
    yield from special_cases()
    yield from option_cases()
    yield from font_cases()
    yield from map_cases()
    yield from upstream_cases()
    yield from broken_cases()
    yield from measure_cases()
