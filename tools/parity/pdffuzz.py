#!/usr/bin/env python3
"""pdffuzz.py N SEED [BINDIR]: N random documents, with links, colours, forms, threads and the like in boxes
that are copied, split and unpacked at random, compared between the release and ours by pdftex.py."""
import random, sys

WORDS = 'some words of text to set in lines of a paragraph with difficult hyphenation and office fluff AVAWA'.split()
PLAIN = r"""\pdfoutput1 \pdfcompresslevel%d \pdfobjcompresslevel%d \pdfminorversion5
\tolerance=9999 \hbadness=10000 \vbadness=10000 \hfuzz=\maxdimen \vfuzz=\maxdimen \showboxdepth=9 \showboxbreadth=60 \scrollmode
\font\ff=cmr10 \font\ft=cmti10 \font\fs=cmr7 \font\fv=ptmr8t \font\vf=ptmr7t
\newcount\dn \newcount\cs \cs=\pdfcolorstackinit page direct{0 g}\setbox0\hbox{form}\pdfxform0 \newcount\fo \fo=\pdflastxform"""
EXPAND = r"""\pdfadjustspacing2 \pdfprotrudechars2 \pdffontexpand\ff 30 20 5 autoexpand \pdffontexpand\ft 30 20 5 autoexpand
\rpcode\ff`.=700 \rpcode\ff`-=500 \lpcode\ff`A=100 \ff"""
INLINE = [r'$x^2+\sqrt y$', r'\vrule width2pt', r'\vrule width.3pt height 3pt ', r'\hbox{in \hbox{box}}', r'\leaders\hbox{.}\hskip 1em plus 1fil ',
          r'\leaders\hrule\hskip 2em ', r'\discretionary{a-}{b}{ab}', r'fi\/ ', r'{\ft italic words}', r'{\fs small}', r'{\sf spaced out}',
          r'{\vf virtual (font) \char"C4 }', r'{\fv Adobe \char200 }', r'\pdfcolorstack\cs push{1 0 0 rg}red\pdfcolorstack\cs pop ',
          r'\pdfcolorstack\cs set{0 1 0 rg}', r'\pdfliteral{1 0 0 RG}', r'\pdfliteral direct{q Q}', r'\pdfliteral page{q Q}',
          r'\pdfliteral shipout{\number\count0 }', r'\special{pdf:direct:q Q}', r'\special{x:y}', r'\pdfsave\pdfsetmatrix{1 0 .2 1}slant\pdfrestore ',
          r'\pdfrefxform\fo ', r'\raise2pt\hbox{up}', r'\pdffakespace ', r'\pdfsavepos ', r'\kern-3pt ', r'\write-1{\number\pdflastxpos}',
          r'\pdfannot width 10pt height 5pt depth 1pt {/Subtype/Text}', r'\pdfinterwordspaceon ', r'\pdfinterwordspaceoff ', r'\char40 \char92 \char3 \char127 ']
DESTS = ['fit ', 'xyz ', 'fith ', 'xyz zoom 1500 ', 'fitr width 4pt height 5pt depth 1pt ']


