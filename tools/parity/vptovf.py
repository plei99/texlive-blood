"""VPtoVF: the lists VFtoVP makes, and lists with all kinds of mistakes."""
import vftovp
from pltotf import *

MORE = WORDS + '''(MAPFONT D 0 (FONTNAME cmr10)(FONTAT R 0.9)) (MAPFONT D 1 (FONTAREA x)(FONTDSIZE R 12)(FONTCHECKSUM O 7)(NOPE)) (SELECTFONT D 1) (SELECTFONT D 9) (SETCHAR C a) (SETCHAR O 200)
(SETRULE R 1 R 0.5) (MOVERIGHT R 0.1) (MOVELEFT R 0.1) (MOVEUP R 3) (MOVEDOWN R -0.00001) (PUSH) (POP) (SPECIAL a(b)c d ) (SPECIALHEX 01 2 3FG) (SPECIALHEX A) (VTITLE x(y))
(MAP (SETCHAR C a)(PUSH)) (SPECIAL @)'''.replace('@', 'y' * 300).split()


def cases():
    fonts = [p for p in pick('vf/**/*.vf', 200) if vftovp.pair(p)]
    texts = [(os.path.basename(p), release('vftovp', vftovp.pair(p), ['f', 'f'])) for p in fonts]
    for i, (n, t) in enumerate(texts):
        yield 'font-' + n, {'f.vpl': t}, [['f'], ['-verbose', 'f.vpl', 'g', 'h'], ['f', 'g.v']][i % 3], {}
    for k, (n, t) in enumerate(texts[::16]):
        yield 'flat-' + n, {'f.vpl': t.replace(b'\n', b'')}, ['f'], {}
        for i, b in enumerate(muddled(t, k, 60, MORE)):
            yield 'bad-%s-%d' % (n, i), {'f.vpl': b}, ['f'], {}
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
