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
