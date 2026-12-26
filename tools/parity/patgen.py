"""patgen: patterns from made-up word lists, with every kind of letter and mistake, and the command line."""
import random, re

SYL = ['ta', 'ble', 'ca', 'pro', 'gram', 'hy', 'phen', 'na', 'tion', 'o', 'ver', 'ing', 'st', 'ring', 'e', 'la', 'men', 'qui', 'é', 'mü', 'xo']


def words(r, n, odd=0.0, plain=True, weights=False):
    out = []
    for _ in range(n):
        s = [x for x in (r.choice(SYL) for _ in range(r.randint(1, 6))) if not plain or x.isascii()] or ['ab']
        w = ''.join(x + r.choice(['-', '-', '-', '', '*', '.']) for x in s[:-1]) + s[-1]
        if weights and r.random() < .2: w = r.choice('123') + w
        if weights and r.random() < .1: w = re.sub('-', '-%d' % r.randint(2, 9), w, count=1)
        if r.random() < odd: w = r.choice([w + '!', w + ' rest', '', w.upper(), w * 9])
        out.append(w)
    return ('\n'.join(out) + '\n').encode()


def letters(minima, hyphens=''):
    """A translation file with two letters of two bytes each."""
    out = [minima + hyphens] + [' %c %c' % (c, c - 32) for c in range(97, 123)]
    return ('\n'.join(out + ['#é#É##', '#ü#Ü#u"##']) + '\n').encode()


def answers(r, levels=None, longest=4):
    n = levels or r.randint(1, 3)
    out = ['1 %d' % n]
    for _ in range(n):
        a = r.randint(1, longest)
        out += ['%d %d' % (a, min(a + r.randint(0, 3), 9)), '%d %d %d' % (r.randint(1, 3), r.randint(1, 4), r.choice([1, 2, 4, 10]))]
    return '\n'.join(out + [r.choice('yYn')]) + '\n'


def cases():
    for a in ([], ['a', 'b'], ['a', 'b', 'c', 'd', 'e'], ['--help'], ['--version'], ['-bogus']):
        yield 'args-' + '_'.join(a), {}, a, {}
    r = random.Random(1)
    args = ['words', 'old', 'new', 'letters']

    def case(name, w, answer, old=b'', alphabet=b''):
        return name, {'words': w, 'old': old, 'letters': alphabet}, args, {}, answer.encode()
    for i in range(40):
        plain = i % 2 == 0
        alphabet = b'' if i % 4 == 0 else letters(r.choice([' 2 3', ' 1 1', ' 1 2', ' 5 4', '1112']), r.choice(['', '', ' .-*', '  =', ' +']) if i % 5 == 1 else '')
        old = r.choice([b'', b'', b'a1b\n1ca\nn1t\n', b'.ta1b\n2ti\no1.\n3xo4\n'])
        yield case('made-%d' % i, words(r, r.choice([1, 20, 400, 3000]), plain=plain or not alphabet, weights=i % 3 == 0), answers(r), old, alphabet)
    yield case('many', words(r, 20000), answers(r, 3, 3))
    for i in range(8):
        yield case('odd-%d' % i, words(r, 30, odd=.1), answers(r))
    good = words(r, 30)
    ask = '1 1\n1 2\n1 1 1\ny\n'
    yield case('levels-turned', good, '3 1\ny\n')
    yield case('levels-of-old', good, '2 3\n1 2\n1 1 1\n1 2\n1 1 1\nn\n', b'a3b\n1ca\n')
    yield case('answers-wrong', good, 'x\n0 1\n1 77\n 1\n\n1 9 rest\n'.replace('9 rest', '1') + '3 2\n1\n2\n1 0 1\n1 1\n1\n99999999999 1 1\n1 1 1\nY')
    yield case('minima-wrong', good, '0 3\n2 2\n' + ask, alphabet=letters('x3 2'))
    yield case('minima-missing', good, '2 15\n1 1\n' + ask, alphabet=letters(''))
    for name, alphabet in (('hyphens', letters(' 2 3', ' --')), ('twice', letters(' 2 3') + b' a \n'), ('prefix', letters(' 2 3') + '#éx##\n'.encode()),
                           ('start', letters(' 2 3') + b'#\xc3##\n'), ('open', letters(' 2 3') + b'#ab'), ('long', letters(' 2 3') + b'#abcdefghijklmnopq##\n'),
                           ('line', letters(' 2 3') + b'#' + b'a' * 3001 + b'\n'), ('no-letters', b' 2 3\n')):
        yield case('letters-' + name, good, ask, alphabet=alphabet)
    for name, old in (('character', b'a1b\na!b\n'), ('edge', b'a1.b\n'), ('edges', b'.a1b.\n.1a\n'), ('empty-lines', b'\n\na1b\n\n'), ('space', b'a1b rest\n'),
                      ('form', '1éa\n'.encode()), ('form-cut', b'1\xc3a\n'), ('no-end', b'a1b')):
        yield case('old-' + name, good, ask, old, letters(' 2 3') if 'form' in name else b'')
    for name, w in (('long', b'a' * 48 + b'\n' + b'b' * 49 + b'\n'), ('line', b'a' + b' ' * 2999 + b'\nb' + b' ' * 3000 + b'\n'), ('no-end', b'ta-ble'), ('none', b''),
                    ('weights', b'3ta-ble\n1\nca-ble\n2\n\nca-b-5le\n10ab-cd\n')):
        yield case('words-' + name, w, ask)