def document(seed):
    r = random.Random(seed)
    right_to_left = seed % 3 == 0
    out = [PLAIN % (r.choice([0, 0, 9]), r.randint(0, 3))]
    if r.random() < .5:
        out.append(EXPAND)
    out.append(r'\letterspacefont\sf=\ff %d ' % r.choice([50, 100, -40]) if r.random() < .3 else r'\let\sf=\ft ')
    for chance, text in ((.3, r'\pdfinterwordspaceon '), (.3, r'\pdfgentounicode1 ')):
        if r.random() < chance:
            out.append(text)
    if right_to_left:
        out.append(r'\TeXXeTstate=1 ')

    def words(n, links=True):
        s = []
        for _ in range(n):
            q = r.random()
            if q < .12:
                s.append(r.choice(INLINE))
            elif q < .14 and right_to_left:
                s.append(r'\beginR right \hbox{x fi y} left\endR ')
            # a link that has a width of its own must not be broken: the release stops at an assertion
            elif q < .17 and links:
                s.append(r'\pdfstartlink %s attr{/B 1} user{/Subtype/Link}%s\pdfendlink ' % (r.choice(['', 'height 8pt depth 2pt']), words(r.randint(1, 9), False)))
            elif q < .19:
                s.append(r'\global\advance\dn1 \pdfdest num\dn ' + r.choice(DESTS))
            else:
                s.append(r.choice(WORDS))
        return ' '.join(s)

    def par(n):
        return r'\hsize=%dpt \noindent %s\par' % (r.randint(60, 300), words(r.randint(1, n)))
    for _ in range(90):
        a, b, c, d = r.randint(1, 4), r.randint(1, 4), r.randint(5, 9), r.randint(5, 9)
        g = r.choice(['', r'\global'])
        out.append(r.choice([
            lambda: rf'{g}\setbox{a}\hbox{{{words(r.randint(0, 9))}}}',
            lambda: rf'{g}\setbox{a}\hbox to {r.randint(0, 90)}pt{{{words(r.randint(0, 9))}\hss}}',
            lambda: rf'{g}\setbox{c}\vbox{{{par(60)}}}',
            lambda: rf'{g}\setbox{c}\vbox{{{par(30)}\nointerlineskip {par(30)}}}',
            lambda: rf'{g}\setbox{c}\vbox{{\unvcopy{d} \unskip \copy{a} \kern1pt \unvcopy{c}}}',
            lambda: rf'{g}\setbox{c}\vbox{{\unvcopy{d}}}',
            lambda: rf'\setbox{c}\vbox{{\unvcopy{d} \setbox0\lastbox \setbox{a}\hbox{{\unhbox0 more}}}}',
            lambda: rf'{g}\setbox{c}\copy{d} ',
            lambda: rf'\setbox{d}\vsplit{c} to {r.randint(5, 60)}pt ',
            # no links in leaders: the release writes a second rectangle over the size of the first
            lambda: rf'\setbox{c}\vbox to 40pt{{\leaders\hbox{{{words(5, False)}}}\vfill\cleaders\hbox{{{words(3, False)}}}\vskip9pt}}',
            lambda: rf'\setbox{c}\vbox{{\unvcopy{d} \hrule \pdfsnapy 3pt plus 1pt \pdfsnaprefpoint \copy{a} \pdfliteral{{q Q}}\hrule height 3pt width 4pt}}',
            lambda: rf'\setbox{a}\hbox{{$\vcenter{{\unvcopy{c}}}{{\copy{b}}}\over \copy{b}$}}',
            lambda: rf'\showbox{r.choice([a, c])} ',
            lambda: rf'\setbox0\copy{r.choice([a, c])} \ifvoid0 \else \pdfxform attr{{/A 1}} resources{{/B 2}}0 \fo=\pdflastxform \fi ',
            lambda: rf'\immediate\pdfobj {{<</N {r.randint(1, 99)}>>}}\immediate\pdfobj stream{{abc}}\pdfpageattr{{/Rotate 0}}',
            lambda: rf'\pdfoutline goto num {r.randint(1, 9)} count {r.randint(-1, 1)}{{t (x) \ }}',
            lambda: rf'\shipout\copy{c} ', lambda: rf'\shipout\box{c} ', lambda: rf'\shipout\vbox{{\unvcopy{c} \copy{d}}}',
            lambda: rf'\setbox{c}\vbox{{\pdfstartthread num {r.randint(1, 3)} \copy{d} \pdfendthread \pdfthread width 5pt num 4 }}',
            lambda: rf'\noindent {words(r.randint(3, 50))} \copy{a}\par \unvcopy{c} \insert\footins{{\unvcopy{d}}}',
        ])() + '%')
    return '\n'.join(out) + '\n\\bye\n'


def main():
    import os, pdftex
    from concurrent.futures import ThreadPoolExecutor
    n, seed = int(sys.argv[1]), int(sys.argv[2])
    bins = [pdftex.RELEASE, os.path.join(pdftex.BIN, sys.argv[3] if len(sys.argv) > 3 else 'new')]
    for d in bins:
        pdftex.make_formats(d)

    def both(i):
        a, b = (pdftex.run(d, {'fz.tex': document(i)}, ['-fmt=pdftex', 'fz.tex'], pdftex.ENV, 1) for d in bins)
        crash = b'-- status -' in a['terminal']
        return i, crash, [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k) and not crash], 'fz.pdf' in a
    bad = made = crashes = 0
    with ThreadPoolExecutor(8) as pool:
        for i, crash, wrong, pdf in pool.map(both, range(seed, seed + n)):
            made += pdf
            crashes += crash
            if wrong:
                bad += 1
                print('seed %d: %s' % (i, ', '.join(wrong)), flush=True)
    print('%d documents, %d of them made a PDF, the release crashed on %d, %d differ' % (n, made, crashes, bad))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
