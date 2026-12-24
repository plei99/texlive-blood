"""Random documents for the Japanese TeXs: lists of all kinds with boxes in three directions, spacing, kinsoku,
math and display, shown in the log and shipped out."""
import random, re

KANJI = '漢字日本語組版縦横文書処理東京永遠'
KANA = 'あいうえおっゃかがきぎくタテヨコッーァ'
MARKS = '、。，．・「」『』（）！？…―々〜￥％'
HANGUL = '한글텍'
LATIN = ['a', 'fi', 'office', 'AVA', 'To', 'difficult', 'x.', 'hyphenation', 'J', '1', '23', "''", '``', '(', ')', ',', '-', '--', 'Knuth;', 'representation']
DIM = ['0pt', '1pt', '-1pt', '3.3pt', '10pt', '1zw', '.5zh', '2em', '-0.5ex', '7Q', '5H', '1zh', '2truept', '12.34567pt', '100pt']
GLUE = ['0pt', '1pt plus 1pt', '3pt plus 1fil minus 1pt', '-2pt minus 1fill', '1zw plus .25zw minus .1zw', '0pt plus 1fil', '10pt plus 3pt minus 2pt']
INT = ['0', '1', '-1', '50', '200', '10000', '-10000', '9999', '123', '3']


class Maker:
    def __init__(self, seed, prog):
        self.r = random.Random(seed)
        self.etex = prog in ('eptex', 'euptex')
        self.uptex = prog in ('uptex', 'euptex')

    def pick(self, *kinds):
        """One of the functions, where a number before one makes it so many times as likely."""
        pool = []
        n = 1
        for k in kinds:
            if isinstance(k, int):
                n = k
            else:
                pool += [k] * n
                n = 1
        return self.r.choice(pool)

    def dim(self): return self.r.choice(DIM)
    def glue(self): return self.r.choice(GLUE)
    def int(self): return self.r.choice(INT)
    def kanji(self): return self.r.choice(KANJI + KANA + MARKS + (HANGUL if self.uptex else ''))

    def text(self):
        r = self.r
        out = ''
        for _ in range(r.randint(1, 8)):
            k = r.random()
            out += ''.join(self.kanji() for _ in range(r.randint(1, 6))) if k < .6 else r.choice(LATIN) if k < .9 else r.choice([' ', '\n', '~', '{}', '\\ ', '\\/'])
        return out

    def setting(self):
        r = self.r
        k = self.kanji()
        c = r.choice('a1(.fi,')
        s = [
            lambda: '\\%s=%s ' % (r.choice(['kanjiskip', 'xkanjiskip', 'spaceskip', 'xspaceskip', 'baselineskip', 'lineskip', 'parskip', 'leftskip', 'rightskip', 'parfillskip', 'tabskip', 'abovedisplayskip']), self.glue()),
            lambda: r.choice(['\\autospacing', '\\noautospacing', '\\autoxspacing', '\\noautoxspacing']) + ' ',
            lambda: '\\%s=%s ' % (r.choice(['ybaselineshift', 'tbaselineshift', 'parindent', 'hangindent', 'lineskiplimit', 'overfullrule', 'mathsurround']), self.dim()),
            lambda: '\\%s=%s ' % (r.choice(['jcharwidowpenalty', 'tolerance', 'pretolerance', 'hyphenpenalty', 'linepenalty', 'widowpenalty', 'clubpenalty', 'interlinepenalty', 'looseness', 'hangafter', 'relpenalty', 'binoppenalty', 'adjdemerits']), self.int()),
            lambda: '\\xspcode`%s=%d ' % (c, r.randint(0, 3)),
            lambda: '\\inhibitxspcode`%s=%d ' % (k, r.randint(0, 3)),
            lambda: '\\%sbreakpenalty`%s=%s ' % (r.choice(['pre', 'post']), r.choice([k, c]), r.choice(['0', '100', '10000', '-50'])),
            lambda: '\\ptexlineendmode=%d ' % r.randint(0, 7),
            lambda: r.choice(['\\tenmin', '\\tengoth', '\\tentmin', '\\tentgoth', '\\tenrm', '\\tenit', '\\tentt', '\\sevenrm', '\\bigmin ', '\\bigtmin ']) + ' ',
            lambda: '\\textbaselineshiftfactor=%d ' % r.choice([0, 500, 1000]) if self.etex else '\\relax ',
            lambda: '\\kcatcode`%s=%d ' % (k, r.randint(16, 19 if self.uptex else 18)),
        ]
        return r.choice(s)()

    def list(self, depth, mode):
        return ''.join(self.item(depth, mode) for _ in range(self.r.randint(1, 7)))

    def group(self, depth, mode): return '{' + self.list(depth - 1, mode) + '}'

    def direction(self): return self.r.choice(['', '', '', '\\tate ', '\\yoko ', '\\dtou '])

    def spec(self): return self.r.choice(['', '', '', 'to ' + self.dim(), 'spread ' + self.dim(), 'to 5cm'])

    def box(self, depth):
        r = self.r
        if depth <= 0:
            return '\\hbox{%s}' % self.text()
        k = r.random()
        if k < .45:
            return '\\hbox %s{%s%s}' % (self.spec(), self.direction(), self.list(depth - 1, 'h'))
        if k < .8:
            return '\\%s %s{%s\\hsize=%s %s}' % (r.choice(['vbox', 'vtop', 'vbox']), self.spec(), self.direction(), r.choice(['5cm', '10zw', '30pt', '7.3cm']), self.list(depth - 1, 'v'))
        return r.choice(['\\copy%d ', '\\box%d ', '\\vsplit%d to 20pt ']) % r.randint(1, 4)

    def rule(self): return self.r.choice(['', ' width %s', ' height %s', ' depth %s']).replace('%s', self.dim())

    def item(self, depth, mode):
        r = self.r
        g = lambda: self.group(depth, mode) if depth > 0 else '{%s}' % (self.text() if mode != 'm' else 'x')
        common = [
            6, self.setting, 2, g,
            lambda: '\\kern%s ' % self.dim(), lambda: '\\penalty%s ' % self.int(),
            4, lambda: self.box(depth - 1),
            lambda: '\\setbox%d%s ' % (r.randint(1, 4), self.box(depth - 1)),
            lambda: '\\%s%d ' % (r.choice(['ht', 'dp', 'wd']), r.randint(1, 4)) + '=' + self.dim() + ' ',
            lambda: '\\mark{%s}' % self.text(), lambda: '\\special{x}',
            lambda: '\\%s ' % r.choice(['unpenalty', 'unkern', 'unskip', 'lastbox', 'inhibitglue', 'disinhibitglue']),
            lambda: '\\message{\\the\\last%s}' % r.choice(['skip', 'kern', 'penalty'] + (['nodetype', 'nodesubtype', 'nodechar'] if self.etex else [])),
            lambda: '\\%s%s%s ' % (r.choice(['leaders', 'cleaders', 'xleaders']), self.box(min(depth, 1) - 1) if r.random() < .6 else '\\hrule' if mode == 'v' else '\\vrule', ('\\vskip' if mode == 'v' else '\\hskip' if mode == 'h' else '\\mskip') + (self.glue() if mode != 'm' else '3mu')),
        ]
        if mode == 'h':
            f = self.pick(20, self.text, *common, lambda: '\\hskip%s ' % self.glue(), lambda: '\\vrule%s ' % self.rule(),
                          2, lambda: '$%s$' % self.list(depth - 1, 'm'), lambda: '\\accent%d %s' % (r.randint(0, 127), r.choice(['a', self.kanji()])),
                          lambda: '\\discretionary{%s}{%s}{%s}' % (r.choice(['', '-', self.kanji()]), r.choice(['', 'b']), r.choice(['', 'c', r.choice(KANJI)])),
                          lambda: '\\%s%s%s' % (r.choice(['raise', 'lower']), self.dim(), self.box(depth - 1)), lambda: '\\un%s%d ' % (r.choice(['hbox', 'hcopy']), r.randint(1, 4)),
                          lambda: '\\vadjust{%s}' % self.list(0, 'v'), lambda: '\\char`%s' % r.choice(['a', self.kanji()]) + ' ',
                          lambda: '\\insert%d{%s}' % (r.choice([100, 254]), self.list(0, 'v')), lambda: '\\par ', lambda: '\\hfil', lambda: '\\noindent ',
                          lambda: r.choice(['\\beginL ', '\\beginR ', '\\endL ', '\\endR ']) if self.etex else ' ')
        elif mode == 'v':
            f = self.pick(14, lambda: self.text() + self.list(depth - 1, 'h') + '\\par ' if depth > 0 else self.text() + '\\par ', *common, lambda: '\\vskip%s ' % self.glue(), lambda: '\\hrule%s ' % self.rule(),
                          lambda: '\\move%s%s%s' % (r.choice(['left', 'right']), self.dim(), self.box(depth - 1)), lambda: '\\un%s%d ' % (r.choice(['vbox', 'vcopy']), r.randint(1, 4)),
                          lambda: 'x%s$$%s$$y\\par ' % (self.text(), self.list(depth - 1, 'm') + r.choice(['', '\\eqno(1)', '\\leqno %s' % self.kanji()])),
                          lambda: '\\halign{#&\\hfil#\\hfil\\cr %s&%s\\cr %s\\cr}' % (self.text(), self.text(), self.text()),
                          lambda: '\\insert%d{%s}' % (r.choice([100, 254]), self.list(0, 'v')), lambda: '\\vfil', lambda: '\\nointerlineskip ')
        else:
            f = self.pick(8, lambda: r.choice(['x', 'y', '+', '=', '\\sum ', '\\alpha ', '(', ')', ',', '1', self.kanji(), self.kanji() + self.kanji(), 'f', '\\int ', '\\cdots ']),
                          3, lambda: r.choice(['x', self.kanji(), '{%s}' % self.kanji(), '\\sum ']) + r.choice(['^', '_']) + r.choice(['2', '{%s}' % self.list(0, 'm'), self.kanji(), '\\hbox{%s}' % self.text()]),
                          *common, lambda: '{%s\\over %s}' % (self.list(0, 'm'), self.list(0, 'm')), lambda: '\\left(%s\\right)' % self.list(0, 'm'),
                          lambda: '\\sqrt{%s}' % self.list(0, 'm'), lambda: '\\%s{%s}' % (r.choice(['overline', 'underline', 'mathop', 'mathbin', 'mathrel', 'mathord', 'hat', 'vec']), r.choice(['x', self.kanji(), self.list(0, 'm')])),
                          lambda: '\\mskip%dmu ' % r.randint(-3, 9), lambda: '\\vcenter{%s}' % self.list(0, 'v'), lambda: r.choice(['\\displaystyle ', '\\textstyle ', '\\scriptstyle ']),
                          lambda: '\\jfam=%d ' % r.choice([0, 7, 8]), lambda: '\\mathchoice{%s}{b}{c}{d}' % self.kanji())
        return f()

    def document(self):
        r = self.r
        fonts = ('uprml-h at 15pt', 'uprml-v at 15pt') if self.uptex else ('min10 scaled 1500', 'tmin10 scaled 1500')
        out = ['\\scrollmode \\showboxbreadth=9999 \\showboxdepth=99 \\hbadness=%s \\vbadness=10000 ' % r.choice(['10000', '1000', '-1']),
               '\\font\\bigmin=%s \\font\\bigtmin=%s ' % fonts, '\\setbox1\\hbox{あ}\\setbox2\\vbox{\\hbox{い}}\\setbox3\\hbox{\\tate う}\\setbox4\\vbox{\\tate \\hbox{え}} ']
        if self.etex and r.random() < .3:
            out.append('\\TeXXeTstate=1 ')
        if r.random() < .2:
            out.append(r.choice(['\\tate ', '\\dtou ', '\\hsize=5cm \\vsize=5cm ']))
        if r.random() < .3:
            out.append('\\tracing%s=%d ' % (r.choice(['paragraphs', 'pages', 'lostchars', 'output', 'restores', 'commands', 'macros']), r.randint(1, 2)))
        for _ in range(r.randint(3, 9)):
            k = r.random()
            if k < .35:
                out.append('\\setbox5%s \\showbox5 \\ifvoid5 \\else\\message{\\the\\wd5,\\the\\ht5,\\the\\dp5}\\fi \\box5 ' % self.box(3))
            elif k < .85:
                out.append(self.list(3, 'v'))
            else:
                out.append('\\showlists ')
        out.append('\\end\n')
        return '\n'.join(out).encode()


