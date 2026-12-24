"""afm2tfm: metric files and encodings of the distribution, every option, and broken input."""
import glob, os
from run import ROOT

DIST = os.path.join(ROOT, 'texlive-release/texmf-dist')
TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/tests/texmf')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


SMALL = '''StartFontMetrics 2.0
FontName Tiny
EncodingScheme AdobeStandardEncoding
ItalicAngle -15.5
IsFixedPitch false
XHeight 450
C 32 ; WX 250 ; N space ; B 0 0 0 0 ;
C 65 ; WX 722 ; WY 0 ; N A ; B 15 0 706 674 ; L V X ;
C 97 ; WX 444 ; N a ; B 37 -10 442 460 ; L e ae ; L y X ;
C 194 ; WX 333 ; N acute ; B 93 507 317 678 ;
C 86 ; WX 722 ; N V ; B 16 -11 697 662 ;
C 200 ; WX 333 ; N dieresis ; B 18 581 315 681 ;
C -1 ; WX 444 ; N aacute ; B 37 -10 442 678 ;
C -1 ; WX 444 ; N adieresis ; B 37 -10 442 681 ;
C 241 ; WX 667 ; N ae ; B 38 -10 632 460 ;
C 251 ; WX 500 ; N germandbls ; B 12 -9 468 683 ;
C 83 ; WX 556 ; N S ; B 42 -14 491 676 ;
KPX A V -135
KPX V a -111
KPX S A 15
KPX a V 5
KPX a nothere 5
KPX nothere a 5
KPX aacute V -20
CC aacute 2 ; PCC a 0 0 ; PCC acute 55 10 ;
CC adieresis 2 ; PCC a 0 0 ; PCC dieresis 55 0 ;
EndFontMetrics
'''


def enc(rules='', fill=None, name='MyEnc', count=256):
    n = ['.notdef'] * 256
    for i, c in enumerate(['A', 'a', 'V', 'S', 'space', 'aacute', 'adieresis', 'germandbls', 'acute']):
        n[i + 60] = c
    n[200] = 'a'
    n[201] = 'a'
    n[5] = 'A'
    for k, v in (fill or {}).items():
        n[k] = v
    return '%% an encoding\n%s\n/%s [\n%s\n] def\n' % (rules, name, '\n'.join('/%s %% %d' % (c, i) for i, c in enumerate(n[:count])))


