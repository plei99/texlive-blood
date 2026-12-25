"""pMetaPost parity suite: text in every encoding, Japanese fonts across and down, labels set by e-pTeX, and what `mpost` does."""
import os
import re
import struct
import mpost
from run import ROOT

BIN = os.path.join(ROOT, 'texlive-release/bin/universal-darwin/')
TEXT = '日本語、「あいう」。ガ、ヷ①㈱'


def mask(data):
    """As for `mpost`; and TeX tells with which file handle it guessed an encoding."""
    return re.sub(rb'guessed encoding #\d+', b'guessed encoding', mpost.mask(data))


def dvi(down, fonts, chars):
    """A DVI file that sets `chars` in each of the fonts, with moves, rules and turns in between."""
    s = struct.pack('>BBIIIIB', 247, 2, 25400000, 473628672, 1000, 0, 0)[:-1] + b'\0'
    page = b'\x8b' + struct.pack('>10ii', *[1] + [0] * 9, -1) + (b'\xff\1' if down else b'')
    for i, f in enumerate(fonts):
        page += struct.pack('>BBIII', 243, i, 0, 655360, 655360) + bytes([0, len(f)]) + f.encode() + bytes([171 + i])
        for c in chars:
            page += b'\x81' + struct.pack('>H', c) if c > 255 else b'\x82' + c.to_bytes(3, 'big') if c < 0 else b'\x80' + bytes([c])
        page += b'\x8d\x91\1\0\0\xff\1\x81' + struct.pack('>H', chars[0]) + b'\x9f\2\0\0\x81' + struct.pack('>H', chars[1]) + b'\x95\1\0\0\x81' + struct.pack('>H', chars[0]) + b'\xff\0\x81' + struct.pack('>H', chars[1]) + b'\x8e'
        page += b'\x84' + struct.pack('>ii', 200000, 400000) + b'\x9f\5\0\0'
    return s + page + b'\x89' + struct.pack('>ii', 700000, 1) + b'\x8c\xf8'


def run(name, body, args=('-interaction=scrollmode',), files={}, enc='utf8'):
    env = dict(mpost.CLOCK, TEX=BIN + ('eptex' if PROGRAM == 'pmpost' else 'euptex'))
    return (name, dict({'x.mp': body.encode(enc) if isinstance(body, str) else body}, **files), list(args) + ['x'], env)


PROGRAM = 'pmpost'
FONTS = ('rml', 'gbm', 'rmlv', 'tmin10', 'tgoth10', 'upjisr-h', 'upjisr-v', 'uprml-h', 'uprml-v', 'min10', 'umin10')
LABELS = r'''
beginfig(1) draw btex 日本語 and Latin text etex; label.top(btex 「あ」、ア。$x^2$ 関数 etex, (3,4)); endfig;
beginfig(2) draw btex \hbox{\tate 縦書き「あ、い」abc} etex; draw btex \hbox{横\hbox{\tate 縦\hbox{\yoko 横}}abc} etex; draw btex \vbox{\hsize 30mm \tate 日本語の文章を縦に組む。長い文章は行に分かれる。\hrule} etex; endfig;
beginfig(3) draw btex \font\x=%s \x 漢字とかな \char"3021 etex rotated 30; endfig;
'''


