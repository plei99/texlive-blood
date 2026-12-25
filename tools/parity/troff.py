"""MetaPost with `-troff`: what a troff would write is made up here, for a device of `groff` and one of the old ditroff."""
import os
import random

# The release takes the absolute value of an angle and of a place where it means to round them down, so there are no
# negative ones.
SHAPES = ('Dc 300', 'De 400 200', 'Da -100 0 0 -100', 'DA 100 50 30 -80', 'Dl 100 200', 'Dl -30 0 20 5.5 1 1', 'Dp 10 10 20 -20 30 0', 'Dq 10 10 20 0 30 -15', 'D~ 10 10 20 0 30 -15 4 4', 'Da -20 30 40 -10', 'Da 0 77 -77 -1')
CHARS = [(chr(c), c) for c in range(33, 127) if chr(c) not in '"%'] + [('bu', 183), ('em', 208), ('\\-', 177), ('hy', 173)]
GREEK = [('*a', 97), ('*b', 98), ('sr', 214), ('->', 174), ('pl', 43)]
LINES = [('ul', 95), ('sq', 177), ('ob', 250)]


def device(groff):
    """The files of the device."""
    files = {'trfonts.map': 'TR\tTimes-Roman\tptmr8g\nTI\tTimes-Italic\t\tptmri8g\nS\tSymbol\tpsyr\nS1\tMore symbols\tpsyrgo\n'}
    if groff:
        files['DESC'] = '# a comment\nstyles R I B BI\nfonts 4 0 0 S S1\nsizes 1000-10000000 0\nres 72000\nhor 1\nvert 1\nsizescale 1000\nunitwidth 1000\npostpro grops\nfamily T\nother thing\ncharset\nx\n'
        metric, start = '500,%d', 'name %s\ninternalname x\nspacewidth 250\n'
    else:
        files['DESC'] = 'dev x\nres 720\nhor 1\nvert 1\nunitwidth 10\nfonts 4 TR TI S S1\nsizes 6 7 8 9 10 0\ncharset\nab cd\n'
        metric, start = '55', 'name %s\ninternalname 1\n'
    for name, chars in (('TR', CHARS), ('TI', CHARS), ('S', GREEK), ('S1', LINES)):
        s = start % name + ('special\n' if name[0] == 'S' else '') + 'charset\n'
        for n, c in chars:
            s += '%s\t%s\t2\t%s\n' % (n, metric % (c * 7) if '%' in metric else metric, c if c % 3 else '0%o' % c if c % 2 else '0x%x' % c)
            if c == 208:
                s += 'EM\t"\n'
        files[name] = s
    return files


def page(r, groff):
    out = ['p1', 'V%d' % (90000 if groff else 900), 'H%d' % (90000 if groff else 900)]
    big = 100 if groff else 1
    for _ in range(r.randrange(2, 14)):
        k = r.randrange(11)
        if k < 3:
            out.append('s%d' % (r.choice((6, 8, 10, 12)) * (1000 if groff else 1)))
            out.append('f%d' % r.choice((1, 2)))
        if k < 4 and groff:
            out.append('t' + ''.join(r.choice('abcXYZ09.,') for _ in range(r.randrange(1, 9))) + ' H%d' % (90000 + r.randrange(500) * 10))
        elif k == 4:
            out.append('Cbu h%d Cem' % (r.randrange(90) * big))
        elif k == 5:
            out.append('C*a h33 c+ w h%d N%d' % (r.randrange(90) * big, r.randrange(40, 120)))
        elif k == 6:
            out.append('%02dx%02dy%02dz' % tuple(r.randrange(100) for _ in range(3)))
        elif k == 7:
            out.append('v%d h%d' % (r.randrange(-50, 90) * big, r.randrange(-50, 300) * big))
        elif k == 8:
            out.append(r.choice(('x H %d' % (9000 if groff else 9), 'x S 15', 'x S 0', 'x S -7.5', 'x H 0', 'x X nothing', '# note', 'n12 0')))
        elif k == 9:
            out.append(r.choice(SHAPES))
        else:
            out.append('H%d' % ((900 + r.randrange(400)) * big) + ' cA cB')
    return out


def text(groff, seed, pages):
    r = random.Random(seed)
    out = ['x T ps', 'x res %d 1 1' % (72000 if groff else 720), 'x init', 'x font 1 TR', 'x font 2 TI', 'x font 3 S', 'x font 4 S1', 's%d' % (10000 if groff else 10), 'f1']
    for _ in range(pages):
        out += page(r, groff)
    return '\n'.join(out + ['x trailer', 'V1', 'x stop', '']) if seed % 5 else '\n'.join(out)


BROKEN = ('x res 0 1 1', 'x res 720 1 1\nx res 720 1 1', 'x font 1 TR', 'x res 720 1 1\nx font 1 QQ', 'x res 720 1 1\nx font 1 CW', 'p1\nf7', 'x res 720 1 1\nx font 1 TR\nx font 3 S\nf1\ns10\np1\nCzz', 'p1\nuabc',
          'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\nc', 'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\n1', 'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\nDc x', 'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\nDz 1', 'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\nq',
          'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\nDq 1', 'x res 720 1 1\nx font 1 TR\nf1\ns10\np1\nx S 90', '')

# The release calls the macro for lines `D` where it draws and `_D` where it defines it.
PROGRAM = '''def D(expr d) expr q = _D(d) q enddef;
verbatimtex .de XX
.. etex
beginfig(1); %s endfig;
beginfig(2); draw btex a "quoted"
  line etex scaled 2; label(btex b etex, origin); endfig;
end
'''


def cases():
    """Everything the suite tries: a name, the files, the options and the environment."""
    def one(name, groff, out, command='cat x.t'):
        body = PROGRAM % ''.join(' draw btex text %d etex shifted (0,%d);' % (i, 9 * i) for i in range(3))
        files = dict(device(groff), **{'x.t': out, 'x.mp': body})
        return ('troff ' + name, files, ['-troff', '-interaction=nonstopmode', 'x'], {'TROFF': command, 'TRFONTS': '.'})
    for seed in range(40):
        yield one('ditroff %d' % seed, False, text(False, seed, 5))
        yield one('groff %d' % seed, True, text(True, seed, 5))
    yield one('pipes', False, text(False, 3, 5), "sed s/x/y/ | sed -e s/a.b/cd/ | cat x.t")
    yield one('one pipe', False, text(False, 3, 5), 'cat x.t | cat')
    yield one('command fails', False, '', 'cat x.t | false "a b"')
    for i, b in enumerate(BROKEN):
        yield one('broken %d' % i, False, b)
        yield one('broken groff %d' % i, True, b)
    yield one('input', False, text(False, 3, 5), 'cp /dev/stdin y.log')
    bad = dict(device(False), **{'TR': 'name TR\ncharset\nA\tbad\n', 'x.t': 'x res 720 1 1\nx font 1 TR\np1\nf1\ns10\ncA\n', 'x.mp': PROGRAM % ' draw btex text 0 etex;'})
    yield ('troff bad desc', bad, ['-troff', '-interaction=nonstopmode', 'x'], {'TROFF': 'cat x.t', 'TRFONTS': '.'})