def cases():
    afms = sorted(glob.glob(DIST + '/fonts/afm/**/*.afm', recursive=True))
    encs = sorted(os.path.basename(p) for p in glob.glob(DIST + '/fonts/enc/dvips/**/*.enc', recursive=True))
    seen = set()
    for p in afms:
        n = os.path.basename(p)[:-4]
        yield 'tfm-%s' % n, {}, [n, 'out/x.tfm'], {}
        d = os.path.dirname(p)
        if [x for x in seen if x[0] == d].__len__() >= 4:
            continue
        seen.add((d, n))
        yield 'vpl-%s' % n, {'out': None}, [n, '-v', 'v', 'out/x.tfm'], {}
        yield 'caps-%s' % n, {}, [n, '-V', 'v.vpl', 'x'], {}
        yield 'ec-%s' % n, {}, [n + '.afm', '-T', 'ec.enc', '-u', '-v', 'v', 'x.y.z'], {}
        yield 'octal-%s' % n, {}, [n, '-O', '-a', '-t', '8r.enc', '-V', 'v'], {}
        yield 'moved-%s' % n, {}, [n, '-s', '.167', '-e', '1.2', '-c', '0.7', '-p', '8r.enc', '-V', 'v', 'q'], {}
    for e in encs:
        yield 'enc-%s' % e, {}, ['ptmr8a', '-T', e, '-v', 'v'], {}
        yield 'enc-out-%s' % e, {}, ['ptmri8a', '-t', e, '-V', 'v'], {}
    t = {'t.afm': SMALL}
    for n, a in {'plain': [], 'list': ['-v', 'l'], 'caps': ['-V', 'l'], 'both': ['-v', 'a', '-v', 'b'], 'strict': ['-u', '-v', 'l'],
                 'strict-caps': ['-u', '-V', 'l'], 'slant': ['-s', '0.3', '-v', 'l'], 'back': ['-s', '-0.3', '-v', 'l'],
                 'wide': ['-e', '2.345', '-V', 'l'], 'narrow': ['-e', '.5', '-v', 'l'], 'bad-e': ['-e', '0.001', '-v', 'l'], 'no-e': ['-e', 'x'],
                 'bad-c': ['-c', '-1', 'x'], 'exp': ['-e', '1e-1', '-v', 'l'], 'empty-e': ['-e', '', 'x'], 'tail': ['-s', '.2x', '-v', 'l'],
                 'nodir': ['-v', 'no/l'], 'nodir-tfm': ['no/l'], 'three': ['a', 'b', 'c'], 'late': ['a', '-O'], 'unknown': ['-q', 'v', 'z'],
                 'vms': ['-/v', 'l', 'z'], 'no-value': ['-v'], 'one-dash': ['-', 'x', 'y'], 'noenc': ['-T', 'nofile.enc', '-v', 'l']}.items():
        yield 'small-%s' % n, t, ['t'] + a, {}
        yield 'small-crlf-%s' % n, {'t.afm': SMALL.replace('\n', '\r\n')}, ['t.afm'] + a, {}
    yield 'mac-lines', {'t.afm': SMALL.replace('\n', '\r')}, ['t', '-v', 'l'], {}
    yield 'nothing', {}, [], {}
    yield 'help', {}, ['--help'], {}
    yield 'help2', {}, ['--help', 'x'], {}
    yield 'version', {}, ['--version'], {}
    yield 'missing', {}, ['nofile'], {}
    yield 'dir', {'d/t.afm': SMALL}, ['d/t', '-v', 'd/u'], {}
    yield 'fixed', {'t.afm': SMALL.replace('IsFixedPitch false', 'IsFixedPitch true')}, ['t', '-v', 'l'], {}
    rules = {'edge': '|| = 200', 'edge-lig': '|| = 39 ; || a =: A ; a || =: V ; a || =:| S', 'edge-twice': '|| = 1 ; || = 2', 'edge-bad': '|| = 256',
             'edge-word': '|| = x', 'edge-edge': '|| || =: a', 'to-edge': 'a V =: ||', 'badop': 'a V =? S', 'few': 'a V', 'many': 'a b c d e f ;',
             'form': 'a b c', 'ops': 'a V =: S ; a S |=: V ; a A |=:> V ; V V =:| S ; V S =:|> S ; V A |=:| S ; S S |=:|> A ; S A |=:|>> S',
             'unkern': 'A {} V ; * {} a ; S {} *', 'unkern-all': '* {} *', 'alike': 'S <> V ; acute <> V ; aacute <> V', 'none': '', 'relig': 'a e =: S ; a e |=: V',
             'nosuch': 'q w =: e ; q {} w ; q <> w'}
    for n, r in rules.items():
        for opt in (['-t'], ['-T'], ['-u', '-T'], ['-p']):
            yield 'rule-%s%s' % (n, ''.join(opt)), {'t.afm': SMALL, 'm.enc': enc('%% LIGKERN %s ;' % r)}, ['t'] + opt + ['m.enc', '-v', 'l'], {}
        yield 'rule-caps-%s' % n, {'t.afm': SMALL, 'm.enc': enc('% LIGKERN ' + r)}, ['t', '-t', 'm.enc', '-V', 'l'], {}
        yield 'rule-tail-%s' % n, {'t.afm': SMALL, 'm.enc': enc() + '% LIGKERN ' + r}, ['t', '-t', 'm.enc', '-v', 'l'], {}
    for n, e in {'short': enc(count=200), 'empty': '', 'noname': '[ /a', 'bare': '/', 'nomark': '/E /a', 'word': '/E [ a', 'long': enc().replace('] def', '/more ] def'),
                 'cut': enc()[:900], 'name': enc(name='A-very-long-name-for-an-encoding-vector')}.items():
        yield 'badenc-%s' % n, {'t.afm': SMALL, 'm.enc': e}, ['t', '-T', 'm.enc', '-v', 'l'], {}
        yield 'badenc-out-%s' % n, {'t.afm': SMALL, 'm.enc': e}, ['t', '-t', 'm.enc', '-v', 'l'], {}
    lines = SMALL.split('\n')
    for i in range(1, len(lines) - 1):
        words = lines[i].split(' ')
        yield 'cut-%d' % i, {'t.afm': '\n'.join(lines[:i])}, ['t', '-v', 'l'], {}
        if 6 <= i <= 10 or i in (17, 24):
            for j in range(1, len(words)):
                for bad in ('', 'zz', ';'):
                    yield 'word-%d-%d-%s' % (i, j, bad), {'t.afm': '\n'.join(lines[:i] + [' '.join(words[:j] + [bad] + words[j + 1:])] + lines[i + 1:])}, ['t', '-v', 'l'], {}
    yield 'longline', {'t.afm': SMALL + 'Comment ' + 'x' * 2000 + '\n'}, ['t', '-v', 'l'], {}
    yield 'latin', {'t.afm': SMALL.replace('N ae', 'N \xe9ae').encode('latin-1')}, ['t', '-v', 'l'], {}
    many = ''.join('C %d ; WX %d ; N c%d ; B %d %d %d %d ;\n' % (i, 100 + 7 * i, i, i, -(i * i % 97), 100 + 9 * i, 300 + i * i % 211) for i in range(256))
    yield 'many-sizes', {'t.afm': SMALL.split('C 32')[0] + many}, ['t', '-v', 'l'], {}
    yield 'dups', {'t.afm': SMALL + 'C 98 ; WX 400 ; N a ; B 1 2 3 4 ;\nC 97 ; WX 401 ; N b ; B 1 2 3 4 ;\nKPX a b 7\n'}, ['t', '-V', 'l'], {}
    for f in sorted(glob.glob(TESTS + '/*.afm')):
        yield 'upstream-' + os.path.basename(f), {'t.afm': read(f)}, ['t', '-v', 'l'], {}
