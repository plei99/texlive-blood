#!/usr/bin/env python3
"""prose.py KIND: prints a long training document of made-up prose, `plain`, `latex` or `japanese`, always the same."""
import random, sys

SYLLABLES = 'ba be bri ca cor da del dis ef el fa fi fla for gra ha in ka lan le lo ma men mi na no off or pa per ' \
            'qua ra re ri sa sen shi so sta ta ter tion tri u va ver vi wa wo ya'.split()
MATH = ['$x_{%d}+y^{%d}$', '$\\alpha_{%d}\\le\\beta^{%d}$', '$f(%d)=\\sqrt{%d}$', '$\\sum_{i=%d}^{%d} a_i$', '${p\\over q}<%d.%d$']
DISPLAY = ['\\int_0^{%d} g(t)\\,dt = \\left({a\\over b}\\right)^{%d}', '\\sum_{n\\ge%d} {1\\over n^{%d}} \\longrightarrow \\gamma',
           '\\prod_{j=%d}^{%d} (1-q^j) \\equiv 0 \\pmod p']

NOUNS = '私 彼女 図書館 研究 計算機 言語 文章 組版 朝 夕方 京都 列車 歴史 手紙 音楽 データ システム プログラム コーヒー 資料 問題 方法 結果 時間 建物 猫 山 川 会議 数学'.split()
VERBS = '読む 書いた 調べている 考えなければならない 見つけた 使うことができる 終わった 始まる 送ってくれた 説明した 変わっていく 必要である'.split()
LINKS = 'は が を に で の と から まで については によって だけでなく'.split()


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


def clause(r, known):
    """A Japanese clause, with Latin words, numbers and formulas between."""
    out = []
    for _ in range(r.randint(2, 6)):
        k = r.random()
        out.append(r.choice(known) if k < .06 else str(r.randint(2, 1999)) if k < .1 else '「%s」' % r.choice(NOUNS) if k < .15
                   else '（%s）' % r.choice(NOUNS) if k < .18 else r.choice(MATH) % (r.randint(1, 9), r.randint(2, 9)) if k < .2
                   else '\\textbf{%s}' % r.choice(NOUNS) if k < .22 else r.choice(NOUNS))
        out.append(r.choice(LINKS))
    return ''.join(out) + r.choice(VERBS)


def japanese(r, known):
    """For platex as well as uplatex, with some vertical writing."""
    sys.stdout.reconfigure(encoding='utf-8')
    print('\\ifnum\\jis"2121="3000 \\documentclass{ujarticle}\\else\\documentclass{jarticle}\\fi\n\\begin{document}')
    for i in range(200):
        k = r.random()
        if k < .08:
            print('\\section{%s}\\label{s%d}' % (clause(r, known), i))
        text = ''.join('、'.join(clause(r, known) for _ in range(r.randint(1, 4))) + r.choice('。。。。？！') for _ in range(r.randint(2, 9)))
        print(text.replace('。', '。\n').strip())
        if k > .9:
            print('\\begin{equation}%s\\end{equation}' % (r.choice(DISPLAY[:2]) % (r.randint(1, 9), r.randint(2, 9))))
        elif k > .85:
            print('\\footnote{%s。}' % clause(r, known))
        elif k > .8:
            print('\\par\\hbox{\\tate\\vbox{\\hsize=12em %s。%s。}}' % (clause(r, known), clause(r, known)))
        print()
    print('\\end{document}')


def main(kind):
    r, latex = random.Random(20260301), kind == 'latex'
    known = words(r)
    if kind == 'japanese':
        return japanese(r, known)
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
