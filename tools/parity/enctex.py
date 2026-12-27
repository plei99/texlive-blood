#!/usr/bin/env python3
"""encTeX (`-enc`) in tex, etex and pdftex against the release: terminal, log, \\write files, DVI and PDF.

`python3 tools/parity/enctex.py [-k SUBSTRING] [-v] [--bin DIR] [--random N] [--first SEED]` ignores the numbers that may
differ, "words of memory out of" and "still untouched". The random documents use few different bytes, so that their sequences begin alike, end
early and run into the ends of lines.
"""
import argparse, difflib, os, random, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from run import launch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BIN = os.path.join(ROOT, 'texlive-release/bin')
RELEASE = os.path.join(BIN, 'universal-darwin')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'C', 'TEXFORMATS': '.:'}
PRE = '\\catcode`\\{=1 \\catcode`\\}=2 \\catcode`\\#=6 \\catcode`\\^=7 \\catcode`\\_=8 \\catcode`\\%=14 \\font\\tenrm=cmr10 \\tenrm\n'
FONT = '\\hsize=200pt \\vsize=300pt \\parindent=0pt \\hbadness=10000 \\maxdepth=4pt \\output={\\shipout\\box255 }\n'
SHOW = '\\tracingonline=1 \\showboxbreadth=99 \\showboxdepth=99 \\errorcontextlines=9\n'
UTF = r"""\mubyte ^^e1 ^^c3^^a1\endmubyte
\mubyte ^^e9 ^^c3^^a9\endmubyte
\mubyte \alpha ^^ce^^b1\endmubyte
\mubyte \beta ^^ce^^b2\endmubyte
\catcode`\^^e1=11 \catcode`\^^e9=11 \lccode`\^^e1=`\^^e1
\def\alpha{<A>}\def\beta{<B>}
"""
ON = '\\mubytein=1 \\mubyteout=3 \\mubytelog=1 \\specialout=2\n'

