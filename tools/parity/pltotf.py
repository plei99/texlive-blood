"""PLtoTF: the lists TFtoPL makes, and lists with all kinds of mistakes."""
import random
from fonts import *

WORDS = '''( ) ) ( ((  (COMMENT x) (LABEL C a) (STOP) (SKIP D 3) (SKIP D 200) (KRN C b R 0.5) (LIG C a C b) (/LIG/>> C a C b) (LIG/ O 1 O 300) R D O H C F
R\\ 2048 R\\ 2047.9999999 R\\ -1.5 R\\ +-+3.25 D\\ 256 O\\ 777 H\\ FFF H\\ fe F\\ MRR F\\ BIC F\\ XYZ O\\ 777777777777 (CHARWD R 0) (CHARWD R -3) (CHARHT R 17)
(NEXTLARGER C a) (VARCHAR (TOP C a) (REP C b)) (VARCHAR (REP O 377)(MAP C x)) (NOSUCHNAME) (AVERYLONGPROPERTYNAMEINDEED 3) (FACE F MIE) (HEADER D 18 O 7) (HEADER D 5 H 1)
(HEADER D 250 H 1) (PARAMETER D 0 R 1) (PARAMETER D 255 R 1) (FONTDIMEN (SLANT R 0.25) (SPACE R 0.33) (AXISHEIGHT R 1)) (DESIGNSIZE R 0.5) (DESIGNUNITS D 0) (DESIGNUNITS D 18)
(DESIGNUNITS R 1000.0) (SEVENBITSAFEFLAG TRUE) (SEVENBITSAFEFLAG X) (BOUNDARYCHAR C a) (CHECKSUM O 123) (CHECKSUM D 1) (FAMILY a_name_that_is_longer_than_twenty) (CODINGSCHEME x)
(CHARACTER C a) (CHARACTER C a (CHARWD R 0.5)) (CHARACTER O 200 (CHARWD R 0.5) (CHARHT R 0.4)) junk junk \t \x01 \xe9 %'''.split()


def lists(program, names, option=()):
    for p in names:
        yield os.path.basename(p), release(program, {'f' + os.path.splitext(p)[1]: read(p)}, list(option) + ['f'])


def muddled(text, seed, n, words=WORDS):
    """Copies of a list with lines dropped, doubled, moved and changed."""
    r = random.Random(seed)
    lines = text.decode('latin-1').split('\n')
    for i in range(n):
        s = list(lines)
        for _ in range(r.choice((1, 1, 2, 4, 9))):
            k = r.randrange(max(1, len(s) if i % 2 else min(60, len(s))))
            do = r.randrange(5)
            if not s:
                break
            if do == 0:
                del s[k]
            elif do == 1:
                s.insert(k, s[r.randrange(len(s))])
            elif do == 2:
                w = s[k].split(' ')
                w[r.randrange(len(w))] = r.choice(words).replace('\\ ', ' ')
                s[k] = ' '.join(w)
            else:
                s.insert(k, '   ' * r.randrange(3) + r.choice(words))
        t = '\n'.join(s)
        yield (t[:r.randrange(len(t) + 1)] if i % 12 == 11 else t).encode('latin-1')


def cases():
    for n, t in lists('tftopl', pick('tfm/**/*.tfm', 200)):
        yield 'font-' + n, {'f.pl': t}, ['f'], {}
    few = [pick('tfm/**/%s.tfm' % n, 1)[0] for n in ('cmr10', 'cmex10', 'cmsy10', 'cmtt10', 'ptmr8t')]
    for k, (n, t) in enumerate(lists('tftopl', few)):
        yield 'verbose-' + n, {'f.pl': t}, ['-verbose', 'f.pl', 'g'], {}
        yield 'line-' + n, {'f.pl': t.replace(b'\n', b'')}, ['f.pl', 'g'], {}
        yield 'crlf-' + n, {'f.pl': t.replace(b'\n', b'\r\n')}, ['f.pl', 'g.x'], {}
        yield 'flat-' + n, {'f.pl': t.replace(b'   ', b' ')}, ['f.pl'], {}
        for i, b in enumerate(muddled(t, k, 150)):
            yield 'bad-%s-%d' % (n, i), {'f.pl': b}, ['f'], {}
    units = '(DESIGNUNITS D 18)(CHARACTER C a (CHARWD R 9)(CHARHT R 300))(CHARACTER C b (CHARWD R -1)(CHARIC R -300))(FONTDIMEN(SLANT R -0.25)(QUAD R 18))'
    many = ''.join('(CHARACTER O %o (CHARWD R 0.%d)(CHARHT R 0.%d)(CHARDP R 0.%d)(CHARIC R 0.%d))' % (i, 100 + i, 100 + i * i % 77, 999 - i, 500 + i * 7) for i in range(256))
    far = '(LIGTABLE ' + ''.join('(LABEL O %o)(KRN O %o R 0.%d)(LIG O 1 O 2)(STOP)' % (i, i, i + 1) for i in range(200)) + '(LABEL BOUNDARYCHAR)(KRN C a R 1)(STOP))'
    loop = '(LIGTABLE (LABEL C a)(/LIG C b C a)(LABEL C b)(LIG/ C a C b)(STOP)(LABEL C c)(/LIG/ C c C c)(STOP))'
    ring = ''.join('(CHARACTER C %s (NEXTLARGER C %s))' % tuple(x) for x in ('ab', 'bc', 'ca'))
    for n, t in (('units', units), ('many', many), ('far', many + far), ('farther', many + '(BOUNDARYCHAR C a)' + far), ('loop', loop), ('ring', ring), ('empty', ''), ('blank', '\n\n'), ('paren', ')')):
        yield 'text-' + n, {'f.pl': t}, ['f'], {}
        yield 'text-lines-' + n, {'f.pl': t.replace(')(', ')\n(') + '\n'}, ['f'], {}
    for a in ([], ['a', 'b', 'c'], ['--help'], ['--version'], ['-foo', 'x'], ['-verb', 'nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