BLOCKS = [
    r'\begin{itemize}\item %s\item %s\end{itemize}', r'\begin{enumerate}\item %s\begin{enumerate}\item %s\end{enumerate}\end{enumerate}',
    r'\begin{quote}%s\end{quote}', r'\begin{table}[htbp]\caption{%s}\begin{tabular}{|l|p{8zw}|}\hline 表 & %s\\\hline\end{tabular}\end{table}',
    r'\begin{figure}[%s]\fbox{\parbox{12zw}{%%s}}\caption{%%s}\end{figure}', r'\begin{verbatim}'
    '\n漢字 \\verb{} ～ %%\n'
    r'\end{verbatim}', r'\[\left(\begin{array}{cc}あ&x\\1&\sum_{i=1}^n i\end{array}\right)\]', r'\begin{align}a&=b+c\\d&=e\text{（%s）}\end{align}',
    r'\begin{description}\item[%s] %s\end{description}', r'\begin{center}%s\\%s\end{center}', r'\section{%s}', r'\subsection{%s}', r'\clearpage ',
    r'%s\footnote{%s\footnotemark}\footnotetext{%s}', r'\marginpar{%s}', r'{\small %s}{\Large %s}', r'\begin{minipage}<y>{10zw}%s\end{minipage}',
    r'\begin{minipage}<t>{10zw}%s\end{minipage}', r'\parbox<z>{8zw}{%s}', r'\bou{傍点}\rensuji{12}%s\kasen{線}', r'\begin{flushright}%s\end{flushright}',
    r'\vspace{%dpt}', r'\pagebreak[2]', r'\hbox{\yoko 横%s}', r'\vbox{\hsize=9zw\tate %s}', r'\begin{equation}\int_0^{%d} g(t)\,dt=\frac ab\end{equation}',
    r'$$\sum_{n\ge%d}{1\over n^2}\eqno\hbox{（あ）}$$', r'\begin{multline*}a+b+\mbox{%s}\\=c\end{multline*}']