HAND = {
    'primitives': r'\show\mubyte \show\endmubyte \show\noconvert \showthe\mubytein \showthe\mubyteout \showthe\mubytelog \showthe\specialout \show\mubytein \show\xordcode \showthe\xordcode65 \showthe\xchrcode65 \showthe\xprncode65 \showthe\xprncode200 \let\n\noconvert \show\n \meaning\mubyte',
    'letters': UTF + ON + '\\message{á é α β}\\def\\x{á é α β}\\show\\x á α é β\\par',
    'off': UTF + '\\message{á é α β}\\def\\x{á é α β}\\show\\x á α é β\\par',
    'only-in': UTF + '\\mubytein=1 \\message{á é α β}\\def\\x{á é α β}\\show\\x á α é β\\par',
    'negative': UTF + '\\mubytein=-1 \\mubyteout=-1 \\mubytelog=-1 \\specialout=-1 \\message{á é α β}\\def\\xáé{á é α β}\\show\\xáé á α é β\\par \\shipout\\hbox{\\special{áα}}',
    'names': UTF + ON + '\\def\\á{one}\\def\\ábcé{two}\\def\\xáb{three}\\show\\á \\show\\ábcé \\show\\xáb \\α \\xαb \\ábα\\β \\á\\é \\xáb\\undefinedá \\csname xáb\\endcsname',
    'name-ends': UTF + ON + '\\def\\xá{1}\\xá\n\\xáé\n\\á\n\\α\n\\x\n\\\nα\né\n',
    'carets': UTF + ON + '\\def\\x^^c3^^a1{1}\\show\\x^^c3^^a1 ^^c3^^a1 \\^^c3^^a1 \\a^^c3^^a1b \\a^^62^^c3^^a9 ^^ce^^b1 \\x^^ce^^b1 é^^5cá \\^^41 \\^^5e^5e41 \\ab^^63é ^^c3á',
    'half-carets': UTF + ON + 'x^^c3 ^^a1 \\^^c3 \\b^^c3 \\b^^ce^^b3 ^^ce^^b3 \\mubyte\\par ^^ce^^b3\\endmubyte ^^ce^^b3x \\b^^ce^^b3',
    'number': UTF + ON + r"""\mubyte\one #1 AB\endmubyte \mubyte\two #2 CD\endmubyte \mubyte\none #0 EF\endmubyte \mubyte\all #99 GH\endmubyte \mubyte\minus #-3 IJ\endmubyte
\def\one{(1)}\def\two{(2)}\def\none{(0)}\def\all{(9)}\def\minus{(m)}\message{xABAB CDCDCD EFEF}
AB
CDCD
\message{EFEFAB GHAB
 CD IJIJ ABCD}\message{IJ}
IJ
GH AB CD
xABy\ABz \xCD \xCDé \EF""",
    'number-units': UTF + ON + '\\mubyte\\q #2 ZZ\\endmubyte \\def\\q{q}\\message{ZZZZZZ}',
    'only-input': UTF + ON + '\\mubyte\\i _XY\\endmubyte \\mubyte\\o __PQ\\endmubyte \\mubyte I _IJ\\endmubyte \\mubyte O __OP\\endmubyte\\def\\i{i}\\def\\o{o}\\immediate\\write16{XY PQ \\i\\o I O IJ OP \\noconvert\\i\\noconvert\\o\\noconvert O}\\message{XY PQ IJ O OP}',
    'relax': UTF + ON + '\\mubyte\\r\\relax QR\\endmubyte \\mubyte\\s\\relax\\endmubyte \\def\\r{(r)}\\def\\s{(s)}\\immediate\\write16{QR \\r\\s x}\\message{\\r\\s}\\mubyte\\r QR\\endmubyte\\immediate\\write16{QR \\r x}\\mubyte\\r\\endmubyte',
    'clear': UTF + ON + '\\mubyte ^^e1 ^^e1\\endmubyte \\message{á}\\mubyte ^^c3 ^^c3\\endmubyte \\message{áé}\\mubyte\\alpha\\endmubyte \\message{α}\\mubyte ^^e9 _^^e9\\endmubyte \\mubyte ^^e9 __^^e9\\endmubyte \\mubyte ^^e9 __\\endmubyte \\immediate\\write16{\\alpha é}\\mubyte ^^ce _^^ce\\endmubyte α',
    'extend': UTF + ON + '\\mubyte A x\\endmubyte \\mubyte B xy\\endmubyte \\mubyte C xyz\\endmubyte \\mubyte D xw\\endmubyte \\mubyte E xyzvv\\endmubyte \\immediate\\write16{x xy xyz xyzv xyzvv xw xx xyy xyzz xwx A B C D E}\\mubyte F xyz\\endmubyte \\mubyte G x\\endmubyte \\message{x xy xyz xyzvv xyzv}\\mubyte x x\\endmubyte \\message{x xy xyz xyzvv xyzv}',
    'shorter': UTF + ON + '\\mubyte A xyz\\endmubyte \\mubyte B xy\\endmubyte \\mubyte C x\\endmubyte \\message{x xy xyz xyy xy}\n\\message{x\nxy\nxyz\nxyzz}',
    'errors': UTF + ON + '\\mubyte\n\\mubyte A bc \\relax d\\endmubyte \\mubyte \\x \\endmubyte \\mubyte\\x _\\endmubyte \\mubyte \\x #q\\endmubyte \\endmubyte \\noconvert\\noconvert x \\csname a\\endmubyte \\endcsname \\mubyte \\x a\\undefined b\\endmubyte',
    'expand': UTF + ON + '\\def\\b{^^c4^^8d}\\mubyte ^^b9 \\b\\endmubyte \\message{č}\\immediate\\write16{^^b9 č}\\def\\e{\\endmubyte}\\mubyte\\ccaron _\\b\\b\\e \\def\\ccaron{(cc)}\\message{čč}',
    'end-line': UTF + ON + '\\mubyte\\nl ^^M\\endmubyte \\def\\nl{\\message{line}}\nabc\n\nde\n\\mubyte\\nle ^^Mxy\\endmubyte \\def\\nle{\\message{linexy}}\nxyz\nxz\n x\n\\mubyte\\nlp #0^^Mq\\endmubyte \\def\\nlp{\\message{q}}\nqq\nq\n\\endlinechar=-1 \nxy\nq\n\\endlinechar=300 xy\nq',
    'end-line-keep': UTF + ON + '\\mubyte\\keep #1^^M\\endmubyte \\def\\keep{\\message{k}}\nabc\n\nde\n\\mubyte\\keepb #0^^Mab\\endmubyte \\def\\keepb{\\message{kab}}\nabab\nxab\n',
    'comment': UTF + ON + 'á% α é\nα%\n%α\n\\catcode`\\á=14 áxx\nyy\\catcode`\\é=5 é zz\nw\\catcode`\\^^e9=9 é\\catcode`\\^^e9=15 é\\catcode`\\^^e9=13 \\defé{active}é\\showé\\catcode`\\^^e9=7 éé41',
    'categories': UTF + ON + '\\catcode`\\^^e9=0 \\def\\x{y}éx é á éáb \\catcode`\\^^e9=1 \\defé#1{y}\\hboxéz}\\catcode`\\^^e9=10 é  é a é\n\\catcode`\\^^e9=4 é\\catcode`\\^^e9=3 éxé\\catcode`\\^^e9=6 \\def\\y éé1{}\\show\\y',
    'write': UTF + ON + '\\immediate\\openout3=w \\def\\x{á\\alpha}\\immediate\\write3{á é α \\alpha \\noconvert\\alpha x\\beta\\noconvert\\x \\x \\noconvert á y}\\count1=-3 \\loopall',
    'write-late': UTF + ON + '\\openout3=w \\write3{á α \\alpha}\\mubyteout=1 \\write3{á α \\alpha}\\mubyteout=2 \\write3{á α \\alpha}\\mubyteout=0 \\write3{á α \\alpha}\\mubyteout=-1 \\write3{á α \\alpha}\\mubyteout=-2 \\write3{á α \\alpha}\\mubyteout=-3 \\write3{á α \\alpha}\\mubyteout=70 \\write3{á α \\alpha}\\mubyteout=-80 \\write3{α\\alpha}\\mubyteout=900 \\write3{α\\alpha}x\\par\\mubyteout=3 \\write-1{á\\alpha}\\write16{é\\beta}\\setbox0=\\hbox{\\write3{á\\alpha}\\openout4 q\\closeout4 \\special{áα}}\\showbox0',
    'special': UTF + ON + ' '.join('\\specialout=%d \\mubyteout=%d \\special{á α \\alpha\\noconvert\\alpha \\noconvert á^^e9}' % (s, m) for s in (-1, 0, 1, 2, 3, 4) for m in (-2, -1, 0, 1, 2, 3)) + 'x\\par',
    'special-xchr': UTF + ON + '\\xchrcode`\\^^e1=`\\@ \\xchrcode`A=`B \\xprncode`\\^^e9=1 ' + ' '.join('\\specialout=%d \\special{Aáé}' % s for s in (0, 1, 2, 3)) + '\\message{Aáé}\\immediate\\write16{Aáé}x\\par',
    'xord': UTF + ON + '\\xordcode`\\Q=`\\R \\xordcode`\\^^c3=`\\Z\nQR á\\message{Q á}\\xordcode`Q=`Q\nQR\\xordcode300=2 \\xordcode1=300 \\xprncode1=7 \\showthe\\xprncode1 \\xprncode`\\a=0 \\message{abc}',
    'log': UTF + ON + ''.join('\\mubytelog=%d \\message{á α}\\def\\áx{é α}\\show\\áx \\undefinedé \\immediate\\write16{á α}\\immediate\\write-1{áα}' % n for n in (-1, 0, 1, 2)),
    'message': UTF + ON + '\\message{á \\alpha \\noconvert á \\noconvert\\noconvert é}\\errmessage{á \\noconvert á α}\\errhelp{á α}\\errmessage{é}\\newlinechar=`\\^^c3 \\message{^^c3 x\\noconvert^^c3á}\\newlinechar=`\\^^e1 \\message{á}\\immediate\\write16{aáb\\noconvert áé}',
    'trace': UTF + ON + '\\tracingall \\def\\á#1α{#1é\\alpha}\\á xéα \\let\\c=á \\show\\c \\show á \\uppercase{á}\\string\\á \\meaning\\á \\toks0{áα}\\showthe\\toks0 á\\alpha',
    'contexts': UTF + ON + '\\errorcontextlines=20 \\def\\á{α \\bad é}éαéα \\á αéáé \\def\\q#1{\\bad #1}\\q{á é α}ééé \\mubytein=0 é \\bad é \\mubytein=1 \\mubytelog=0 é \\bad éα\\par',
    'long-context': UTF + ON + 'áéα' * 30 + '\\bad' + 'áéα' * 30,
    'file': UTF + ON + '\\input inc \\openin5=inc \\read5 to\\x \\show\\x \\read5 to \\á \\show\\á á',
    'scantokens': UTF + ON + '\\toks0{\\x}\\ifx\\scantokens\\undefined\\else\\scantokens{áα^^c3^^a1\\á}\\everyeof{\\noexpand}\\edef\\z{\\scantokens{é\\alpha}}\\show\\z\\showtokens{áα}\\detokenize{áα\\á}\\readline5 to\\x\\fi',
    'outer': UTF + ON + '\\outer\\def\\alpha{o}\\def\\y{α}\\def\\z#1{}\\z α \\iffalse α \\fi x\\immediate\\write16{α\\noexpand\\alpha}',
    'groups': UTF + ON + '{\\mubytein=0 \\global\\mubytelog=0 á\\message{á}}á\\message{á}{\\mubyte Q á\\endmubyte}\\message{áQ}\\global\\mubyte R é\\endmubyte',
    'conditions': UTF + ON + '\\immediate\\write16{\\ifx\\alpha\\relax yes\\else no\\fi \\if\\alpha\\beta s\\else d\\fi \\csname alpha\\endcsname \\expandafter\\noexpand\\csname alpha\\endcsname \\iffalse \\alpha \\else \\alpha \\fi \\number\\count1\\alpha \\romannumeral3\\alpha}\\iffalse á α \\if \\else é\\fi',
    'ligatures': UTF + ON + '\\mubyte\\ff ff\\endmubyte \\def\\ff{[ff]}difficult offáfi fi\\/ff fff ffff\\par \\mubyte f fi\\endmubyte fi ffi fil fif\\par',
    'fast-text': UTF + ON + '\\def\\t{abc def ghi }abc def α ghi é jkl á mno\nqwe rty uio ' + 'word áword woráé wéd ' * 12 + '\n\\hbox{' + 'some textα' * 9 + '}\\par',
    'dump-memory': UTF + '\\showbox99 \\tracingstats=2 x\\par',
    'write18': UTF + ON + '\\immediate\\write18{echo á α \\alpha\\noconvert\\alpha}\\write18{echo é\\alpha}x\\par',
    'strings': UTF + ON + ''.join('\\mubyte\\n%s __<%s>\\endmubyte ' % (chr(97 + k % 26) * (1 + k // 26), 'z' * k) for k in range(60)) + '\\immediate\\write16{\\na\\nb\\nzz\\naa x\\nccc}\\tracingstats=1',
    'one-byte': UTF + ON + '\\mubyte A a\\endmubyte \\message{aA}\\mubyte ab _b\\endmubyte \\mubyte \\b c\\endmubyte \\def\\b{B}\\message{c\\c\\cc}\\mubyte \\relax ~\\endmubyte ~a',
    'characters-of-messages': UTF + ON + '\\tracingcommands=2 \\mubyte ( __<open>\\endmubyte \\mubyte ) __<close>\\endmubyte \\mubyte * __<star>\\endmubyte \\immediate\\write-1{x\\noconvert}á\\input inc \\par',
    'escape-in-sequence': UTF + ON + '{\\catcode`\\/=0 /catcode`/\\=12 /global/mubyte/bs \\x/endmubyte /global/mubyte/bt \\/endmubyte /global/def/bs{/message{bs}}/global/def/bt{/message{bt}}/message{\\x \\y}}\\par \\x \\xy \\\\',
}
INPUTS = {'inc.tex': 'first áα é\n\\message{α}\\á é^^c3^^a1\nlast α'}


def loop(text):
    return text.replace('\\count1=-3 \\loopall', ''.join('\\mubyteout=%d \\immediate\\write3{á é α \\alpha x\\beta\\x \\noconvert\\alpha}' % n for n in (-3, -2, -1, 0, 1, 2, 3, 4)))


def rand(seed):
    """A document in which few bytes make many sequences."""
    r = random.Random(seed)
    alphabet = r.choice(['abc', 'ab', 'áé', 'aáb', 'abcdx', 'αβa'])
    raw = [c for c in dict.fromkeys(alphabet.encode())]
    byte = lambda c: chr(c) if 97 <= c < 123 else '^^%02x' % c
    names = ['\\na', '\\nb', '\\nc', '\\' + chr(raw[0]) if raw[0] < 128 else '\\nd', '\\par', '\\n' + chr(97 + seed % 26)]
    seq = lambda lo=1, hi=4: ''.join(byte(r.choice(raw)) for _ in range(r.randint(lo, hi)))

    def mubyte():
        if r.random() < .4:
            token = byte(r.choice(raw + [0xe1, 0xe9, 66, 67]))
            how = r.choice([' ', ' ', ' ', ' _', ' __'])
            text = byte(int(token[2:], 16) if token[0] == '^' else ord(token)) if r.random() < .12 else seq()
        else:
            token = r.choice(names)
            how = r.choice([' ', ' ', ' _', ' __', '\\relax ', '#%d ' % r.choice([-1, 0, 0, 1, 1, 2, 3, 7, 50, 60])])
            text = seq() if r.random() < .93 else ''
        if r.random() < .1:
            text = '^^M' + text
        return '\\mubyte%s%s%s\\endmubyte' % (token if token[0] == '\\' else ' ' + token, how, text)

    def text(n=12):
        out = []
        for _ in range(r.randint(1, n)):
            k = r.random()
            if k < .62:
                out.append(''.join(r.choice(alphabet) for _ in range(r.randint(1, 6))))
            elif k < .72:
                out.append(byte(r.choice(raw)))
            elif k < .82:
                out.append(r.choice(names) + r.choice([' ', '', '{}']))
            elif k < .88:
                out.append('\\noconvert ')
            else:
                out.append(' ')
        return ''.join(out).replace('\\par', ' ')

    def setting():
        return '\\%s=%d ' % r.choice([('mubytein', r.choice([1, 1, 1, 0, -1])), ('mubyteout', r.randint(-3, 4)), ('mubytelog', r.choice([-1, 0, 1, 1])), ('specialout', r.randint(-1, 4)),
                                      ('endlinechar', r.choice([13, 13, -1, raw[0], raw[-1]])), ('newlinechar', r.choice([-1, raw[0], raw[-1], 10])), ('escapechar', r.choice([92, 92, -1, raw[0]]))])

    def command():
        k = r.randrange(17)
        if k < 3:
            return mubyte()
        if k < 5:
            return setting()
        return [lambda: text(30), lambda: '\\message{%s}' % text(), lambda: '\\immediate\\write%d{%s}' % (r.choice([16, 3, -1]), text()), lambda: '\\write%d{%s}' % (r.choice([16, 3]), text()),
                lambda: '\\special{%s}' % text(), lambda: '\\def\\x{%s}\\show\\x ' % text(), lambda: '\\%s ' % text(2).strip('\\ {}'), lambda: '\\hbox{%s}' % text(), lambda: '\\undefined%s' % text(3),
                lambda: '\\catcode`\\%s=%d ' % (byte(r.choice(raw)), r.choice([11, 11, 11, 12, 13, 13, 7, 10, 9])), lambda: text(8) + '\n' + text(8) + '\n', lambda: '\\errmessage{%s}' % text(5)][k - 5]()
    head = ''.join('\\catcode`\\%s=11 ' % byte(c) for c in raw if c > 127 and r.random() < .5)
    if r.random() < .15:
        head += '\\tracingcommands=2 \\tracingmacros=2 \\tracingonline=1 '
    head += '\\def\\na{A}\\def\\nb{\\nc B}\\def\\nc{C}\\let\\nd=x\\immediate\\openout3=out \\mubytein=1 \\mubyteout=%d \\mubytelog=%d \\specialout=%d\n' % (r.randint(-2, 3), r.randint(0, 1), r.randint(0, 3))
    body = [mubyte() for _ in range(r.randint(1, 6))] + [command() for _ in range(r.randint(8, 30))]
    return head + '\n'.join(body) + '\n\\endlinechar=13 \\mubytein=0\n\\par'


def all_cases(count, first):
    """Name, program, files, runs (arguments and standard input)."""
    run = ['-ini', '-enc', '-interaction=nonstopmode', 'doc.tex']
    end = '\n\\end\n'
    for name, text in HAND.items():
        doc = dict(INPUTS, **{'doc.tex': PRE + FONT + SHOW + loop(text) + end})
        yield 'tex-' + name, 'tex', doc, [(run, b'')]
        yield 'etex-' + name, 'etex', doc, [(['-etex', '-file-line-error'] + run, b'')]
        yield 'pdftex-' + name, 'pdftex', dict(doc, **{'doc.tex': '\\pdfoutput=1 ' + doc['doc.tex']}), [(['-etex', '-shell-escape'] + run, b'')]
        base = dict(INPUTS, **{'base.tex': PRE + FONT + SHOW + UTF + ON + '\\dump\n', 'doc.tex': loop(text) + end})
        yield 'format-' + name, 'pdftex', base, [(['-ini', '-enc', '-etex', '-interaction=nonstopmode', 'base.tex'], b''), (['-fmt=base', '-interaction=nonstopmode', 'doc.tex'], b'')]
    base = {'base.tex': PRE + FONT + SHOW + UTF + ON + '\\dump\n', 'doc.tex': 'á α \\message{á α}\\immediate\\write16{\\alpha á}\\undefinedé' + end, 'again.tex': '\\mubyte Q q\\endmubyte \\message{áq}\\dump\n'}
    make, use = (['-ini', '-enc', '-interaction=nonstopmode', 'base.tex'], b''), ['-interaction=nonstopmode', 'doc.tex']
    for prog in ('tex', 'pdftex'):
        yield prog + '-ini-on-format', prog, base, [make, (['-ini', '-interaction=nonstopmode', '-jobname=next', '&base', 'again.tex'], b''), (['-fmt=next'] + use, b'')]
        yield prog + '-ini-enc-on-format', prog, base, [make, (['-ini', '-enc', '-interaction=nonstopmode', '-jobname=next', '&base', 'again.tex'], b''), (['-fmt=next'] + use, b'')]
        yield prog + '-enc-on-plain-format', prog, base, [(['-ini', '-interaction=nonstopmode', 'base.tex'], b''), (['-ini', '-enc', '-interaction=nonstopmode', '-jobname=next', '&base', 'again.tex'], b''), (['-fmt=next'] + use, b'')]
        yield prog + '-enc-without-ini', prog, base, [make, (['-enc', '-fmt=base'] + use, b'')]
        yield prog + '-mltex', prog, base, [(['-mltex'] + make[0], b''), (['-fmt=base'] + use, b'')]
        for tcx in ('il2-pl', 'cp227', 'natural', 'empty', 'il1-t1'):
            yield '%s-tcx-%s' % (prog, tcx), prog, base, [(['-translate-file=' + tcx] + make[0], b''), (['-fmt=base'] + use, b''), (['-fmt=base', '-translate-file=' + tcx] + use, b'')]
            yield '%s-tcx-later-%s' % (prog, tcx), prog, base, [make, (['-fmt=base', '-translate-file=' + tcx] + use, b'')]
        for name, typed in (('typed', 'á α \\bad é\nI\\undefined α\nh\nIá\ni\nxé\n\n2\n\\end\n'), ('typed-read', '\\read16 to\\x\ná α\n\\show\\x\n\n\\end\n'), ('typed-delete', '\\bad áéαá\n1\n2\n\nH\n\\message{α}\n\\end\n'), ('typed-end', '\\bad α')):
            yield prog + '-' + name, prog, base, [make, (['-fmt=base'], ('\\relax ' + typed).encode())]
        yield prog + '-command-line', prog, base, [make, (['-fmt=base', '-interaction=nonstopmode', '\\message{á α} á α \\bad é\\end'], b'')]
    for seed in range(first, first + count):
        prog = ('tex', 'etex', 'pdftex')[seed % 3]
        yield 'random-%d' % seed, prog, {'doc.tex': PRE + FONT + rand(seed) + end}, [((['-etex'] if seed % 2 and prog != 'tex' else []) + run, b'')]


CZECH = 'Příliš žluťoučký kůň úpěl ďábelské ódy. Vánoční šňůra, čtvrťák – „uvozovky“ a ještě něco: Škoda, že účet není zaplacen; přesto řeřicha roste.'
SLOVAK = 'Kŕdeľ šťastných ďatľov učí pri ústí Váhu mĺkveho koňa obhrýzať kôru a žrať čerstvé mäso.'
POLISH = 'Zażółć gęślą jaźń. Pchnąć w tę łódź jeża lub ośm skrzyń fig – źdźbło trawy, ŻÓŁĆ i ĆMA; ,,cudzysłów\'\' oraz ~w tekście.'
OPMAC = r'''\input opmac
\chyph \hyperlinks\Blue\Blue \outlines2 \insertoutline{Obsah} \typosize[11/13]
\tit Zkušební příspěvek

\sec Obsah
\maketoc
\chap Úvodní část
\sec[uvod] Žluťoučký kůň
%s\fnote{Poznámka pod čarou: šňůra.} Viz stranu~\pgref[uvod] a~sekci~\ref[uvod].
\begitems \style n
* první položka \ii příklad,čaj
* druhá: \url{http://example.org/~q_x}
\enditems
\begtt
\def\příkaz#1{žluťoučký $x_1$ #1}
\endtt
\secc Tabulka a vzorec
\table{|l|c|r|}{\crl á & č & ř \cr \crli Žluť & 1 & 2 \crl}
$$ \sum_{i=1}^n i = {n(n+1)\over2} \eqmark $$
%s
\label[konec]\wlabel{x} \cite[kniha]
\sec Rejstřík
\begmulti 2 \makeindex \endmulti
\sec Literatura
\bib[kniha] {\it Olšák P.} TeXbook naruby.
\message{Hotovo: žluťoučký kůň \undefinedčř}
\bye
'''


def installed_cases():
    """Documents for the formats that a whole installation makes with -enc."""
    long = lambda *t: '\n\n'.join(' '.join(random.Random(k).sample((' '.join(t)).split(), len(' '.join(t).split()))) for k in range(60))
    sources = '\\immediate\\openout3=out \\immediate\\write3{%s \\alpha\\par}\\write3{%s}\\message{%s}\\showbox0 \\undefined%s \\catcode`\\~=12 ~α €漢 '
    for prog in ('csplain', 'pdfcsplain'):
        yield prog + '-text', prog, {'doc.tex': '\\chyph ' + long(CZECH, SLOVAK) + '\n\\bye\n'}, 1
        yield prog + '-trace', prog, {'doc.tex': '\\shyph \\tracingall\\tracingstats=1 \\nonstopmode ' + CZECH + '\n\n' + sources % (CZECH, SLOVAK, CZECH, 'řek') + '\\bye\n'}, 1
        yield prog + '-opmac', prog, {'doc.tex': OPMAC % (CZECH, long(CZECH))}, 3
        yield prog + '-fonts', prog, {'doc.tex': '\\input lmfonts \\chyph ' + CZECH + ' {\\bf ' + CZECH + '} {\\it ' + SLOVAK + '}\\par \\input cavantga ' + CZECH + '\\input t1code \\input ctimes \\rm ' + CZECH + ' ñ ß æ œ × ± § \\bye\n'}, 1
    yield 'utf8mex-text', 'utf8mex', {'doc.tex': long(POLISH) + '\n\\bye\n'}, 1
    yield 'utf8mex-trace', 'utf8mex', {'doc.tex': '\\tracingall\\tracingstats=1 \\nonstopmode ' + POLISH + '\n\n' + sources % (POLISH, POLISH, POLISH, 'ół') + '\\bye\n'}, 1
    yield 'utf8mex-prefix', 'utf8mex', {'doc.tex': '\\prefixing /za/z/o/l/c /ge/sl/a\\nonprefixing \\MeX\\ \\def\\łódź{łódka}\\łódź \\show\\łódź $a\\leq b\\over c$ {\\bf ' + POLISH + '}\\bye\n'}, 1


def check_installed(root, bins, o):
    """Makes the formats with both programs and compares what they say, then the documents."""
    ini = {'csplain': ['-etex', '-enc', 'csplain-utf8.ini'], 'pdfcsplain': ['-etex', '-enc', 'csplain-utf8.ini'], 'utf8mex': ['-enc', '*utf8mex.ini']}
    bad = count = 0
    with tempfile.TemporaryDirectory() as top:
        for d in bins:
            os.makedirs(top + d)
        for f, args in ini.items():
            files = [go(d, 'pdftex', {}, [(['-ini', '-interaction=nonstopmode', '-jobname=' + f, '-progname=' + f] + args, b'')], keep=top + d) for d in bins]
            count += 1
            bad += show_differences(f + ' format', *files, o)
        for name, f, files, times in installed_cases():
            if o.k in name:
                count += 1
                bad += show_differences(name, *(go(d, 'pdftex', files, [(['-fmt=' + f, '-interaction=nonstopmode', 'doc.tex'], b'')] * times, formats=top + d) for d in bins), o)
    print('%d formats and documents of %s, %d differ' % (count, root, bad))
    return bad


def go(bin_dir, prog, files, runs, keep=None, formats=''):
    with tempfile.TemporaryDirectory() as top:
        d = os.path.realpath(top)
        for name, data in files.items():
            with open(os.path.join(d, name), 'wb') as f:
                f.write(data.encode())
        e = {k: v for k, v in os.environ.items() if not k.startswith('TEX')}
        e.update(ENV, PATH=RELEASE + ':/usr/bin:/bin', TEXFORMATS='.:' + formats)
        got = {}
        for k, (args, typed) in enumerate(runs):
            try:
                r = launch([os.path.join(bin_dir, prog)] + args, 60, cwd=d, env=e, input=typed)
            except subprocess.TimeoutExpired:
                got['terminal %d' % k] = b'timeout'
                break
            got['terminal %d' % k] = r.stdout + b'\n-- status %d --\n' % r.returncode + r.stderr
            for n in os.listdir(d):
                if n not in files and not n.endswith('.fmt'):
                    with open(os.path.join(d, n), 'rb') as f:
                        got['%s %d' % (n, k)] = f.read()
        for n in os.listdir(d) if keep else []:
            if n.endswith('.fmt'):
                shutil.copy(os.path.join(d, n), keep)
        got = {k: v.replace(d.encode(), b'WORK').replace(bin_dir.encode(), b'BIN') for k, v in got.items()}
        return {k: re.sub(rb'(?m)^ \d+ (words of memory out of)|(still untouched: )\d+', rb' N \1\2', v) for k, v in got.items()}


def show_differences(name, a, b, o):
    wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    if wrong:
        print('DIFFERS %s: %s' % (name, ', '.join(wrong)))
    for k in wrong:
        x, y = (r.get(k, b'(no file)').decode('latin-1').split('\n') for r in (a, b))
        lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
        print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:14])))
    return bool(wrong)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    ap.add_argument('--random', type=int, default=300, help='how many random documents')
    ap.add_argument('--first', type=int, default=1, help='the seed of the first')
    ap.add_argument('--texlive', help='a whole installation, with DIR in its bin too: test csplain, pdfcsplain and utf8mex instead')
    o = ap.parse_args()
    if o.texlive:
        return check_installed(o.texlive, [os.path.realpath(os.path.join(o.texlive, 'bin', d)) for d in ('universal-darwin', o.bin)], o) > 0
    bins = [RELEASE, os.path.join(BIN, o.bin)]
    todo = [c for c in all_cases(o.random, o.first) if o.k in c[0]]

    def both(c):
        got = [go(d, *c[1:]) for d in bins]
        # `tex` writes the time of day, and a minute may have ended in between
        return got if got[0] == got[1] else [go(d, *c[1:]) for d in bins]
    with ThreadPoolExecutor(5) as pool:
        bad = sum(show_differences(c[0], a, b, o) for c, (a, b) in zip(todo, pool.map(both, todo)))
    print('%d cases, %d differ' % (len(todo), bad))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
