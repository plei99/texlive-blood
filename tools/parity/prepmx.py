"""Parity suite for prepmx (M-Tx 0.63d)."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/m-tx/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


CHORAL_MTX = """\
Title: Choral Sample
Composer: Test Author
Poet: Test Poet
Style: SATB
Meter: 3/4
Sharps: 1
Pages: 1
Systems: 1
Space: 2; 4 6

{v1}
1. Praise the Lord to-day,
sing a joy-ful song!

U: @^ !it Allegro
S: {v1} ( g4 a ) b | [ c8 d ] e4 f | g2. |
A: d4 d d | e4 e d | d2. |
T: b4 c d | c4 c a | b2. |
B: g4 f g | c4 a d | g2. |
"""

CHORDS_UPTEXT_MTX = """\
Style: Piano
Meter: 4/4
Flats: 2
Size: 16
Indent: 0.08
Name: Right Left

U: f ~ < ~ p ~ > ~
RH: c4 d e f | g4 a b c |
C: e g c e | b d f a |
LH: c2 g2 | f2 c2 |
"""

SHORTCUT_MTX = """\
Style: Solo
Meter: 4/4

c4.d e,f g4 r4 | c4..d e2 |
"""

INCLUDE_MAIN = """\
Style: Duet
Meter: 4/4

Include: inc.mtx
"""

INCLUDE_SUB = """\
c4 d e f |
c2 g2 |
"""

BARLESS_MTX = """\
Style: Solo
Meter: 0/4

c4 d e f g a
"""


CHORAL_VALID_MTX = """\
Title: Choral Valid
Composer: Test Author
Poet: Test Poet
Style: SATB
Meter: 3/4
Sharps: 1
Pages: 1
Systems: 1
Space: 2; 4 6

{v1}
1. Praise the Lord to-day,
sing a joy-ful song!

U: @^ !it Allegro
S: ( g4 a ) b | [ c8 d ] e4 f | g2d |
L: {v1}
A: d4 d d | e4 e d | d2d |
T: b4 c d | c4 c a | b2d |
B: g4 f g | c4 a d | g2d |
"""

FEATURES_MTX = """\
Style: Solo
Meter: 4/4
Meter: m4/4/0/6
Bars/Line: 4
Systems: 2
Pages: 1
Transpose: +2
Flats: 1

M1 c4 d e f | M r4 c4 d e |: f4 g a b | c2d r4 :|
RP3 | m3/4 c4 d e | f2d |
"""


def cases():
    mozart = read(os.path.join(TESTS, 'mozart.mtx'))
    yield 'noargs', {}, [], {}
    yield 'opt-h', {}, ['-h'], {}
    yield 'opt-H', {}, ['-H'], {}
    yield 'missing', {}, ['nonexistent'], {}
    yield 'upstream-mozart', {'mozart.mtx': mozart}, ['mozart'], {}
    yield 'upstream-mozart-ext', {'mozart.mtx': mozart}, ['mozart.mtx'], {}
    yield 'upstream-mozart-verbose', {'mozart.mtx': mozart}, ['-v', 'mozart'], {}
    yield 'upstream-mozart-debug', {'mozart.mtx': mozart}, ['-D', 'mozart'], {}
    yield 'choral-err', {'choral.mtx': CHORAL_MTX}, ['choral'], {}
    yield 'choral-err-nolyrics', {'choral.mtx': CHORAL_MTX}, ['-m', '-b', 'choral'], {}
    yield 'choral-valid', {'choralv.mtx': CHORAL_VALID_MTX}, ['choralv'], {}
    yield 'choral-valid-nolyrics', {'choralv.mtx': CHORAL_VALID_MTX}, ['-m', '-b', 'choralv'], {}
    yield 'chords-uptext', {'cu.mtx': CHORDS_UPTEXT_MTX}, ['cu'], {}
    yield 'shortcuts', {'sc.mtx': SHORTCUT_MTX}, ['sc'], {}
    yield 'include', {'main.mtx': INCLUDE_MAIN, 'inc.mtx': INCLUDE_SUB}, ['main'], {}
    yield 'barless', {'bl.mtx': BARLESS_MTX}, ['bl'], {}
    yield 'solfa', {'sf.mtx': 'Style: Solo\nMeter: 4/4\n\nd4 r m f | s l t d |\n'}, ['-f', 'sf'], {}
    yield 'features', {'ft.mtx': FEATURES_MTX}, ['ft'], {}
    yield 'err-bad-opt', {'mozart.mtx': mozart}, ['-Z', 'mozart'], {}
    # an error ends the run at once
    solo = b'Style: Solo\nMeter: 4/4\n\n'
    yield 'stop', {'a.mtx': solo + b'c4 d ) e |\n\nc4 d ( |\n'}, ['a'], {}
    yield 'stop-in-preamble', {'a.mtx': b'Style: Nix\nMeter: 4/0\n\nc4\n'}, ['a'], {}
    yield 'ignore-errors', {'a.mtx': solo + b'c4 d ) e f |\nx: c2 |\n'}, ['-i', 'a'], {}
    # bytes that are not UTF-8, a NUL, CR and lines of more than 255 bytes
    yield 'bytes', {'a.mtx': b'Title: \xe9t\xe9 \xff\nStyle: Solo\nMeter: 4/4\n\n1: c4"\xe9 d e\xe9 f |\nU: \xe9\xe8 #\xfc%\xe4 ~ p |\n'}, ['a'], {}
    yield 'bytes-near', {'a.mtx': solo + b'c4\xe9 "\xfc d ) |\n'}, ['a'], {}
    yield 'cr', {'a.mtx': b'Style: Solo\r\nMeter: 4/4\r\n\nc4 d e f |\r\n'}, ['a'], {}
    yield 'nul', {'a.mtx': b'Style: Solo\nMeter: 4/4\n\nc4 d e\0 f |\nr1 |\n'}, ['a'], {}
    yield 'long-line', {'a.mtx': solo + b'c4 ' * 120 + b'|\n'}, ['a'], {}
    # numbers of 16 bits, and a division by 0
    yield 'numbers', {'a.mtx': b'Style: Solo\nMeter: 4/4\nSharps: 99999\nSystems: 99999999999999999999\nPages: -40000\n\nc4 d e f |\n'}, ['a'], {}
    yield 'denominator', {'a.mtx': b'Style: Solo\nMeter: 4/128\n\nc4 d e f |\n'}, ['a'], {}
    yield 'pickup-round', {'a.mtx': b'Style: Solo\nMeter: 1/1\n\nc6 | c0 |\n'}, ['a'], {}
    yield 'range', {'a.mtx': b'Style: Duet\nMeter: 4/4\nRange: V1=4c-6c Vc=2c-5c\n\nc4 d e f |\nc4 d e f |\n'}, ['a'], {}
    yield 'halve-shortest', {'a.mtx': solo + b'c6.d e |\n'}, ['a'], {}
