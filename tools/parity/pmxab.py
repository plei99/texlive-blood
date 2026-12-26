"""Parity suite for pmxab (PMX 3.00)."""
import os
from run import ROOT

PMX_TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/pmx/pmx-src/tests')
MTX_TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/m-tx/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


CHORDS_ACC_PMX = """\
---
\\input musixtex
---
2 1 4 4 4 4 0 0
1 2 20 0
Piano
bt
./
Tt
Chords and Accidentals
Tc
Test Composer
c44 zef zgs zd c4 zfs zbn zc+ e4 zf zg za g4 zbn zd+ zf+ /
c22 zg+ c2 zf zg za /
c44 zcs zds zfs zgs c4 zbf zef zaf zdf c2 zc+ zf+ zg+ /
c02 zc+ zg+ /
"""

GRACES_ORNS_PMX = """\
1 1 4 4 4 4 0 0
1 2 20 0

t
./
Gsc c44 ot d4 om e4 os f4 og /
G2m2c d e44 ox f4 o+ g4 oT3 a4 ou /
b44 op GAc c45 of d4 o. e4 o_ /
c45 o> GWd b4 o^ a4 ob g4 oc /
c24 o( d2 o) /
"""

DYN_PS_PMX = """\
1 1 4 4 4 4 0 0
1 2 20 0

t
./
Ap
c44 Dpp d4 D< e4 f4 D< Dmf /
g4 D> a4 b4 c45 D> Dp /
d45 D"dolce" e4 Dsfz f2 Dff /
"""

DYN_FONT_PMX = """\
1 1 4 4 4 4 0 0
1 2 20 0

t
./
c44 Dpp d4 D< e4 f4 D< Dmf /
g4 D> a4 b4 c45 D> Dp /
d45 D"espress." e4 Dfp f2 Dfff /
"""

SLURS_TIES_PMX = """\
1 1 4 4 4 4 0 0
2 2 20 0

t
./
Ap
Apl
c44 su d4 e4 su f4 /
g4 sd a4 b4 sd c45 /
c24 t c2 t /
d24 st d2 st /
c44 s1b d4 e4 s1 f4 /
g44 s2 d4 e4 s2+2 f4 /
c24 t c2 /
c24 t c2 /
"""

BEAMS_XTUP_PMX = """\
1 1 4 4 4 4 0 0
1 2 20 0

t
./
c84 d e f g a b c /
[ c84 d e f ] [u g8 a b c ] /
c24x3 d e f2x3n g a /
c24x5 d e f g c2x3 d e /
c24T2 d2T3 /
c24x3D d f2 /
"""

REPEATS_VOLTA_MB_PMX = """\
1 1 4 4 4 4 0 0
1 2 20 0

t
./
Rl c44 d e f /
V1 g4 a b c /
Rr V2 c45 b a g /
rm4 /
Rd c44 d e f /
RD g4 a b c /
"""

KEYS_CLEFS_MOV_PMX = """\
2 2 4 4 4 4 0 1
1 2 20 0
Bass
Treble
bt
./
K+0+2 c44 d e f /
c42 d e f /
Ct c44 d e f /
Ca c43 d e f /
m3/4/3/4 c44 d e /
c43 d e /
L2M c44 d e /
c43 d e /
"""

MACROS_LIT_PMX = """\
1 1 4 4 4 4 0 0
1 2 20 0

t
./
MS1 c44 d e f /
M MP1 /
\\zcharnote{12}{Hi}\\ c44 d e f /
MP1 /
"""

MIDI_DEBUG_PMX = """\
2 2 4 4 4 4 0 0
1 2 20 0
V1
V2
bt
./
It120i6:40v100:90b40:80d
c44 d e f /
c42 g2 c4 /
c44 zef zg c4 t c4 t r4 /
c22 zg c2 /
"""

