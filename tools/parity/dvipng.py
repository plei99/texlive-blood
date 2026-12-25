"""dvipng: documents from TeX and LaTeX, DVI files written here for each special and odd command, bitmap,
outline and virtual fonts, every option, PNG and GIF pictures, PostScript through a stand-in for Ghostscript,
upstream's own test file, and broken files.

DVIPS_FONTS=1 in the environment tries every font of the font map instead of one in forty."""
import os, random, re, struct, subprocess, sys, zlib
from fonts import damaged, read
from run import ROOT
from dvips import (DIST, EPOCH, EPS, FILES, GLYPHS, SP, SRC, Dvi, documents, font_page, map_fonts, pk, sample, specials, tfm_chars, u, virtual_fonts)

# ---- Ghostscript ----

# The programs run `gs`, which this computer lacks. (The reference then dies of a broken pipe now and then.)
# This one draws a pattern that depends on all it is told and reads; code with FAIL in it draws nothing.
GS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned crc_of(unsigned char *p, long n) {
    unsigned c = ~0u;
    while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = c & 1 ? c >> 1 ^ 0xEDB88320u : c >> 1; }
    return ~c;
}
static void word(unsigned char *p, unsigned v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static void chunk(const char *kind, unsigned char *data, long n) {
    unsigned char *b = malloc(n + 12);
    word(b, n); memcpy(b + 4, kind, 4); memcpy(b + 8, data, n); word(b + 8 + n, crc_of(b + 4, n + 4));
    fwrite(b, 1, n + 12, stdout); free(b);
}
int main(int argc, char **argv) {
    static unsigned char in[1 << 24];
    long n = fread(in, 1, sizeof in - 1, stdin), pw = 612, ph = 792;
    unsigned h = 2166136261u;
    int rx = 72, ry = 72, alpha = 0;
    for (int i = 1; i < argc; i++) {
        for (char *a = argv[i]; *a; a++) h = (h ^ *a) * 16777619u;
        if (!strncmp(argv[i], "-r", 2)) sscanf(argv[i], "-r%dx%d", &rx, &ry);
        if (strstr(argv[i], "pngalpha")) alpha = 1;
    }
    for (long i = 0; i < n; i++) h = (h ^ in[i]) * 16777619u;
    for (long i = 0; i + 12 < n; i++) {
        if (!memcmp(in + i, "/PageSize[", 10)) sscanf((char *)in + i, "/PageSize[%ld %ld]", &pw, &ph);
        if (!memcmp(in + i, "FAIL", 4)) return 1;
    }
    long w = pw * rx / 72, l = ph * ry / 72, k = alpha ? 4 : 3;
    if (w < 1 || l < 1 || w > 5000 || l > 5000) return 1;
    long size = l * (w * k + 1), parts = (size + 65534) / 65535, at = 0;
    unsigned char *raw = malloc(size), *z = malloc(size + parts * 5 + 6), *p = raw;
    for (long y = 0; y < l; y++) {
        *p++ = 0;
        for (long x = 0; x < w; x++) {
            unsigned v = (x / 7 * 31 + y / 5 * 17 + (h & 1023)) * 2654435761u;
            for (long c = 0; c < k; c++) *p++ = c < 3 ? v >> 8 * c : (v >> 24) % 3 * 127;
        }
    }
    unsigned a = 1, b = 0;
    for (long i = 0; i < size; i++) { a = (a + raw[i]) % 65521; b = (b + a) % 65521; }
    z[at++] = 0x78; z[at++] = 1;
    for (long i = 0; i < parts; i++) {
        long m = size - i * 65535 < 65535 ? size - i * 65535 : 65535;
        z[at++] = i == parts - 1; z[at++] = m; z[at++] = m >> 8; z[at++] = ~m; z[at++] = ~m >> 8;
        memcpy(z + at, raw + i * 65535, m); at += m;
    }
    word(z + at, b << 16 | a); at += 4;
    unsigned char head[13] = {0};
    word(head, w); word(head + 4, l); head[8] = 8; head[9] = alpha ? 6 : 2;
    fwrite("\x89PNG\r\n\x1a\n", 1, 8, stdout);
    chunk("IHDR", head, 13); chunk("IDAT", z, at); chunk("IEND", head, 0);
    return 0;
}
'''


class WithGhostscript:
    """Stands in for run.py's `subprocess`: puts the program above on the path, and types what TYPED in the environment holds."""
    TimeoutExpired, DEVNULL = subprocess.TimeoutExpired, subprocess.DEVNULL

    def __init__(self):
        self.dir = os.path.join(ROOT, 'build/parity/dvipng')
        program, source = os.path.join(self.dir, 'gs'), os.path.join(self.dir, 'gs.c')
        if not os.path.exists(source) or read(source) != GS.encode():
            os.makedirs(self.dir, exist_ok=True)
            with open(source, 'w') as f:
                f.write(GS)
            subprocess.run(['cc', '-O2', '-o', program, source], check=True)
        # What makes missing fonts: it copies NAME.source.
        for maker, kind in ('mktexpk', 'pk'), ('mktextfm', 'tfm'), ('mktexmf', 'mf'):
            script = os.path.join(self.dir, maker)
            if not os.path.exists(script):
                with open(script, 'w') as f:
                    f.write('#!/bin/sh\necho "$0 $* $MAKETEX_MODE $KPATHSEA_DPI" | sed "s,.*/,," >&2\nfor f; do :; done\n[ -f "$f.source" ] && cp "$f.source" "made.%s" && echo "$PWD/made.%s"\n' % (kind, kind))
                os.chmod(script, 0o755)

    def run(self, args, env, **k):
        if 'TYPED' in env:
            k.pop('stdin', None)
            k['input'] = env['TYPED'].encode()
        if 'RUN_AS' in env:
            # kpathsea looks for the program itself, so there has to be one of that name
            link = os.path.join(self.dir, os.path.basename(os.path.dirname(k['executable'])), env['RUN_AS'])
            if not os.path.islink(link):
                os.makedirs(os.path.dirname(link), exist_ok=True)
                try:
                    os.symlink(k['executable'], link)
                except FileExistsError:
                    pass
            args = [link] + args[1:]
        return subprocess.run(args, env={**env, 'PATH': env['PATH'] + ':' + self.dir}, **k)


for name in ('__main__', 'run'):
    if hasattr(sys.modules.get(name), 'BINS'):
        sys.modules[name].subprocess = WithGhostscript()


def mask(b):
    b = re.sub(rb'/[^ ]*/build/parity/dvipng/(ref|new)/', b'', b)
    return re.sub(rb'  (?:COMPILED WITH FREETYPE|USING LIBFT) [^\n]*\n', b'', b)


def png(wide, high, kind, bits=8, palette=b'', clear=b'', seed=1, extra=b'', filters=5, lace=0):
    """A PNG picture of noise and slopes; `kind` is the colour type."""
    r = random.Random(seed)
    parts = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind] * bits
    raw = bytearray()
    passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)] if lace else [(0, 0, 1, 1)]
    for x0, y0, dx, dy in passes:
        w, h = (wide - x0 + dx - 1) // dx, (high - y0 + dy - 1) // dy
        for y in range(h if w > 0 else 0):
            raw.append(r.randrange(filters))
            raw += bytes(r.choice((0, 1, 2, 255, r.randrange(256), (y * 9 + x) & 255)) for x in range((w * parts + 7) // 8))
    def chunk(k, d):
        return struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', wide, high, bits, kind, 0, 0, lace)) + extra + (chunk(b'PLTE', palette) if palette else b'')
            + (chunk(b'tRNS', clear) if clear else b'') + chunk(b'IDAT', zlib.compress(bytes(raw))) + chunk(b'IEND', b''))


def gif(wide, high, bits, clear=None, lace=0, seed=1, head=b'GIF89a', local=False):
    """A GIF picture without compression: a clear code before the table can grow."""
    r = random.Random(seed)
    table = bytes(r.randrange(256) for _ in range(3 << bits))
    size, codes = max(bits, 2), []
    for i in range(wide * high):
        if i % ((1 << size) - 2) == 0:
            codes.append(1 << size)
        codes.append(r.randrange(1 << bits))
    codes.append((1 << size) + 1)
    n = at = 0
    for c in codes:
        n |= c << at
        at += size + 1
    data = n.to_bytes((at + 7) // 8, 'little')
    b = head + struct.pack('<HHBBB', wide, high, (0 if local else 0x80) | bits - 1, 0, 0) + (b'' if local else table)
    if clear is not None:
        b += b'\x21\xf9\x04' + struct.pack('<BHB', 1, 0, clear) + b'\0'
    b += b'\x21\xfe\x03abc\0,' + struct.pack('<HHHHB', 0, 0, wide, high, (0x80 | bits - 1 if local else 0) | lace << 6) + (table if local else b'') + bytes([size])
    for i in range(0, len(data), 255):
        b += bytes([len(data[i:i + 255])]) + data[i:i + 255]
    return b + b'\0;'


PALETTE = bytes(i * 37 & 255 for i in range(48))


def pictures():
    p = {'gray%d.png' % b: png(37, 21, 0, b) for b in (1, 2, 4, 8, 16)}
    p.update({'pal%d.png' % b: png(33, 20, 3, b, PALETTE[:3 << b] if b < 8 else bytes(i * 7 & 255 for i in range(768))) for b in (1, 2, 4, 8)})
    p.update({'rgb.png': png(40, 30, 2), 'rgb16.png': png(20, 30, 2, 16), 'graya.png': png(40, 30, 4), 'rgba.png': png(40, 30, 6), 'rgba16.png': png(20, 30, 6, 16),
              'palclear.png': png(33, 20, 3, 4, PALETTE, bytes((0, 255, 128, 3))), 'rgbclear.png': png(33, 20, 2, clear=bytes(6)), 'grayclear.png': png(33, 20, 0, clear=b'\0\1'),
              'gray1clear.png': png(33, 20, 0, 1, clear=b'\0\0'), 'lace.png': png(37, 21, 2, lace=1), 'lacepal.png': png(37, 21, 3, 4, PALETTE, lace=1), 'big.png': png(200, 100, 2, filters=1),
              'one.png': png(1, 1, 0), 'one.gif': gif(1, 1, 1), 'two.gif': gif(40, 30, 1), 'pal.gif': gif(40, 30, 4), 'clear.gif': gif(40, 30, 4, clear=3), 'lace.gif': gif(40, 30, 6, lace=1),
              'full.gif': gif(60, 30, 8), 'old.gif': gif(40, 30, 4, head=b'GIF87a'), 'local.gif': gif(40, 30, 4, local=True), 'fake.png': b'not a picture', 'empty.png': b'',
              'photo.jpg': b'\xff\xd8\xff\xe0\0\x10JFIF\0' + bytes(60), 'fail.eps': EPS['needs.eps'].replace('showpage', 'FAIL showpage'), 'data.xyz': b'hello'})
    return p


COLORS = ['Black', 'White', 'Red', 'red', 'JungleGreen', 'Aquamarine3', 'nosuch', '', 'gray .5', 'gray 0', 'gray 1', 'gray 1.5', 'gray -.5', 'gray', 'gray x', 'gray .5 .4', 'Gray 15', 'Gray 7', 'Gray 20',
          'rgb 1 0 0', 'rgb .1 .2 .3', 'rgb 1 2 3', 'rgb 1 0', 'rgb 1,0,0', 'rgb  .5   .25  .125 ', 'rgb', 'RGB 255 128 0', 'RGB 1 2 3', 'RGB 300 0 0', 'HTML ff8000', 'HTML FF8', 'HTML xyzzyx', 'HTML', 'cmyk 0 1 1 0',
          'cmyk .1 .2 .3 .4', 'cmyk 1 1 1 1', 'cmyk 0 1', 'cmy 1 0 0', 'cmy .1 .2 .3', 'hsb 0 1 1', 'hsb .5 .5 .5', 'hsb 1 1 1', 'hsb .9 .3 .7', 'hsb 2 1 1', 'HSB 120 240 240', 'HSB 40 100 200', 'lab 1 2 3', 'Transparent',
          'transparent', 'rgb 1e-1 .5 1.0', 'BLACK', 'rgb 0.0039 0.0059 0.998', 'cmyk 0.5 0 0 .5', 'Apricot', 'aliceblue', 'AliceBlue', 'green', 'darkgray', 'olive', 'MidnightBlue', 'wave 500', 'wave 700.5']

OPTIONS = """-D 100;-D100;-D 72;-D 600;-D 1200;-D 101.7;-D 0;-D -5;-D x;-D;-x 2000;-x 500;-y 2000;-y500;-x 0;-O 1in,1in;-O -1in,-2cm;-O 10pt,20;-O 1;-O x,y;-O 0.5in,1truein;-O 2cc,3dd;-O 5mm,6bp;-O 3pc,99sp;-T 5in,4in;-T 5cm;
-T bbox;-T tight;-T x;-T 0,0;-T -1in,1in;-T 3in,3xx;-T;-t a4;-t letter;-t landscape;-t x;-l 2;-l 0;-l =2;-l -1;-l x;-p 2;-p 9;-p =2;-p 2 -l 2;-p 3 -l 1;-pp 1;-pp 1,3;-pp 2-3;-pp 3-2;-pp 1,2,2;-pp 1:2;-pp 9;-pp x;-pp 1-;
-pp -2;-pp;-pp 1,,2;-n 1;-n 2;-n 0;-n -1;-n x;-r;-r0;-r1;-r -p 2;-r -n 1;-o x.png;-o x%d.png;-o x%03d.png;-o %d;-o a/x.png;-o /nosuch/x.png;-o x%s.png;-o x%%.png;-o x%5d-%d.png;-o x%.png;-o;-o x.gif --gif;-ox%d.png;
-q;-q0;-q1;-q -q;-v;-v0;-v -q;-q -v;-v1;-V;-Q 1;-Q 2;-Q 3;-Q 4;-Q 8;-Q 10;-Q 20;-Q 0;-Q -3;-Q x;-Q;--freetype0;--freetype;--freetype1 -Q 6;--freetype0 -Q 2 -D 300;-z 0;-z 1;-z 2;-z 3;-z 4;-z 5;-z 6;-z 7;-z 8;-z 9;-z 10;-z -1;-z x;
--gif;--png;-gif;--gif --png;--gif -z 5;--picky;--picky0;-picky;--strict;-strict;--nogs;--nogs0;--nogssafer;--norawps;--norawps0;--palette;--palette0;--truecolor;--truecolor0;--truecolor --palette;--palette --truecolor;
--gif --truecolor;--width;--height;--depth;--width --height --depth;--width0;-width;--depth -T tight;--width -T bbox -q;--depth -q --picky;--dvinum;--dvinum0;--dvinum -o x%d.png;--dvinum -p 2;--gamma 1;--gamma 2.2;--gamma 0.5;
--gamma 0;--gamma -1;--gamma x;--gamma;--gamma 1.7 -bg rgb#.2#.4#.6;-bd 1;-bd 0;-bd 10;-bd -4;-bd Red;-bd rgb#1#0#0 -bg Transparent;-bd 5 -bg Transparent -T tight;-bd 5 -bg Red -T tight;-bd 5 -bg Transparent --gif;-bd x;-bd;
-bg Transparent;-bg Transparent --gif;-bg Transparent --truecolor;-bg Transparent -T tight -Q 8;-bg Transparent --palette;-bg Red -fg Blue;-fg White -bg Black;-bg nosuch;-fg nosuch;-bg;-fg;-bg Red --gif -fg Yellow;--follow0;--follow;
-mode ljfour;-mode x;-M;-M0;-M1;-M -mode ljfour;-P x;-Pcmz;-Ppdf;--version;-version;--help;-h;-?;--nosuch;-nosuch;-e 3;-e;-X 300;-Y 300;-c;-C;-a;-d;-A;-B;-E;-F;-f;-g;-G;-H;-i;-I;-j;-k;-K;-L;-m;-N;-R;-s;-S;-u;-U;-w;-W;-x;-y;
-Z;-z;-D 300 -T tight -bd 2;-T 1in,1in -O -1in,-1in;-D 50;-D 10;-D 30 -Q 9;-D 2400 -T 1in,1in;-T tight --gif;-T bbox -O 3cm,1cm;-l 2 --picky;doc.dvi;nosuch;./doc;doc doc;doc other;doc.xyz;a;a/doc;=doc;-D 200 doc -q""".replace('\n', '').split(';')

SPECIALS = ['', ' ', 'silly', 'color', 'color ', 'color  push Red', 'color push', 'color pop', 'color popx', 'background', 'background ', 'background Red', 'background gray .8', 'color Red', 'colour Red',
            'papersize=5in,7in', 'papersize=x', 'papersize', 'landscape', 'header=x.pro', 'header=color.pro', 'header=nosuch.pro', 'header=', '! /x 1 def', '!', '"', '" 0 0 moveto', 'ps: x', 'ps:: y', 'ps:', 'ps::', 'ps', 'PS: x', 'ps:FAIL',
            '" FAIL', 'ps::[begin] a', 'ps::[end] b', 'ps:: plotfile nosuch.eps', 'ps: plotfile fig.eps', 'ps::[nobreak] x', 'src:12file.tex', 'src: 9 a b', 'src:', 'em:graph x.pcx', 'em:lineto', 'html:<a href="x">', 'html:</a>',
            'pdf: dest', 'tpic', 'pn 5', 'pa 10 10', 'fp', 'dvisvgm:raw x', 'x:y', 'a b\nc', 'a\\b', '\xe9\xff', '%', '%d%s', '{', '}', '  color push Red', '!/preview@version(11.91)def', '!/preview@tightpage true def',
            '!userdict begin/bop-hook{a 7{currentfile token not{stop}if 65781.76 div preview-bop-level}}def end', '!userdict begin /bop-hook{x}def end', '!userdict', 'ps::-32891 -32891 32891 32891', 'ps::1 2 3 4 5 6 7',
            'PSfile=fig.eps', 'PSfile="fig.eps"', 'psfile=fig.eps', 'PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rwi=300', 'PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rhi=400', 'PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rwi=300 rhi=400',
            'PSfile=fig.eps llx=0 lly=0 urx=30 ury=20', 'PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 clip', 'PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rwi=300 clip', 'PSfile=fig.eps llx=1.5 lly=-2.5 urx=30.25 ury=20.75 rwi=333',
            'PSfile=fig.eps hscale=50', 'PSfile=fig.eps angle=90', 'PSfile=fig.eps urx=x', 'PSfile=fig.eps llx= 5', 'PSfile=nosuch.eps', 'PSfile=', 'PSfile="', 'PSfile="a b.eps" llx=1', 'PSfile=fail.eps urx=9 ury=9', 'PSfile="`cat fig.eps" urx=9 ury=9',
            'PSfile=fig.eps llx=30 lly=20 urx=0 ury=0', 'PSfile=fig.eps llx=0 lly=0 urx=0 ury=0']

SEQUENCES = {
    'colors': ['color push Red', 'color push rgb 0 1 0', 'color Blue', 'color pop', 'color pop', 'color pop', 'PAGE', 'background Yellow', 'color push Blue', 'PAGE', 'background gray .5', 'PAGE'],
    'deep': ['color push gray .%d' % (i % 10) for i in range(70)],
    'tight': ['!/preview@version(11.91)def', '!/preview@tightpage true def', '!userdict begin/bop-hook{7{currentfile token not{stop}if 65781.76 div}repeat}def end', 'PAGE', 'ps::-32891 -32891 32891 32891 455111 0 1000000', 'PAGE',
              'ps::0 0 0 0 3000000 100000 4000000'],
    'version': ['!/preview@version(1.0)def', 'PAGE', 'ps::1 2 3 4 5 6 7'],
    'raw': ['! /a 1 def', 'ps: gsave', '" 1 setgray', 'PAGE', 'ps::[begin] x', 'ps:: mid', 'ps::[end] y', 'PAGE', 'ps: SDict begin H.S end', 'ps:SDict begin 12 H.A end', 'PAGE', 'header=one.pro', 'ps: one', 'PAGE', 'ps: FAIL'],
    'raw-alone': ['! /a 1 def', 'ps: gsave', 'ps: x', 'ps: grestore', 'PAGE', '" 0 0 moveto 30 30 lineto stroke'],
    'links': ['ps:SDict begin [/Title(x)/DOCINFO pdfmark end', 'ps:SDict begin [ /View [/XYZ H.V] /Dest (page.1) cvn /DEST pdfmark end', 'ps:SDict begin /product where{pop}if end'],
    'headers': ['header=one.pro', 'header=two.pro', '! /pgfH {x} def', 'header=color.xcp', 'color push mine', 'ps:: pgfo', 'ps:: x', 'ps:: pgfc', 'header=nosuch.pro'],
    'files': ['PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rwi=300', 'PSfile=rgb.png llx=0 lly=0 urx=40 ury=30 rwi=400', 'PAGE', 'color push Red', 'PSfile=pal.gif llx=0 lly=0 urx=40 ury=30 rwi=400', 'PSfile=nosuch.png llx=0', 'PAGE'],
}

FEW = ([], ['-T', 'tight', '--gif'], ['-T', 'tight', '--palette', '-bg', 'Transparent'], ['--truecolor', '-bg', 'Transparent', '-D', '200'], ['--picky', '-v'], ['--strict'], ['--nogs', '--norawps', '-T', 'bbox'], ['-bg', 'rgb .9 1 .8', '-q'])


def cases():
    docs = dict(documents())
    for name, data in docs.items():
        for flags in ('', '-T tight', '-D 300 -T tight', '-T 6in,9in -bg Transparent', '-q -T bbox --gif -Q 5', '--truecolor -bd 3 -fg rgb#1#0#.5 --width --height --depth',
                      '--palette -T tight', '--picky --gamma 1.7', '--nogs -z 9'):
            yield 'doc-%s %s' % (name, flags), {'doc.dvi': data, **FILES}, [w.replace('#', ' ') for w in flags.split()] + ['doc'], EPOCH

    five = Dvi()
    for i, n in enumerate((1, 2, 2, -3, 5)):
        five.page(n, i).down((20 + 9 * i) * SP).font('cmr10').text('page %d' % i).rule(3 * SP, 9 * SP)
        five.special('ps: x')
    five = five.done()
    files = {'doc.dvi': five, 'other.dvi': docs['tex-counts'], 'doc.xyz': five, 'a': None, 'a/doc.dvi': five}
    for name in ('dvipng', 'dvigif'):
        for o in OPTIONS:
            args = [w.replace('#', ' ') for w in o.split(' ')]
            if not any(w.strip('./=').startswith(('doc', 'a')) or w == 'nosuch' for w in args):
                args = args + ['doc']
            yield 'option-%s %s' % (name, o), files, args, {**EPOCH, 'RUN_AS': name}
    yield 'option-none', files, [], EPOCH
    for typed in ('', 'doc\n', '-T tight\ndoc\n', '-p 2 -l 3 doc\n\n', '-D 300\n-T tight\n-bg Transparent doc', 'nosuch\ndoc\n', 'doc\n-T bbox doc\n-o y%d.png doc\n', '-x\n', '-bg "rgb 1 0 0" doc\n', "-bg 'Red' doc\n",
                  '-bg rgb\\ 1\\ 0\\ 0 doc\n', 'doc # x\n', '--gif doc\n--png doc\n', '-T\n', ' \t \ndoc \n'):
        yield 'typed ' + repr(typed), files, ['-'], {**EPOCH, 'TYPED': typed}
        yield 'typed-later ' + repr(typed), files, ['-q', '-T', 'tight', '-'], {**EPOCH, 'TYPED': typed}

    pics = {**FILES, **EPS, **pictures(), 'color.xcp': '\\definecolor{mine}{rgb}{.2,.4,.6}\n'}
    for c in COLORS:
        yield 'color-special ' + c, {'doc.dvi': specials('color push ' + c, 'color pop', 'color ' + c)}, ['-T', 'tight', 'doc'], EPOCH
        yield 'color-background ' + c, {'doc.dvi': specials('background ' + c)}, ['-T', 'tight', 'doc'], EPOCH
        yield 'color-fg ' + c, {'doc.dvi': sample()}, ['-T', 'tight', '-fg', c, 'doc'], EPOCH
        yield 'color-bg ' + c, {'doc.dvi': sample()}, ['-T', 'tight', '-bg', c, 'doc'], EPOCH
    for s in SPECIALS:
        for flags in FEW:
            yield 'special-%s %s' % (s[:60], ' '.join(flags)), {'doc.dvi': specials(s), **pics}, flags + ['doc'], EPOCH
    for name, s in SEQUENCES.items():
        for flags in FEW + (['-pp', '2'], ['-D', '1200', '-T', 'tight'], ['--depth', '--height', '-T', 'tight']):
            yield 'sequence-%s %s' % (name, ' '.join(flags)), {'doc.dvi': specials(*s), **pics}, flags + ['doc'], EPOCH
            yield 'sequence-bare-%s %s' % (name, ' '.join(flags)), {'doc.dvi': specials(*s, text=False), **pics}, flags + ['doc'], EPOCH
    for p in pictures():
        for flags in FEW:
            yield 'include-%s %s' % (p, ' '.join(flags)), {'doc.dvi': specials('PSfile=%s llx=0 lly=0 urx=40 ury=30 rwi=300' % p, 'PSfile=%s llx=0 lly=0 urx=40 ury=30' % p), **pics}, flags + ['doc'], EPOCH
    for seed, p in enumerate(('rgb.png', 'palclear.png', 'lace.png', 'pal.gif', 'lace.gif')):
        for i, b in enumerate(damaged(pictures()[p], seed, 40)):
            yield 'damaged-%s-%d' % (p, i), {'doc.dvi': specials('PSfile=x%s llx=0 lly=0 urx=40 ury=30 rwi=300' % p[-4:]), 'x' + p[-4:]: b}, ['doc'], EPOCH

    for name, chars in map_fonts():
        r = random.Random(name)
        some = sorted(r.sample(chars, min(len(chars), 12)))
        yield 'font-' + name, {'doc.dvi': font_page(name, some)}, ['-T', 'tight', 'doc'], EPOCH
        yield 'font-all-' + name, {'doc.dvi': font_page(name, chars, 24 * SP)}, ['-q', '-D', '200', 'doc'], EPOCH
    for name, chars in virtual_fonts(400 if os.environ.get('DVIPS_FONTS') else 40):
        yield 'virtual-' + name, {'doc.dvi': font_page(name, chars)}, ['-T', 'tight', 'doc'], EPOCH
    for name in ('cmr10', 'ptmr8r', 'pzdr'):
        yield 'font-missing-char-' + name, {'doc.dvi': font_page(name, [1, 65, 200, 255])}, ['doc'], EPOCH

    own = {'mine.600pk': pk(GLYPHS), 'mine.tfm': read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm'))}
    for flags in ([], ['-Q', '1'], ['-Q', '3'], ['-Q', '7'], ['-D', '300'], ['-D', '600'], ['--gif'], ['-bg', 'Transparent'], ['--truecolor', '--gamma', '1.5'], ['-v', '--freetype0']):
        yield 'pk-own ' + ' '.join(flags), {'doc.dvi': font_page('mine', [65, 66, 97, 98, 99, 65, 200]), **own}, flags + ['doc'], EPOCH
    # Names and areas of fonts that are long together
    for area, name in ((0, 254), (0, 255), (100, 155), (128, 128), (241, 96), (255, 255)):
        d = Dvi().page().raw(b'\xf3\x05' + bytes(4) + u(10 * SP, 4) * 2 + bytes([area, name]) + b'a' * area + b'cmr10' * 51 + b'\xb0A')
        yield 'font-long-%d-%d' % (area, name), {'doc.dvi': d.done()}, ['doc'], EPOCH
    # Fonts made when they are missing
    made = {'doc.dvi': font_page('mine', [65, 66, 97, 98]), 'mine.source': own['mine.600pk'], 'mine.tfm': own['mine.tfm']}
    for flags in ([], ['-M0'], ['-M1'], ['-M'], ['-D', '431', '--mfmode', 'ljfour', '--bdpi', '600'], ['-v']):
        for value in (None, '', '0', '1', 'x'):
            env = {k: v for k, v in EPOCH.items() if k != 'MKTEXPK'}
            if value is not None: env['MKTEXPK'] = value
            for name, files in ('made', made), ('not-made', {'doc.dvi': made['doc.dvi']}):
                yield '%s-%s %s' % (name, value, ' '.join(flags)), files, flags + ['doc'], env
    for i, b in enumerate(damaged(own['mine.600pk'], 5, 60)):
        yield 'pk-damaged-%d' % i, {'doc.dvi': font_page('mine', [65, 66, 97, 98]), **own, 'mine.600pk': b}, ['doc'], EPOCH
    ljfour = os.path.join(DIST, 'pk/ljfour/public/cm/dpi600')
    for p in sorted(os.listdir(ljfour)) if os.path.isdir(ljfour) else []:
        name = p[:-3]
        t = os.path.join(DIST, 'tfm/public/cm', name + '.tfm')
        if os.path.exists(t):
            for flags in (['--freetype0'], ['--freetype0', '-D', '600', '-Q', '1'], ['--freetype0', '-Q', '5', '-T', 'tight']):
                yield 'pk-%s %s' % (name, ' '.join(flags)), {'doc.dvi': font_page(name, tfm_chars(t))}, flags + ['doc'], EPOCH

    for name, k in {'mag': dict(mag=2000), 'mag0': dict(mag=0), 'mag707': dict(mag=707), 'kind3': dict(kind=3), 'kind5': dict(kind=5), 'comment': dict(comment=b'(\\)\n\xe9 long' * 9), 'units': dict(num=1, den=1000)}.items():
        for flags in ([], ['-v'], ['-T', 'tight', '-q'], ['-x', '3000']):
            yield 'dvi-%s %s' % (name, ' '.join(flags)), {'doc.dvi': sample(**k)}, flags + ['doc'], EPOCH
    odd = Dvi().page().font('cmr10')
    odd.raw(b'\x89' + u(5 * SP, 4) + u(5 * SP, 4) + b'\x85\x41\x8f\x02' + b'\x93\x90\x00\x01\x94\x99\x01\x02\x03\x9d\x05\x98\xa1\xa2\x7f\xa6\xa7\xff\xab')
    odd = odd.rule(-1, 5).rule(5 * SP, 0).rule(1, 1).push().push().pop().pop().text('xyz').done()
    deep = Dvi().page().font('cmr10').raw(b'\x8d' * 60 + b'A' + b'\x8e' * 60).done()
    deeper = Dvi().page().font('cmr10').raw(b'\x8d' * 400 + b'A' + b'\x8e' * 400).done()
    many = Dvi().page()
    for i in range(300):
        many.font('cmr10', (10 + i) * SP // 4).text('A')
    for name, data in {'commands': odd, 'deep': deep, 'deeper': deeper, 'pop-too-often': Dvi().page().pop().done(), 'no-pages': Dvi().done(), 'empty-pages': Dvi().page().page().page().done(), 'many-pages': sample(pages=40),
                       'many-fonts': many.done(), 'font-nosuch': sample(name='nosuchfont'), 'font-area': sample(name='somewhere/cmr10'), 'font-checksum': Dvi().page().font('cmr10', check=12345).text('A').done(),
                       'font-size0': sample(at=0), 'font-huge': sample(at=2000 * SP), 'font-tiny': sample(at=SP // 9), 'font-design': Dvi().page().font('cmr10', design=5 * SP).text('A').done(),
                       'far': Dvi().page().right(1 << 30).font('cmr10').text('A').down(1 << 30).text('B').done(), 'up': Dvi().page().down(-90 * SP).right(-90 * SP).font('cmr10').text('A').rule(9 * SP, 9 * SP).done(),
                       'rules': Dvi().page().down(50 * SP).rule(SP // 5, 100 * SP, True).rule(40 * SP, SP // 7, True).rule(1, 1, True).right(5 * SP).rule(3 * SP, 4 * SP).rule(-5, 9 * SP).done()}.items():
        for flags in ([], ['-T', 'tight'], ['-v', '-D', '200'], ['-T', 'bbox', '--gif']):
            yield 'dvi-%s %s' % (name, ' '.join(flags)), {'doc.dvi': data}, flags + ['doc'], EPOCH

    small = docs['latex-graphics']
    for i, b in enumerate(damaged(small, 1, 150)):
        yield 'damaged-graphics-%d' % i, {'doc.dvi': b, **FILES}, ['doc'], EPOCH
    for i, b in enumerate(damaged(specials(*SEQUENCES['colors'], *SEQUENCES['raw']), 3, 80)):
        yield 'damaged-specials-%d' % i, {'doc.dvi': b}, ['doc'], EPOCH
    for n in (0, 1, 14, 40, 100, len(small) // 2, len(small) - 10, len(small) - 200):
        yield 'cut-%d' % n, {'doc.dvi': small[:n], **FILES}, ['doc'], EPOCH
    for path, name, font, env in (('type1/public/amsfonts/cm/cmr10.pfb', 'cmr10.pfb', 'cmr10', 'T1FONTS'), ('vf/adobe/times/ptmr7t.vf', 'ptmr7t.vf', 'ptmr7t', 'VFFONTS'), ('tfm/public/cm/cmr10.tfm', 'cmr10.tfm', 'cmr10', 'TFMFONTS')):
        for i, b in enumerate(damaged(read(os.path.join(DIST, path)), 4, 80)):
            yield 'damaged-%s-%d' % (name, i), {'doc.dvi': sample(name=font), name: b}, ['doc'], {**EPOCH, env: '.:'}

    up = read(os.path.join(SRC, 'dvipng/dvipng-test.dvi'))
    for flags in (['-T', 'tight', '-strict'], ['--gif', '-T', 'tight', '-strict'], ['-T', 'bbox', '-D', '300']):
        yield 'upstream ' + ' '.join(flags), {'doc.dvi': up}, flags + ['doc'], EPOCH

    # OpenType (CFF) and TrueType (TTF/TTC) fonts: ps2pk.map, ttfonts.map, encodings, slant/extend, SFD subfonts
    cmr_tfm = own['mine.tfm']
    otf_map = (
        'myotf10 LM <lmroman10-regular.otf\n'
        'myotf8r LM " TeXBase1Encoding ReEncodeFont " <8r.enc <lmroman10-regular.otf\n'
        'myotfse Hero " .167 SlantFont 1.2 ExtendFont " <texgyreheros-bold.otf\n'
        'myttf10 MarVoSym <marvosym.ttf\n'
        'myttfcjk@UGB@ YinshuiHei <YinshuiHei-Regular.ttf\n'
    )
    ttf_map = (
        'ttm10 marvosym.ttf Slant=0.2 Extend=1.15\n'
        'ttcjk@UGB@ YinshuiHei-Regular.ttf Pid=3 Eid=1\n'
    )
    sf_env = {**EPOCH, 'TEXFONTMAPS': '.:', 'TFMFONTS': '.:'}
    sf_files = {'ps2pk.map': otf_map, 'ttfonts.map': ttf_map}
    for fname, chars, flist in (
        ('myotf10', list(range(65, 91)) + list(range(97, 110)), (['-T', 'tight'], ['-D', '200', '-T', 'tight'], ['-D', '300', '-Q', '5'], ['--gif', '-bg', 'Transparent'])),
        ('myotf8r', [33, 40, 65, 66, 97, 98, 130, 140, 160, 200], (['-T', 'tight'], ['-D', '200', '-T', 'tight'])),
        ('myotfse', list(range(65, 80)) + list(range(97, 110)), (['-T', 'tight'], ['-D', '200', '-Q', '4'])),
        ('myttf10', [33, 35, 65, 66, 67, 70, 75, 80, 97, 98], (['-T', 'tight'], ['-D', '200', '-T', 'tight'], ['-D', '300', '-Q', '1'], ['--truecolor', '-bg', 'Transparent'])),
        ('myttfcjk10', list(range(0, 16)), (['-T', 'tight'], ['-D', '200', '-T', 'tight'])),
        ('ttm10', [33, 35, 65, 66, 67, 70, 75, 80, 97, 98], (['-T', 'tight'], ['-D', '200', '-T', 'tight'])),
        ('ttcjk10', list(range(0, 16)), (['-T', 'tight'], ['-D', '200', '-T', 'tight'])),
    ):
        f_in = {**sf_files, fname + '.tfm': cmr_tfm, 'doc.dvi': font_page(fname, chars)}
        for flags in flist:
            yield 'sfnt-%s %s' % (fname, ' '.join(flags)), f_in, flags + ['doc'], sf_env
    songti = '/System/Library/Fonts/Supplemental/Songti.ttc'
    if os.path.exists(songti):
        ttc_env = {**sf_env, 'TTFONTS': '.:/System/Library/Fonts/Supplemental:'}
        ttc_files = {
            'ps2pk.map': 'myttc@UGB@ Songti <<Songti.ttc\n',
            'ttfonts.map': 'ttsong@UGB@ Songti.ttc Fontindex=1\n',
            'myttc10.tfm': cmr_tfm, 'ttsong10.tfm': cmr_tfm,
        }
        for fname in ('myttc10', 'ttsong10'):
            for flags in (['-T', 'tight'], ['-D', '200', '-T', 'tight']):
                yield 'sfnt-%s %s' % (fname, ' '.join(flags)), {**ttc_files, 'doc.dvi': font_page(fname, list(range(0, 12)))}, flags + ['doc'], ttc_env

    # Debug output (-d N) across all 9 DEBUG_PRINT bits (1..256)
    dbg_dvi = Dvi().page().down(30 * SP).font('cmr10').text('Hello').font('ptmr7t').text('World').font('mine').text('AB')
    dbg_dvi.special('color push Red').text('R').special('color pop')
    dbg_dvi.special('PSfile=fig.eps llx=0 lly=0 urx=30 ury=20 rwi=300')
    dbg_files = {'doc.dvi': dbg_dvi.done(), **own, 'fig.eps': '%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 30 20\n0 0 moveto 30 20 lineto stroke\n'}
    for flags in (['-d', '1'], ['-d', '2'], ['-d', '4'], ['-d', '8'], ['-d', '16'], ['-d', '32'], ['-d', '64'], ['-d', '128'], ['-d', '256'],
                  ['-d', '511'], ['-d', '0'], ['-d'], ['--freetype0', '-d', '511'], ['-T', 'tight', '-bg', 'Transparent', '--gamma', '1.5', '-d', '511']):
        yield 'debug ' + ' '.join(flags), dbg_files, ['--nogs'] + flags + ['doc'], EPOCH
    for fname in ('myotf10', 'ttm10'):
        f_in = {**sf_files, fname + '.tfm': cmr_tfm, 'doc.dvi': font_page(fname, [65, 66, 97])}
        yield 'debug-sfnt-%s -d 96' % fname, f_in, ['-d', '96', 'doc'], sf_env
