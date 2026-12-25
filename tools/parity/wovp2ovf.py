"""wovp2ovf: upstream omegaware tests, real vftovp VPLs, OFM level 0/1 features, options, and broken inputs."""
import glob, os
import vftovp
from pltotf import pick, release, muddled, WORDS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OMEGA_TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/omegaware/tests')

MORE = WORDS + '''(OFMLEVEL D 0) (OFMLEVEL D 1) (OFMLEVEL D 2) (FONTDIR TL) (FONTDIR RT) (NFONTDIR BL) (NATURALFONTDIR BR) (FONTDIR XX)
(CHARREPEAT H 41 D 5 (CHARWD R 0.5)) (FONTIVALUE D 0 (IVALUE D 0 (IVALUEVAL D 1))) (FONTFVALUE D 0 (FVALUE D 0 (FVALUEVAL R 0.5)))
(FONTMVALUE D 0 (MVALUE D 0 (MVALUEVAL R 0.5))) (FONTRULE D 0 (RULE D 0 (RULEWD R 1)(RULEHT R 2)(RULEDP R 3)))
(FONTGLUE D 0 (GLUE D 0 (GLUETYPE D 1)(GLUESTRETCHORDER D 2)(GLUESHRINKORDER D 3)(GLUEWD R 1)(GLUESTRETCH R 2)(GLUESHRINK R 3)(GLUECHAR D 65)))
(FONTPENALTY D 0 (PENALTY D 0 (PENALTYVAL D 50))) (CLABEL D 0) (CPEN D 0 D 0) (CGLUE D 0 D 0) (CPENGLUE D 0 D 0 D 0) (CKRN D 0 R 0.1)
(MAPFONT D 0 (FONTNAME cmr10)(FONTAT R 0.9)) (SELECTFONT D 0) (SETCHAR H 10000) (SETRULE R 1 R 0.5)
(MOVERIGHT R 0.1) (MOVELEFT R 0.1) (MOVEUP R 3) (MOVEDOWN R -0.00001) (PUSH) (POP) (SPECIAL a(b)c) (SPECIALHEX 01 2 3FG) (VTITLE hi)'''.split()


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def cases():
    # Every .ovp, .vpl, .opl, .pl in upstream omegaware/tests/
    for ext in ('*.ovp', '*.vpl', '*.opl', '*.pl'):
        for p in sorted(glob.glob(os.path.join(OMEGA_TESTS, ext))):
            name = os.path.basename(p)
            data = read(p)
            yield 'up-' + name, {'in.ovp': data}, ['in'], {}
            yield 'upv-' + name, {'in.ovp': data}, ['-verbose', 'in.ovp', 'out.ovf', 'out.ofm'], {}

    # Real VPLs produced by vftovp from texlive-release VF fonts.
    fonts = [p for p in pick('vf/**/*.vf', 60) if vftovp.pair(p)]
    texts = [(os.path.basename(p), release('vftovp', vftovp.pair(p), ['f', 'f'])) for p in fonts]
    for i, (n, t) in enumerate(texts):
        args = [['f'], ['-verbose', 'f.ovp', 'g', 'h'], ['f', 'g.v']][i % 3]
        yield 'vf-' + n, {'f.ovp': t}, args, {}

    # Muddled/broken VPLs.
    for k, (n, t) in enumerate(texts[::10]):
        for i, b in enumerate(muddled(t, k, 20, MORE)):
            yield 'bad-%s-%d' % (n, i), {'f.ovp': b}, ['f'], {}

    # Synthetic OFM level 0, level 1 (with all tables, CHARREPEAT, CLABEL/CPEN/CGLUE/CPENGLUE/CKRN, >BMP chars),
    # and TFM overflow error (char > 0xFF with ofmlevel = -1).
    lvl1 = b'''(OFMLEVEL D 1)
(FONTDIR TL)
(DESIGNSIZE R 10.0)
(DESIGNUNITS R 1000.0)
(VTITLE Omega Test Font)
(FONTIVALUE D 0 (IVALUE D 0 (IVALUEVAL D 0)) (IVALUE D 1 (IVALUEVAL D 10)))
(FONTFVALUE D 0 (FVALUE D 0 (FVALUEVAL R 100.0)))
(FONTMVALUE D 0 (MVALUE D 0 (MVALUEVAL R 200.0)))
(FONTRULE D 0 (RULE D 0 (RULEWD R 50.0) (RULEHT R 100.0) (RULEDP R 20.0)))
(FONTGLUE D 0 (GLUE D 0 (GLUETYPE D 1) (GLUESTRETCHORDER D 2) (GLUESHRINKORDER D 1) (GLUEWD R 300.0) (GLUESTRETCH R 100.0) (GLUESHRINK R 50.0) (GLUERULE D 0)))
(FONTPENALTY D 0 (PENALTY D 0 (PENALTYVAL D 100)))
(MAPFONT D 0 (FONTNAME cmr10) (FONTAREA /a/) (FONTCHECKSUM H 12345678) (FONTAT R 1000.0) (FONTDSIZE R 10.0))
(LIGTABLE
   (CLABEL D 1)
   (CPEN D 1 D 0)
   (CGLUE D 1 D 0)
   (CPENGLUE D 1 D 0 D 0)
   (CKRN D 1 R -50.0)
   (STOP)
   (LABEL H 41)
   (LIG H 42 H 43)
   (KRN H 43 R -25.0)
   (STOP)
)
(CHARACTER H 41
   (CHARWD R 500.0) (CHARHT R 700.0) (CHARDP R 100.0) (CHARIC R 20.0)
   (CHARIVALUE D 0 D 1) (CHARFVALUE D 0 D 0) (CHARMVALUE D 0 D 0)
   (CHARRULE D 0 D 0) (CHARGLUE D 0 D 0) (CHARPENALTY D 0 D 0)
   (MAP (SELECTFONT D 0) (PUSH) (MOVERIGHT R 10.0) (MOVEDOWN R 20.0) (SETCHAR H 41) (SETRULE R 10.0 R 20.0) (SPECIAL hello) (SPECIALHEX 01 02 AB CD) (POP))
)
(CHARREPEAT H 42 D 5
   (CHARWD R 600.0) (CHARHT R 650.0)
   (MAP (SELECTFONT D 0) (SETCHAR H 10000))
)
(CHARACTER H 10FFFF
   (CHARWD R 750.0)
   (MAP (SELECTFONT D 0) (SETCHAR H 10FFFF))
)
'''
    yield 'syn-level1', {'l1.ovp': lvl1}, ['-verbose', 'l1'], {}
    yield 'syn-level0-overbmp', {'l0.ovp': b'(OFMLEVEL D 0)(CHARACTER H 10FFFF (CHARWD R 0.5))\n'}, ['l0'], {}
    yield 'syn-tfm-over255', {'bad.ovp': b'(CHARACTER H 100 (CHARWD R 0.5))\n'}, ['bad'], {}
    yield 'syn-nfontdir', {'nf.ovp': b'(OFMLEVEL D 0)(NATURALFONTDIR RT)(CHARACTER C A (CHARWD R 0.5))\n'}, ['nf'], {}
    yield 'syn-long-special', {'sp.ovp': b'(MAPFONT D 0 (FONTNAME cmr10))(CHARACTER C A (CHARWD R 0.5)(MAP (SPECIAL ' + b'x' * 300 + b')))\n'}, ['sp'], {}
    yield 'syn-empty', {'e.ovp': b''}, ['e'], {}
    yield 'syn-ligcycle', {'lc.ovp': b'(LIGTABLE (LABEL C a)(LIG C b C a)(STOP))(CHARACTER C a (CHARWD R 0.5))(CHARACTER C b (CHARWD R 0.5))\n'}, ['lc'], {}
    yield 'syn-nextlarger-cycle', {'nl.ovp': b'(CHARACTER C a (CHARWD R 0.5)(NEXTLARGER C b))(CHARACTER C b (CHARWD R 0.5)(NEXTLARGER C a))\n'}, ['nl'], {}
    yield 'syn-level1-empty-tables', {'l1e.ovp': b'(OFMLEVEL D 1)(CHARACTER C A (CHARWD R 0.5))\n'}, ['l1e'], {}
    yield 'syn-bad-fontdir-eof', {'bf.ovp': b'(OFMLEVEL D 0)(FONTDIR% TL)\n(FAMILY UNSPECIFIED)\n'}, ['bf'], {}

    # CLI args and missing files.
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['--bogus'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