OPT_SCORE_PMX = """\
1 1 4 4 4 4 0 0
1 3 20 0

t
./
c84 d e f g a b c /
c14 d e f g a b c c d e f g a b c /
c24 d2 /
c44 d e f /
c84 d e f g a b c /
c24 d2 /
c14 d e f g a b c c d e f g a b c /
c24 d2 /
c44 d e f /
"""

OPT_IMPROVE_PMX = """\
1 1 4 4 4 4 0 0
1 4 20 0

t
./
c14 d e f g a b c c d e f g a b c /
c14 d e f g a b c c d e f g a b c /
c14 d e f g a b c c d e f g a b c /
c24 d2 /
c24 d2 /
c24 d2 /
c24 d2 /
c24 d2 /
c14 d e f g a b c c d e f g a b c /
c24 d2 /
c24 d2 /
c24 d2 /
"""

SYNTAX_ERR_PMX = """\
1 1 4 4 4 4 0 0
1 1 20 0

t
./
c44 d4 e4 /
"""

HEAD = b'1 1 4 4 4 4 0 0\n1 1 20 0\n\nt\n./\n'
BAR = b'c44 d e f /\n'
# Name: options and score.
SCORES = {
    'raw-bytes': ([], b'1 1 4 4 4 4 0 0\n1 1 20 0\n\nt\n./\nTt\nCaf\xe9 \xc3\xa9t\xc3\xa9\n' + BAR + b'c44 "\xe9\xc3\xa9" d e f /\n'),
    'raw-literal': ([], HEAD + b'c44 \\zcharnote{12}{\xe9\xc3\xa9}\\ d e f /\n'),
    'control-bytes': ([], HEAD + b'% a\x00b\r\nc44 d e f /\r\n' + BAR),
    'no-last-newline': ([], HEAD + BAR + b'c44 d e /'),
    'bad-number': ([], b'1 1 4 4 4 4 0 0\n1 1 2x0 0\n\nt\n./\n' + BAR),
    'bad-note-number': ([], HEAD + b'c44 d+2.5.1 e f /\n'),
    'too-many-voices': ([], b'25 1 4 4 4 4 0 0\n' + HEAD),
    'error-line-0': ([], b'1 2 4 4 4 4 0 0\n1 1 20 0\n\nt\n./\n' + BAR),
    'pickup': ([], b'1 1 4 4 4 4 1 0\n1 1 20 0\n\nt\n./\nc44 /\n' + BAR + b'c44 d /\n'),
    'repeat-both': ([], HEAD + b'c44 d e f Rlr /\nc44 d e f8 g Rlr c44 d e f /\n'),
    'figures': ([], HEAD + b'c44 6v-16 d _6v+3 e 64 f #6_4 /\n'),
    'macro-lines': ([], HEAD + b'MS1 c44 d\ne f /\nM c44 x9 d /\nMP1 /\n' + BAR + b'c44 d e z /\n'),
    'long-shift': ([], HEAD + b'c44 X-12345.6 d e f /\nc44 X-9.96 d X123.4S e f /\n'),
    'two-ornaments': ([], HEAD + b'c44 op og d e op f os og /\n'),
    'low-slurs': ([], HEAD + b'Apl\nc44 s-2+3 c1 d s e /\nc-4 s d--- e s f /\n'),
    'tuplet-rests': ([], HEAD + b'd14x7 r e f c d c c24 d44 /\ne14x5 r r d c c84 d14 r c d r e /\n'),
    'tie-in-tuplet': ([], HEAD + b'c24x3 t+1+.2 d e s+1t f2 /\n'),
    'tuplet-texts': ([], HEAD + b'AT\nc24x3 d e f2x3n g a /\nc24x5 d e f g c2x3 d e /\n'),
    'flat-spacing': ([], b'1 1 4 4 4 4 0 0\n1 1 20 0\n\nt\n./\n' + b'c64 d e f g a b c d e f g a b c d c2 d4 /\nc04 /\nc24 d14x3 e f d44 e8 f1 g /\n' * 4),
    'opt-type0-hairpin': (['-o'], HEAD + b'\\zcharnote{12}{Hi}\\ Cb c44 D< d e f /\nc44 d D< e f /\n' + BAR * 6),
    'opt-squeezed': (['-o'], b'1 1 4 4 4 4 0 0\n1 3 16 0\n\nt\n./\n' + b'c34 d e f g a b c c d e f g a b c c2 d4 /\nc04 /\nc24x3 d e f2 /\n' * 4),
}

