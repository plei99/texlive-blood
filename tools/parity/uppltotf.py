"""upPLtoTF: what PLtoTF does, and lists of Japanese fonts in all encodings."""
import pltotf
from pltotf import *

MORE = pltotf.WORDS + '''(DIRECTION TATE) (DIRECTION YOKO) (DIRECTION X) (TYPE O 1 (CHARWD R 1.0)) (TYPE D 7 (CHARWD R 1.0)(CHARHT R 0.5)) (GLUEKERN (LABEL O 0)(GLUE O 1 R 0.5 R 0.1 R 0.2)(STOP))
(CHARSINTYPE O 0 x) (CHARSINTYPE O 3 J\\ 2121 U 3042 J 9999) (CHARSINTYPE D 4 abc) (CHARSINTYPE O 5 U\\ 30422F U 2F) (LIGTABLE (LABEL C a)) (GLUE O 1 R 0 R 0 R 0) (EXTRASHRINK R 1)
(BOUNDARYCHAR O 1) (CHARSINTYPE O 2 \u3042 \u4e9c\u3099 J G) (CHARSINTYPE O 2 \u304b\u3099 \xe9) (CHARACTER C a)'''.encode().decode('latin-1').split()


def cases(program='uppltotf'):
    yield from pltotf.cases()
    fonts = pick('tfm/p*tex*/**/*.tfm', 25) + pick('tfm/uptex*/**/*.tfm', 25)
    for n, t in lists('uptftopl', fonts):
        yield 'jfm-' + n, {'f.pl': t}, ['f'], {}
    for n, t in lists('uptftopl', fonts[::3], ['-charcode-format=octal']):
        yield 'jfm-octal-' + n, {'f.pl': t}, ['f'], {}
    few = [pick('tfm/**/%s.tfm' % n, 1)[0] for n in ('min10', 'tmin10', 'upjisr-h')]
    for k, (n, t) in enumerate(lists('ptftopl', few[:2]) if program == 'ppltotf' else lists('uptftopl', few)):
        yield 'verbose-' + n, {'f.pl': t}, ['-verbose', 'f'], {}
        for i, b in enumerate(muddled(t, k, 150, MORE)):
            yield 'bad-%s-%d' % (n, i), {'f.pl': b}, ['f'], {}
        for c, e in (('euc', 'euc_jp'), ('sjis', 'shift_jis'), ('jis', 'iso2022_jp'), ('utf8', 'utf-8'), ('uptex', 'utf-8')):
            u = t.decode('utf-8').encode(e, 'replace')
            yield 'kanji-%s-%s' % (c, n), {'f.pl': u}, ['-kanji=' + c, '-verbose', 'f'], {}
            yield 'env-%s-%s' % (c, n), {'f.pl': u}, ['f'], {'PTEX_KANJI_ENC': c}
            for i, b in enumerate(damaged(u, i, 20)):
                yield 'broken-%s-%s-%d' % (c, n, i), {'f.pl': b}, ['-kanji=' + c, 'f'], {}
    yield 'crlf-line-number', {'f.pl': b'(FAMILY TEST)\r\n(DESIGNSIZE R 10.0)\r\n)R\r\n'}, ['f'], {}
    yield 'kanji-then-character', {'f.pl': b'(DIRECTION TATE)\n(FAMILY MINCHO)\n(CHARACTER O 306\n(CODINGSCHEME JIS X0208)\n(DESIGNSIZE R 10.0)\n'}, ['f'], {}