def cases(program='pmpost'):
    global PROGRAM
    PROGRAM = program
    for a in (['-help'], ['-version'], ['-dvitomp', '-help'], ['-dvitomp', '-version'], ['-dvitomp'], ['-bogus'], ['-kanji=foo', 'x'], ['-kanji=uptex', 'x'], ['-kanji=averyveryverylongname', 'x'], ['-kanji', 'sjis', 'x'], ['-restricted', 'x'], ['-progname=mpost', 'x'], ['-recorder', 'x'], ['-ini', 'x'], ['show "日本";', 'end']):
        yield ('option ' + ' '.join(a), {'x.mp': 'show mpversion, "日本 é"; message "語"; end\n'}, a, mpost.CLOCK)
    for enc, name in (('utf8', 'utf8'), ('euc_jp', 'euc'), ('shift_jis', 'sjis'), ('iso2022_jp', 'jis'), ('utf8', 'euc'), ('euc_jp', 'utf8'), ('shift_jis', 'euc')):
        body = 'string s; s = "日本語、カナ"; show s, length s, ASCII s, substring (0,2) of s; write s to "f.txt"; show readfrom "g.txt"; errmessage "誤り"; % 注釈\nshow 漢字; draw btex 日本 etex; end\n'
        yield run('encoding %s as %s' % (enc, name), body, ['-interaction=scrollmode', '-kanji=' + name], {'g.txt': '行一\r\n行二\n'.encode(enc)}, enc)
    yield run('odd text', 'show "が は゜ é 𠮷 ﷐ ～ − ─"; show "x'.encode() + b'\xe3\x81" "\xa4\xff\x80\x1b(B\x1b$x\x1b"; end\n')
    for f in FONTS:
        for p in (-1, 0, 1, 2, 3):
            pic = 'q := "%s" infont "%s"; draw q; draw bbox q; show q; draw q rotated 90; draw q slanted .3 scaled 2 withcolor red;' % (TEXT, f)
            yield run('font %s %d' % (f, p), 'picture q; tracinglostchars := 1; prologues := %d; beginfig(1) %s endfig; beginfig(2) label("abc", origin); draw "x日y" infont "%s"; endfig; end\n' % (p, pic, f))
            if p in (0, 3):
                yield run('svg font %s %d' % (f, p), 'outputformat := "svg"; picture q; prologues := %d; beginfig(1) %s label("a<b" & char 200, origin); endfig; end\n' % (p, pic.replace(TEXT, '日本語あ')))
    for f in ('rml', 'gbmv', 'uprml-h', 'min10', 'umin10'):
        for p in (0, 3):
            yield run('labels %s %d' % (f, p), 'prologues := %d;' % p + LABELS % f + 'end\n')
    yield run('labels sjis', LABELS % 'rml' + 'end\n', ['-interaction=scrollmode', '-kanji=sjis'], {}, 'shift_jis')
    for name, body in (('drawing', mpost.DRAWING), ('files', mpost.FILES % ()), ('figures', mpost.FIGURES % (3, 0, '%j%c.eps', 0, 0))):
        yield run(name, 'randomseed := 5;' + body + 'end\n')
    yield from converted(['-dvitomp'])


def converted(args=[]):
    """DVI files, which `pdvitomp` turns into MPX files."""
    kanji = [0x2121, 0x467C, 0x4B5C, 0x2422, 0x2156, 0x3021, 0x2122] if PROGRAM == 'pmpost' else [0x3000, 0x65E5, 0x672C, 0x3042, 0x300C, 0x4E9C, 0x3001]
    for down in (0, 1):
        for f in (['rml'], ['rmlv', 'gbm'], ['min10'], ['tmin10', 'cmr10'], ['upjisr-h', 'upjisr-v'], ['uprml-h'], ['umin10', 'rml'], ['nofont']):
            for k in ('utf8', 'sjis', 'jis'):
                yield ('dvi %s %d %s' % (' '.join(f), down, k), {'x.dvi': dvi(down, f, kanji * 4)}, args + ['-kanji=' + k, 'x.dvi'], mpost.CLOCK)
        yield ('dvi latin %d' % down, {'x.dvi': dvi(down, ['cmr10', 'ptmr8t'], [65, 200, 34, 66])}, args + ['x', 'y'], mpost.CLOCK)
    yield ('dvi strange character', {'x.dvi': dvi(0, ['rml'], [0x9999, 0x21, 0xFFFF, 0x7F7F])}, args + ['x'], mpost.CLOCK)
    yield ('dvi bad preamble', {'x.dvi': b'\x00' * 16}, args + ['x'], mpost.CLOCK)