# Scores put together at random: ornaments, slurs far below, rests in tuplets, flattened spacing.
MIXED = {
    'mixed-308': (['-o'], b'''\
3 3 4 4 4 4 1 3
1 3 20 .1
Inst0
Inst1
Inst2
bb8
./
Ca r4 r8d a1d5 g8 b2 D< a1 g3 D< c2d3 (+1 e4 )b f05 | /
c1d3 a1 D<+1 c1d D< f1d4 c8d e4 \\zcn{c}\\ t b4 b1 g1d D< a15n t D< e2d5 g8f f1n d14 r4d e1 s+1 e4 
[-1-3 e14x7 d d a c a e b1x2D f ] s1 c1df f1d /
c1d3 a85 d3 d23 d1df D< e4dn r3 D< a4d3 t e14 g4d e8d G1c t c4d4 b4d g1d D> c1d b1 G2slc d D> | / 
'''),
    'mixed-2346': ([], b'''\
1 1 3 4 3 4 0 2
1 3 20 .1
Inst0
b
./
g83a s e2 r1d d6f r6 d43f op og e2 f23 a1d a1dsr c1 | /
c1x6 d b g c c a4n [l-1+2 e1ds g8d g8n f3 ] c45s d2 D> D> Rz /
'''),
    'mixed-3395': ([], b'''\
1 1 4 4 4 4 1 2
1 2 20 0
Inst0
b
./
[f+1 f83f a1d ] r3 r0 /
b14 g4d [ e1 a1d ] d4d3 ( e6 c63 ) /
V1,2 d2d3 [ a1ds a1d ] s-1-1 f1 st | [f d1d3 a1d f1 ] r2 c1 c1s b8 g03 oes? a1d5 d4 s f4n f1 tb e1d 
s r1d c1 t r1dr /
d1d4 f4f e4d g4 f6 r6 [-2 b8d4 g1 ] t b1s t g1x3 b f e2 b14x5 g f b f c1 | /
'''),
    'mixed-4107': ([], b'''\
2 2 2 4 2 4 0 1
1 2 20 0
Inst0
Inst1
ta
./
g43 [+1 g1d b8n e6 ] e6 | a45 [l a8d f1 ] Vb | d1d5 f1d a1d {HH b8 }b f1d r8d [+1.5 c83 f1d d14x7 r 
e f c d c ] f6 d6fc /
c2x6 c a a g a | f83 f4 D< [ g1 b1f ] D< g43 b8 g1 e1 | b4d5 b85 | /
'''),
    'mixed-4651': ([], b'''\
2 2 3 4 3 4 0 1
1 2 20 0
Inst0
Inst1
aa
./
Rlr a43s s-2+3 o^ Dpp+3+4 c1d f1d e8dlf d8lf )A d45 [+2+1 e14 a1d ] f1d c1d D> a1 D> r1dr o+ 1 // 
g4d5 c1 GX2c ( c8 a8n r1 ) | a45 [m1 g1d c1d c1 g8f ] c8 | /
b1d5 "la"@a+3 d8 D< f1d oTt2-3 r1d d1d D< g4s r4 [+1.5 d8d f8 ] f8 D< a1 Df+2-1 D< | /
Abepl c44 03 XS3 zg- e4d g8n /
a8d5s d24 f1ff | /
d4d3 ( [+1 a8dn+0-1 d8d ] t t | e2d5 e8d3- b4ds ( b84x3 a d f1n ofd )A ) a14 Df+2-1 t c13 a1d f1 
op+3 e8d5 a4 zfe a3 ofd t /
b2d3 Df+2-1 ( f25 Dmp e1 ze5s f8d | r2d | g1d3 e4f (b b1d d1 )A b8 "la"@a+3 "a b"@b-2 e8 / 
'''),
    'mixed-4948': (['-o'], b'''\
1 1 6 8 6 8 1 -1
1 3 16 .1
Inst0
t
./
a1d3 t g3 t | r2+1 r1+1 r1 c8 og oT (h )b [+1 c1d3 g8 ] (n a1 r8d b8 r1 r1d )n | e8d5 d4 b1 r8d d1 
t t | /
r8d d1 g8n c44s+ a8++ g25 c8dn sl a1 sn d8d5 e1 e4df r8 /
e24 f8d r1 V2 d85 r8 d4 g1 r1d d1dn s s r8d b1f b2 d2d4 n | /
[ c15 g14 ] f1 b4df g1 ( b8 ) | /
'''),
}


