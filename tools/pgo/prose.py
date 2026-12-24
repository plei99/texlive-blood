#!/usr/bin/env python3
"""prose.py KIND: prints a long training document of made-up prose, `plain` or `latex`, always the same."""
import random, sys

SYLLABLES = 'ba be bri ca cor da del dis ef el fa fi fla for gra ha in ka lan le lo ma men mi na no off or pa per ' \
            'qua ra re ri sa sen shi so sta ta ter tion tri u va ver vi wa wo ya'.split()
MATH = ['$x_{%d}+y^{%d}$', '$\\alpha_{%d}\\le\\beta^{%d}$', '$f(%d)=\\sqrt{%d}$', '$\\sum_{i=%d}^{%d} a_i$', '${p\\over q}<%d.%d$']
DISPLAY = ['\\int_0^{%d} g(t)\\,dt = \\left({a\\over b}\\right)^{%d}', '\\sum_{n\\ge%d} {1\\over n^{%d}} \\longrightarrow \\gamma',
           '\\prod_{j=%d}^{%d} (1-q^j) \\equiv 0 \\pmod p']


def words(r):
    return [''.join(r.choice(SYLLABLES) for _ in range(r.choice((1, 1, 2, 2, 3, 4)))) for _ in range(900)]


def sentence(r, known, latex):
    out = []
    for i in range(r.randint(6, 24)):
        w = r.choice(known)
        k = r.random()
        if i == 0:
            w = w.capitalize()
        elif k < .025:
            w = r.choice(MATH) % (r.randint(1, 9), r.randint(2, 9))
        elif k < .04:
            w = ('\\emph{%s}' if latex else '{\\it %s\\/}') % w
        elif k < .05:
            w = '``%s\'\'' % w
        elif k < .055:
            w = "caf\\'e"
        elif k < .06:
            w = str(r.randint(2, 1999))
        elif k < .11:
            w += ','
        out.append(w)
    return ' '.join(out) + r.choice('......?!:')


def paragraph(r, known, latex):
    text, lines, line = ' '.join(sentence(r, known, latex) for _ in range(r.randint(2, 9))), [], ''
    for w in text.split(' '):
        if len(line) + len(w) > 76:
            lines.append(line)
            line = ''
        line += (' ' if line else '') + w
    return '\n'.join(lines + [line])


def main(kind):
    r, latex = random.Random(20260301), kind == 'latex'
    known = words(r)
    print('\\documentclass{article}\n\\begin{document}' if latex else '\\hsize=5.5in \\vsize=8in')
    for i in range(260):
        k = r.random()
        if k < .08:
            title = ' '.join(r.choice(known) for _ in range(3)).capitalize()
            print(('\\section{%s}\\label{s%d}' % (title, i)) if latex else '\\medbreak\\noindent{\\bf %s}\\par\\nobreak\\smallskip' % title)
        print(paragraph(r, known, latex))
        if k > .85:
            body = r.choice(DISPLAY[:2] if latex else DISPLAY) % (r.randint(1, 9), r.randint(2, 9))
            print(('\\begin{equation}%s\\end{equation}' if latex else '$$%s$$') % body)
        elif k > .8:
            print('\\footnote{%s}' % sentence(r, known, latex) if latex else '\\footnote{$^{%d}$}{%s}' % (i, sentence(r, known, latex)))
        elif k > .74 and latex:
            print('\\begin{itemize}\n' + '\n'.join('\\item ' + sentence(r, known, latex) for _ in range(4)) + '\n\\end{itemize}')
        print()
    print('\\end{document}' if latex else '\\bye')


if __name__ == '__main__':
    main(sys.argv[1])