PIECES = ['日本語の文章', '「括弧」', '（丸）', '、', '。', '……', 'ＡＢ', 'コンピュータ', 'ちょっと', 'っ', 'ー', 'English words', ' office', 'hyphenation ', '1984年', '$x^2$',
          '\\textbf{太字bold}', '\\textgt{ゴ}', '~', '\\TeX{}', '漢字仮名交じり文', 'を', 'に', 'は、', '・', '？', '！　', '\n', "caf\\'e", '々', '\\LaTeX{}']


def long_document(seed):
    """Many pages of LaTeX, where displays, notes and floats meet the ends of pages."""
    r = random.Random(seed)

    def text(most=40):
        return ''.join(r.choice(PIECES) for _ in range(r.randint(1, most)))

    def block():
        b = r.choice(BLOCKS)
        if '[%s]' in b and 'figure' in b:
            b = b % r.choice(['t', 'b', 'h', 'p', 'htbp'])
        return re.sub(r'%([sd%])', lambda m: {'s': lambda: text(12).replace('\n', ''), 'd': lambda: str(r.randint(1, 60)), '%': lambda: '%'}[m.group(1)](), b)
    kind = r.choice(['article', 'article', 'report', 'book'])
    options = ','.join(o for o in ('twocolumn', '11pt', 'b5paper', 'landscape', 'fleqn', 'leqno', 'openany') if r.random() < .2)
    out = [r'\ifnum\jis"2121="3000 \documentclass[%s]{u%s%s}\else\documentclass[%s]{%s%s}\fi' % ((options, d, kind) * 2) for d in (r.choice('jt'),)]
    out += [r'\usepackage{amsmath,plext}\nonstopmode\pagestyle{%s}' % r.choice(['plain', 'headings']), r'\begin{document}', r.choice(['', r'\tableofcontents'])]
    for _ in range(r.randint(60, 160)):
        out += [text(120)] if r.random() < .6 else [block()]
        if r.random() < .7:
            out.append('')
    return '\n'.join(out + [r'\end{document}']) + '\n'