def cases():
    barsant = read(os.path.join(PMX_TESTS, 'barsant.pmx'))
    barsant1 = read(os.path.join(PMX_TESTS, 'barsant1.pmx'))
    barsant2 = read(os.path.join(PMX_TESTS, 'barsant2.pmx'))
    mozart = read(os.path.join(MTX_TESTS, 'mozart.pmx'))

    yield 'upstream-barsant', {'barsant.pmx': barsant}, ['barsant'], {}
    yield 'upstream-barsant-ext', {'barsant.pmx': barsant}, ['barsant.pmx'], {}
    yield 'upstream-barsant1', {'barsant1.pmx': barsant1}, ['barsant1'], {}
    yield 'upstream-barsant2', {'barsant2.pmx': barsant2}, ['barsant2'], {}
    yield 'upstream-mozart', {'mozart.pmx': mozart}, ['mozart'], {}
    yield 'chords-acc', {'chords.pmx': CHORDS_ACC_PMX.encode()}, ['chords'], {}
    yield 'graces-orns', {'graces.pmx': GRACES_ORNS_PMX.encode()}, ['graces'], {}
    yield 'dyn-ps', {'dynps.pmx': DYN_PS_PMX.encode()}, ['dynps'], {}
    yield 'dyn-font', {'dynft.pmx': DYN_FONT_PMX.encode()}, ['dynft'], {}
    yield 'slurs-ties', {'slurs.pmx': SLURS_TIES_PMX.encode()}, ['slurs'], {}
    yield 'beams-xtup', {'beams.pmx': BEAMS_XTUP_PMX.encode()}, ['beams'], {}
    yield 'repeats-volta-mb', {'rpts.pmx': REPEATS_VOLTA_MB_PMX.encode()}, ['rpts'], {}
    yield 'keys-clefs-mov', {'kcm.pmx': KEYS_CLEFS_MOV_PMX.encode()}, ['kcm'], {}
    yield 'macros-lit', {'mac.pmx': MACROS_LIT_PMX.encode()}, ['mac'], {}
    yield 'midi-debug', {'mid.pmx': MIDI_DEBUG_PMX.encode()}, ['mid'], {}
    yield 'optimize-mode', {'opt.pmx': OPT_SCORE_PMX.encode()}, ['-o', 'opt'], {}
    yield 'optimize-improve', {'opt2.pmx': OPT_IMPROVE_PMX.encode()}, ['-o', 'opt2'], {}
    yield 'missing-file', {}, ['nonexistent'], {}
    yield 'illegal-opt', {'opt.pmx': OPT_SCORE_PMX.encode()}, ['-x', 'opt'], {}
    yield 'syntax-err', {'err.pmx': SYNTAX_ERR_PMX.encode()}, ['err'], {}
    for name, (options, score) in {**SCORES, **MIXED}.items():
        yield name, {'a.pmx': score}, options + ['a'], {}
