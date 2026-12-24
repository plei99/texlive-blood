"""Parity suite for scor2prt."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/pmx/pmx-src/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


MBR_PMX = """\
2 2 4 4 4 4 0 0
1 1 20 0
Vln1
Vln2
tt
./
rp /
c44 d e f /
rp /
g44 a b c /
"""

RICH_PMX = """\
---
\\def\\foo{bar}
---
3 -2 2 1 3 4 3 4 0 -1
2 6 16 0.05
Piano
Flute
btt
./
Tt
My Trio
Tc
Anon
%1% Flute-only comment
%!% All-parts comment
%%
% skipped score line
P1c"part" c44 d e /
g44 a b /
c45 d e /
rd2 /
r2d /
f45 g a /
r2d /
rd2 /
b45 c d /
X1.5 XB2 XP3 c44 d e /
g44 a b /
c45 d e /
R1 c44 d e /
g44 a b /
c45 d e /
"""

AN_PMX = """\
2 2 4 4 4 4 0 0
1 2 20 0
Vln
Vc
bt
./
AN1"cello"
AN2"violin"
c43 d e f /
g44 a b c /
r0 /
c45 d e f /
r0 /
g45 a b c /
"""

KI_PMX = """\
2 2 4 4 4 4 0 0
1 2 20 0
Inst1
Inst2
bt
./
Ki1+2-1i2-1+2 c43 d e f /
g44 a b c /
"""


def cases():
    barsant = read(os.path.join(TESTS, 'barsant.pmx'))
    yield 'upstream-barsant', {'barsant.pmx': barsant}, ['barsant'], {}
    yield 'upstream-barsant-ext', {'barsant.pmx': barsant}, ['barsant.pmx'], {}
    yield 'mbrest-rp', {'mbr.pmx': MBR_PMX}, ['mbr'], {}
    yield 'rich-features', {'rich.pmx': RICH_PMX}, ['rich'], {}
    yield 'user-part-names', {'an.pmx': AN_PMX}, ['an'], {}
    yield 'ki-transpose', {'ki.pmx': KI_PMX}, ['ki'], {}
    yield 'err-missing', {}, ['missing'], {}
    yield 'err-npages0', {'z.pmx': '1 1 4 4 4 4 0 0\n0 2 20 0\nVln\nt\n./\nc44 d e f /\n'}, ['z'], {}
    yield 'err-an-col', {'a.pmx': '2 2 4 4 4 4 0 0\n1 1 20 0\nA\nB\ntt\n./\nc44 AN1"x" d e f /\ng44 a b c /\n'}, ['a'], {}
