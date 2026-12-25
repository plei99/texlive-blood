#!/usr/bin/env python3
"""Parity tests for tex, etex, pdftex (-output-format=dvi), and latex against TeX Live 2026 release.

Works both:
  - via `python3 tools/parity/run.py tex` (runs the `tex -ini` cases via `cases()`), and
  - directly: `python3 tools/parity/tex.py [-k SUBSTRING] [-v] [--new-bin DIR]`
    which runs the full suite across tex, etex, pdftex (-output-format=dvi), and latex,
    dumping per-binary formats, feeding interactive stdin, checking compressed SyncTeX
    bytes in a shared path, and allowing only the allocator's "words of memory out of"
    and "still untouched" numbers to differ.
"""
import argparse
import difflib
import gzip
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REL_BIN = os.path.join(ROOT, 'texlive-release/bin/universal-darwin')
DEFAULT_NEW_BIN = os.path.join(ROOT, 'texlive-release/bin/new')

INI_PRE = (
    '\\catcode`\\{=1 \\catcode`\\}=2 \\catcode`\\$=3 \\catcode`\\&=4 '
    '\\catcode`\\#=6 \\catcode`\\^=7 \\catcode`\\_=8 \\catcode`\\%=14\n'
    '\\font\\tenrm=cmr10 \\tenrm\n'
)

MATH_PRE = INI_PRE + (
    '\\font\\sevenrm=cmr7 \\font\\fiverm=cmr5\n'
    '\\font\\teni=cmmi10 \\font\\seveni=cmmi7 \\font\\fivei=cmmi5\n'
    '\\font\\tensy=cmsy10 \\font\\sevensy=cmsy7 \\font\\fivesy=cmsy5\n'
    '\\font\\tenex=cmex10\n'
    '\\textfont0=\\tenrm \\scriptfont0=\\sevenrm \\scriptscriptfont0=\\fiverm\n'
    '\\textfont1=\\teni \\scriptfont1=\\seveni \\scriptscriptfont1=\\fivei\n'
    '\\textfont2=\\tensy \\scriptfont2=\\sevensy \\scriptscriptfont2=\\fivesy\n'
    '\\textfont3=\\tenex \\scriptfont3=\\tenex \\scriptscriptfont3=\\tenex\n'
    '\\delcode`\\(= "028300 \\delcode`\\)= "029301 \\delcode`\\|= "26A30C\n'
    '\\delcode`\\[= "05B302 \\delcode`\\]= "05D303 \\delcode`\\.= 0\n'
    '\\mathcode`\\+= "202B \\mathcode`\\-= "2200 \\mathcode`\\== "303D\n'
    '\\mathcode`\\<= "313C \\mathcode`\\>= "313E\n'
    '\\def\\frac#1#2{{#1\\over#2}}\n'
    '\\def\\sqrt{\\radical"270370 }\n'
    '\\def\\hat{\\mathaccent"705E }\n'
)

PLAIN_OUT = (
    '\\hsize=6.5in \\vsize=8.9in \\baselineskip=12pt \\lineskiplimit=0pt \\lineskip=1pt\n'
    '\\parindent=20pt \\parskip=0pt plus 1pt \\topskip=10pt \\maxdepth=4pt\n'
    '\\output={\\shipout\\box255 \\global\\advance\\count0 by 1}\n'
)

FIXED_ENV = {
    'SOURCE_DATE_EPOCH': '1700000000',
    'FORCE_SOURCE_DATE': '1',
    'LC_ALL': 'C',
}


def _dvi_args(prog, extra):
    if prog == 'pdftex':
        return ['-output-format=dvi'] + list(extra)
    return list(extra)


def tex_ini_cases():
    """Cases for `tex -ini` (also yielded by `cases()` for run.py)."""
    base = ['-ini', '-output-comment=parity-test']

    # 1. Core typesetting: boxes, rules, leaders, ligatures, kerns, hyphenation
    yield (
        'tex-ini-boxes-leaders',
        {'doc.tex': INI_PRE + PLAIN_OUT + r"""
\patterns{2a1b 1c2d}
\hyphenation{al-go-rithm}
Hello world, difficult office waffle algorithm!
\hbox to 100pt{A\leaders\hrule height 1pt\hfill B\cleaders\hbox{.}\hfill C\xleaders\hbox{+}\hfill D}
\vbox to 40pt{\hbox{top}\vfill\hbox{bot}}
\vtop{\hbox{first}\hbox{second}}
\raise 2pt\hbox{up}\lower 2pt\hbox{down}
\setbox0=\hbox{copied \kern3pt text}\copy0\unhbox0
\setbox1=\vbox{\hbox{line 1}\hbox{line 2}\hbox{line 3}}
\setbox2=\vsplit1 to 14pt \box2 \box1
\special{test:hello 123}
\par\end
"""},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 2. Alignments: \halign and \valign
    yield (
        'tex-ini-alignments',
        {'doc.tex': INI_PRE + PLAIN_OUT + r"""
\tabskip=4pt plus 2pt
\halign{#\hfil&\hfil#\hfil&\hfil#\cr
  One&Two&Three\cr
  \noalign{\hrule\vskip2pt}
  \omit\span\omit Centered Across Two\hfil&Right\cr
  Alpha&\omit\hfil Beta\hfil&Gamma\crcr
}
\hbox{\valign{#\vfil&#\vfil\cr
  \hbox{A}&\hbox{B}\cr
  \noalign{\vrule width 1pt}
  \hbox{C}&\hbox{D}\cr
}}
\par\end
"""},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 3. Math: inline, display, eqno/leqno, fractions, radicals, accents, mathchoice, delims
    yield (
        'tex-ini-math',
        {'doc.tex': MATH_PRE + PLAIN_OUT + r"""
Inline math $a^2 + b_1^3 = \frac{x+y}{z-1} + \sqrt{x^2+1} + \hat x + \underline{u} + \overline{v}$.
$$\left(\frac{a}{b} + {n \atop k} + {p \above 1pt q} + {r \overwithdelims[] s}\right)
  + \mathchoice{D}{T}{S}{SS} + \vcenter{\hbox{mid}} \mkern6mu x \eqno(1)$$
$$x + y = z \leqno(2)$$
\par\end
"""},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 4. Page building: \insert, \vadjust, \mark, custom \output
    yield (
        'tex-ini-page-insert-mark',
        {'doc.tex': INI_PRE + r"""
\hsize=150pt \vsize=50pt \baselineskip=12pt \topskip=10pt
\count1=1000 \dimen1=30pt \skip1=4pt
\output={\setbox0=\vbox{\unvbox255 \ifvoid1\else\vskip\skip1 \hrule\unvbox1\fi}%
  \message{MARKS:[\topmark|\firstmark|\botmark]}%
  \shipout\box0 \global\advance\count0 by 1}
First line\mark{M1}\insert1{\hbox{footnote one}} and more text that wraps onto lines.\vadjust{\hrule}
\par Second paragraph\mark{M2} with enough text to break onto page two\mark{M3} and finish cleanly.
\par\end
"""},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 5. Expansion, macros, conditionals, \write/\openout/\read/\closeout
    yield (
        'tex-ini-io-expand',
        {'doc.tex': INI_PRE + PLAIN_OUT + r"""
\newwrite\out \newread\inp
\def\foo#1#2{[#1/#2]}
\edef\bar{\foo{a}{\noexpand\baz}}
\immediate\openout0=out.txt
\immediate\write0{line one \romannumeral42 \number-7 \meaning\bar}
\immediate\write0{\string\abc\space\jobname}
\immediate\closeout0
\openin0=out.txt
\read0 to \rline
\message{READ1:\rline}
\read0 to \rline
\message{READ2:\rline}
\ifeof0 \message{EOF-NO}\else \read0 to \rline \ifeof0 \message{EOF-YES}\fi\fi
\closein0
\ifnum 5>3 \ifdim 2pt<3pt \ifodd 7 \ifx\foo\foo \ifcat ab \message{IFS-OK}\fi\fi\fi\fi\fi
\ifcase 2 zero\or one\or two\else other\fi
\lowercase{\def\lc{ABC}}\uppercase{\def\uc{abc}}
\message{CASE:\lc:\uc}
\par\end
""",
         'helper.tex': ''},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 6. \tracingall
    yield (
        'tex-ini-tracingall',
        {'doc.tex': INI_PRE + PLAIN_OUT + r"""
\def\hi#1{Hello #1!}
\tracingcommands=2 \tracingstats=2 \tracingpages=1 \tracingoutput=1
\tracinglostchars=1 \tracingmacros=2 \tracingparagraphs=1 \tracingrestores=1
\showboxbreadth=100 \showboxdepth=100
{\hi{World} \count0=5 \advance\count0 by 3}
\par\end
"""},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 7. Interaction modes (batchmode, nonstopmode, scrollmode) on errors
    err_doc = INI_PRE + r"""
\undefinedcs
\count0=abc
\dimen0=5xx
\hbox{ok}
\end
"""
    for mode in ('batchmode', 'nonstopmode', 'scrollmode'):
        yield (
            'tex-ini-mode-' + mode,
            {'doc.tex': err_doc},
            base + ['-interaction=' + mode, 'doc.tex'],
            {},
        )

    # 8. -halt-on-error
    yield (
        'tex-ini-halt-on-error',
        {'doc.tex': err_doc},
        base + ['-halt-on-error', '-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 9. -file-line-error / -no-file-line-error
    yield (
        'tex-ini-file-line-error',
        {'doc.tex': INI_PRE + '\\input sub.tex\n\\end\n',
         'sub.tex': '% line 1\n% line 2\n\\boguscmd\n'},
        base + ['-file-line-error', '-interaction=nonstopmode', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-no-file-line-error',
        {'doc.tex': INI_PRE + '\\input sub.tex\n\\end\n',
         'sub.tex': '% line 1\n% line 2\n\\boguscmd\n'},
        base + ['-no-file-line-error', '-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 10. -jobname (simple + spaces), filename with spaces
    yield (
        'tex-ini-jobname',
        {'doc.tex': INI_PRE + PLAIN_OUT + 'Job is \\jobname.\n\\par\\end\n'},
        base + ['-interaction=nonstopmode', '-jobname=custom_job', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-jobname-space',
        {'doc.tex': INI_PRE + PLAIN_OUT + 'Job is \\jobname.\n\\par\\end\n'},
        base + ['-interaction=nonstopmode', '-jobname=my custom job', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-file-space',
        {'my doc.tex': INI_PRE + PLAIN_OUT + 'Hello from spaced file.\n\\par\\end\n'},
        base + ['-interaction=nonstopmode', 'my doc.tex'],
        {},
    )

    # 11. -output-directory and TEXMF_OUTPUT_DIRECTORY
    yield (
        'tex-ini-output-dir',
        {'doc.tex': INI_PRE + PLAIN_OUT + '\\immediate\\openout0=sub.txt\\immediate\\write0{hi}\\immediate\\closeout0\nHello.\n\\par\\end\n',
         'outdir': None},
        base + ['-interaction=nonstopmode', '-output-directory=outdir', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-output-dir-env',
        {'doc.tex': INI_PRE + PLAIN_OUT + '\\immediate\\openout0=sub.txt\\immediate\\write0{hi}\\immediate\\closeout0\nHello.\n\\par\\end\n',
         'outdir': None},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {'TEXMF_OUTPUT_DIRECTORY': 'outdir'},
    )

    # 12. -output-comment (normal + >255 truncated)
    yield (
        'tex-ini-output-comment-long',
        {'doc.tex': INI_PRE + PLAIN_OUT + 'Hi.\n\\par\\end\n'},
        ['-ini', '-interaction=nonstopmode', '-output-comment=' + ('X' * 270), 'doc.tex'],
        {},
    )

    # 13. -recorder
    yield (
        'tex-ini-recorder',
        {'doc.tex': INI_PRE + PLAIN_OUT + '\\input inc.tex\n\\immediate\\openout0=w.txt\\immediate\\write0{ok}\\immediate\\closeout0\n\\par\\end\n',
         'inc.tex': 'Included text.\n'},
        base + ['-interaction=nonstopmode', '-recorder', 'doc.tex'],
        {},
    )

    # 14. -translate-file, -default-translate-file, -8bit, %& --translate-file
    yield (
        'tex-ini-translate-file-missing',
        {'doc.tex': (INI_PRE + '\\message{CHAR:\x80:\x81}\n\\end\n').encode('latin-1')},
        base + ['-interaction=nonstopmode', '-translate-file=nosuch.tcx', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-translate-file-cp227',
        {'doc.tex': (INI_PRE + '\\message{CHAR:\x80:\x90:\xe0}\n\\end\n').encode('latin-1')},
        base + ['-interaction=nonstopmode', '-translate-file=cp227.tcx', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-default-translate-file',
        {'doc.tex': (INI_PRE + '\\message{CHAR:\x80:\x90:\xe0}\n\\end\n').encode('latin-1')},
        base + ['-interaction=nonstopmode', '-default-translate-file=cp227.tcx', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-8bit',
        {'doc.tex': (INI_PRE + '\\message{EIGHT:\x80:\xff}\n\\end\n').encode('latin-1')},
        base + ['-interaction=nonstopmode', '-8bit', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-parse-first-line-tcx',
        {'doc.tex': (b'%& --translate-file=cp227.tcx\n' + (INI_PRE + '\\message{PFL:\x80:\x90}\n\\end\n').encode('latin-1'))},
        base + ['-interaction=nonstopmode', '-parse-first-line', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-no-parse-first-line',
        {'doc.tex': (b'%& --translate-file=cp227.tcx\n' + (INI_PRE + '\\message{NPFL:\x80:\x90}\n\\end\n').encode('latin-1'))},
        base + ['-interaction=nonstopmode', '-no-parse-first-line', 'doc.tex'],
        {},
    )

    # 15. -cnf-line
    yield (
        'tex-ini-cnf-line',
        {'doc.tex': INI_PRE + '\\message{' + ('A' * 120) + '}\n\\end\n'},
        base + ['-interaction=nonstopmode', '-cnf-line=max_print_line=500', 'doc.tex'],
        {},
    )

    # 16. -shell-escape / -no-shell-escape / -shell-restricted
    yield (
        'tex-ini-shell-escape',
        {'doc.tex': INI_PRE + '\\immediate\\write18{echo shell_ok > sh.txt}\n\\end\n'},
        base + ['-interaction=nonstopmode', '-shell-escape', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-no-shell-escape',
        {'doc.tex': INI_PRE + '\\immediate\\write18{echo should_not_run}\n\\end\n'},
        base + ['-interaction=nonstopmode', '-no-shell-escape', 'doc.tex'],
        {},
    )
    yield (
        'tex-ini-shell-restricted',
        {'doc.tex': INI_PRE + "\\immediate\\write18{echo blocked}\n\\immediate\\write18{kpsewhich 'badquote'}\n\\end\n"},
        base + ['-interaction=nonstopmode', '-shell-restricted', 'doc.tex'],
        {},
    )

    # 17. -src-specials
    yield (
        'tex-ini-src-specials',
        {'doc.tex': MATH_PRE + PLAIN_OUT + 'Para one $x+y$.\n\nPara two.\n\\par\\end\n'},
        base + ['-interaction=nonstopmode', '-src-specials', 'doc.tex'],
        {},
    )

    # expansion as deep as it may go
    yield (
        'tex-ini-endless-expansion',
        {'doc.tex': INI_PRE + '\\def\\a{\\number\\number\\a}\\a\n\\end\n'},
        base + ['-interaction=nonstopmode', 'doc.tex'],
        {},
    )

    # 18. -help, -version, bad options
    yield ('tex-help', {}, ['-help'], {})
    yield ('tex-version', {}, ['-version'], {})
    yield ('tex-bad-opt', {}, ['-no-such-flag'], {})
    yield ('tex-bad-interaction', {'doc.tex': INI_PRE + '\\end\n'}, base + ['-interaction=bogus', 'doc.tex'], {})


def cases():
    """Entry point for `tools/parity/run.py tex`."""
    return tex_ini_cases()


def full_cases():
    """Full suite for standalone `tools/parity/tex.py`.

    Each entry is a dict with:
      name, prog ('tex'|'etex'|'pdftex'|'latex'), files, args,
      env (optional), stdin (optional bytes), fmt (optional: 'plain'|'etex'|'pdfetex'|'latex'),
      same_dir (bool, for compressed synctex byte-identity),
      two_step (optional list of (prog, args, stdin) for dump+load tests).
    """
    out = []

    # Include all tex -ini cases
    for name, files, args, env in tex_ini_cases():
        out.append({'name': name, 'prog': 'tex', 'files': files, 'args': args, 'env': env})

    # A font that isn't there: the program that would make it is asked for
    for prog in ('tex', 'pdftex'):
        out.append({'name': prog + '-missing-font', 'prog': prog, 'alone': True, 'files': {'x.tex': INI_PRE + r'\font\a=zzr10 \font\b=pPlr8t\end' + '\n'},
                    'args': ['-ini', '-interaction=nonstopmode', 'x.tex']})

    # Interactive error recovery in errorstopmode (tex & pdftex)
    err_interactive = INI_PRE + r"""
\errhelp{Custom error help line.}
\undefinedone
\undefinedtwo
\undefinedthree
\count0=badnum
\dimen0=10zz
\message{FINISHED}
\end
"""
    for prog in ('tex', 'pdftex'):
        # H, second H, return, I\relax, 1+return, S (switch to scrollmode)
        out.append({
            'name': f'{prog}-interact-H-I-del-S',
            'prog': prog,
            'files': {'doc.tex': err_interactive},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity', '-interaction=errorstopmode', 'doc.tex']),
            'stdin': b'H\nH\n\nI\\relax\n1\n\nS\n',
        })
        # R (nonstopmode)
        out.append({
            'name': f'{prog}-interact-R',
            'prog': prog,
            'files': {'doc.tex': err_interactive},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity', '-interaction=errorstopmode', 'doc.tex']),
            'stdin': b'R\n',
        })
        # Q (batchmode)
        out.append({
            'name': f'{prog}-interact-Q',
            'prog': prog,
            'files': {'doc.tex': err_interactive},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity', '-interaction=errorstopmode', 'doc.tex']),
            'stdin': b'Q\n',
        })
        # X (quit immediately) + invalid prompt response first
        out.append({
            'name': f'{prog}-interact-bad-X',
            'prog': prog,
            'files': {'doc.tex': err_interactive},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity', '-interaction=errorstopmode', 'doc.tex']),
            'stdin': b'?\nX\n',
        })
        # EOF during error prompt -> Emergency stop
        out.append({
            'name': f'{prog}-interact-eof',
            'prog': prog,
            'files': {'doc.tex': err_interactive},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity', '-interaction=errorstopmode', 'doc.tex']),
            'stdin': b'',
        })
        # Plain prompt with no args on CLI (stdin supplies filename)
        out.append({
            'name': f'{prog}-prompt-no-args',
            'prog': prog,
            'files': {'doc.tex': INI_PRE + '\\message{PROMPTED}\\end\n'},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity']),
            'stdin': b'doc.tex\n',
        })
        # I with separate insert> line
        out.append({
            'name': f'{prog}-interact-insert-prompt',
            'prog': prog,
            'files': {'doc.tex': INI_PRE + '\\count0=\\undefinedfoo\n\\message{VAL=\\the\\count0}\\end\n'},
            'args': _dvi_args(prog, ['-ini', '-output-comment=parity', '-interaction=errorstopmode', 'doc.tex']),
            'stdin': b'I\n42\n\n',
        })

    # pdftex-specific CLI, units, pipes, and unbalanced-braces.ch cases
    out.append({
        'name': 'pdftex-help', 'prog': 'pdftex', 'files': {}, 'args': ['-help'],
    })
    out.append({
        'name': 'pdftex-version', 'prog': 'pdftex', 'files': {}, 'args': ['-version'],
    })
    out.append({
        'name': 'pdftex-bad-output-format',
        'prog': 'pdftex',
        'files': {'doc.tex': INI_PRE + '\\end\n'},
        'args': ['-ini', '-interaction=nonstopmode', '-output-format=bogus', 'doc.tex'],
    })
    out.append({
        'name': 'pdftex-nd-nc-units',
        'prog': 'pdftex',
        'files': {'doc.tex': INI_PRE + '\\dimen0=10nd \\dimen1=2nc \\message{ND=\\the\\dimen0,NC=\\the\\dimen1}\\dimen2=1zz\\end\n'},
        'args': ['-ini', '-output-format=dvi', '-interaction=nonstopmode', 'doc.tex'],
    })
    out.append({
        'name': 'pdftex-pipes-shell-escape',
        'prog': 'pdftex',
        'files': {'doc.tex': INI_PRE + PLAIN_OUT + r"""
\immediate\write18{echo shellok > sh.txt}
\openin0="|echo pipereadok"
\read0 to \pr \closein0
\message{PIPEREAD:\pr}
\input "|echo pipeinputok"
\immediate\openout0="|cat > pipeout.txt"
\immediate\write0{pipewriteok}
\immediate\closeout0
\par\end
"""},
        'args': ['-ini', '-output-format=dvi', '-interaction=nonstopmode', '-shell-escape', 'doc.tex'],
    })
    out.append({
        'name': 'pdftex-pipes-restricted',
        'prog': 'pdftex',
        'files': {'doc.tex': INI_PRE + '\\openin0="|echo blocked"\\read0 to \\x\\closein0\\end\n'},
        'args': ['-ini', '-output-format=dvi', '-interaction=nonstopmode', '-shell-restricted', 'doc.tex'],
    })
    for idx, src in enumerate([
        r"""\catcode`\{=1 \catcode`\}=2 \catcode`\#=6
\outer\def\someouter{}
\def\weird{\expandafter\weirda\expandafter{\iffalse}\fi}
\def\weirda#1{\ifx}
\immediate\write16{\weird}\someouter
\end
""",
        r"""\catcode`\{=1 \catcode`\}=2 \catcode`\#=6
\def\weird{\expandafter\weirda\expandafter{\iffalse}\fi}
\def\weirda#1{\expandafter\weirdb\noexpand}
\def\weirdb#1{\iffalse{\fi}#1\edef\mycontainendwrite{\noexpand#1}}
\immediate\write16{\weird}
\expandafter\let\expandafter\myendwrite\mycontainendwrite
\end
""",
        r"""\catcode`\{=1 \catcode`\}=2 \catcode`\#=6 \catcode`\~=13
\def~#1{\meaning}\write0{\expandafter~\string}\end
""",
        r"""\catcode`\{=1 \catcode`\}=2 \catcode`\#=6
\outer\def\a{}
\def\weird{\expandafter\weirda\string}
\def\weirda#1{\ifx}
\immediate\write-1{\weird}\a
\end
""",
    ], 1):
        out.append({
            'name': f'pdftex-unbalanced-{idx}',
            'prog': 'pdftex',
            'files': {'doc.tex': src},
            'args': ['-ini', '-output-format=dvi', '-interaction=nonstopmode', 'doc.tex'],
        })

    # e-TeX feature suite (both etex and pdftex -etex -output-format=dvi)
    etex_doc = MATH_PRE + PLAIN_OUT + r"""
\message{ETEX:\the\eTeXversion\eTeXrevision}
% \unexpanded & \detokenize & \protected
\protected\def\prot{PROTECTED}
\def\expme{EXPANDED}
\edef\testu{\prot|\unexpanded{\expme}|\detokenize{\foo {bar} #1}}
\message{UNEXP:\meaning\testu}

% \ifdefined, \ifcsname, \unless
\ifdefined\expme \message{DEF1}\fi
\unless\ifdefined\nosuchmacro \message{DEF2}\fi
\ifcsname expme\endcsname \message{CS1}\fi
\unless\ifcsname nosuchcs\endcsname \message{CS2}\fi

% \scantokens & \everyeof & \tracingscantokens
\tracingscantokens=1
\everyeof{\noexpand}
\scantokens{\def\fromscan{SCANNED_OK}}
\message{SCAN:\fromscan}
\tracingscantokens=0

% \readline
\openin0=sample.txt
\readline0 to \rl
\closein0
\message{READLINE:\meaning\rl}

% Sparse registers (above 255 up to 32767)
\count300=12345 \dimen400=12.5pt \skip500=3pt plus 1fil \muskip600=2mu plus 1mu
\toks700={sparse toks} \setbox800=\hbox{sparse box}
\count32767=-99
{\count300=77 \dimen400=1pt \toks700={inner} \message{INNER:\the\count300,\the\dimen400,\the\toks700}}
\message{OUTER:\the\count300,\the\dimen400,\the\skip500,\the\muskip600,\the\toks700,\the\count32767}
\box800

% \numexpr, \dimexpr, \glueexpr, \muexpr, glue queries
\message{EXPR:\the\numexpr(3+4)*5/2-1\relax,\the\dimexpr 10pt+2pt*3/2\relax,\the\glueexpr 5pt plus 2pt*3\relax}
\skip0=10pt plus 3fil minus 2pt
\message{GLUE:\the\gluestretch\skip0,\the\gluestretchorder\skip0,\the\glueshrink\skip0,\the\glueshrinkorder\skip0}
\message{MU:\the\mutoglue 18mu,\the\gluetomu 10pt}

% \interactionmode
\count0=\interactionmode \interactionmode=1
\message{IMODE:\the\count0->\the\interactionmode}
\interactionmode=\count0

% \showtokens, \showgroups, \showifs, \tracinggroups, \tracingifs, \tracingassigns
\tracinggroups=1 \tracingifs=1 \tracingassigns=1
{\iftrue \showtokens{hello \world} \showgroups \showifs \count1=9 \fi}
\tracinggroups=0 \tracingifs=0 \tracingassigns=0

% \parshape queries & extended penalties
\parshape 3 10pt 200pt 20pt 180pt 0pt 220pt
\message{PSHAPE:\the\parshapelength,\the\parshapeindent1,\the\parshapedimen2,\the\parshapeindent3,\the\parshapedimen3}
\interlinepenalties 2 100 50
\clubpenalties 2 150 25
\widowpenalties 2 200 30
\message{PENS:\the\interlinepenalties,\the\clubpenalties,\the\widowpenalties}

% \lastlinefit
\parshape 0
\hsize=120pt \lastlinefit=500
Here is a short paragraph designed to wrap across two lines so lastlinefit acts.\par
\lastlinefit=0

% \middle in math
$$\left(\frac{a}{b} \middle| \frac{c}{d}\right)$$

% \fontcharwd/ht/dp/ic & \iffontchar
\iffontchar\tenrm`A \message{FC:\the\fontcharwd\tenrm`A,\the\fontcharht\tenrm`A,\the\fontchardp\tenrm`A,\the\fontcharic\tenrm`A}\fi

% TeXXeT
\TeXXeTstate=1
\hsize=100pt
Left \beginR right \beginL nested left \endL back right \endR end.
$$x+y$$
\message{PDD:\the\predisplaydirection}
\par
\TeXXeTstate=0

% Marks classes
\marks1{mark1-a}\marks2{mark2-a}\marks1{mark1-b}
\setbox0=\vbox{\hbox{a}\marks5{m5-1}\hbox{b}\marks5{m5-2}\hbox{c}}
\setbox1=\vsplit0 to 14pt
\message{SMARKS:[\splitfirstmarks5|\splitbotmarks5]}
\box1 \box0

% \savingvdiscards, \pagediscards, \splitdiscards, \lastnodetype
\savingvdiscards=1
\setbox0=\vbox{\vskip5pt\hbox{kept}\vskip7pt\hbox{rest}}
\setbox1=\vsplit0 to 15pt
\setbox2=\vbox{\splitdiscards}
\message{DISC:\the\ht2,\the\lastnodetype}
\box1 \box0

% \currentgrouplevel, \currentgrouptype, \currentiflevel, \currentiftype, \currentifbranch
{\iftrue \message{CUR:\the\currentgrouplevel,\the\currentgrouptype,\the\currentiflevel,\the\currentiftype,\the\currentifbranch}\fi}
\par\end
"""
    for prog in ('etex', 'pdftex'):
        out.append({
            'name': f'{prog}-ini-etex-features',
            'prog': prog,
            'files': {'doc.tex': etex_doc, 'sample.txt': 'raw \\macro {braces} #1 %comment\n'},
            'args': _dvi_args(prog, ['-ini', '-etex', '-interaction=nonstopmode', 'doc.tex']),
        })

    # SyncTeX cases (run in same_dir sequentially so compressed .synctex.gz bytes are compared!)
    sync_doc = MATH_PRE + PLAIN_OUT + r"""
\setbox0=\hbox{box \kern3pt \vrule width 4pt height 2pt depth 1pt}
Hello world \kern5pt \kern2pt $x+y=\frac{a}{b}$ \vrule width 8pt height 2pt depth 1pt \hbox{}\vbox{}
\leaders\vrule height 1pt depth 0pt\hskip20pt \copy0
\input inc.tex
\par\vfill\eject
Page two difficult office waffle.
\par\end
"""
    sync_inc = 'Included line one.\nIncluded line two \\kern2pt end.\n'
    for opt_name, opt in [
        ('gz', '-synctex=1'),
        ('plain', '-synctex=-1'),
        ('off-warn', '-synctex=0'),
        ('gz-noext', '-synctex=2'),
        ('vcomp-gz', '-synctex=9'),
        ('vcomp-plain', '-synctex=-9'),
    ]:
        doc_text = (sync_doc.replace('Hello world', '\\synctex=1 Hello world')
                    if opt_name == 'off-warn' else sync_doc)
        out.append({
            'name': f'pdftex-synctex-{opt_name}',
            'prog': 'pdftex',
            'files': {'doc.tex': doc_text, 'inc.tex': sync_inc},
            'args': ['-ini', '-etex', '-output-format=dvi', '-interaction=nonstopmode', opt, 'doc.tex'],
            'same_dir': True,
        })
    out.append({
        'name': 'pdftex-synctex-outdir-gz',
        'prog': 'pdftex',
        'files': {'doc.tex': sync_doc, 'inc.tex': sync_inc, 'out': None},
        'args': ['-ini', '-etex', '-output-format=dvi', '-interaction=nonstopmode', '-output-directory=out', '-synctex=1', 'doc.tex'],
        'same_dir': True,
    })
    out.append({
        'name': 'pdftex-synctex-space-jobname',
        'prog': 'pdftex',
        'files': {'my doc.tex': INI_PRE + PLAIN_OUT + 'Hello spaced synctex.\n\\par\\end\n'},
        'args': ['-ini', '-output-format=dvi', '-interaction=nonstopmode', '-synctex=1', 'my doc.tex'],
        'same_dir': True,
    })
    out.append({
        'name': 'etex-synctex-gz',
        'prog': 'etex',
        'files': {'doc.tex': sync_doc, 'inc.tex': sync_inc},
        'args': ['-ini', '-etex', '-interaction=nonstopmode', '-synctex=1', 'doc.tex'],
        'same_dir': True,
    })

    # Two-step -ini \dump + -fmt / &fmt / %&fmt loading
    fmt_src = INI_PRE + PLAIN_OUT + '\\def\\mygreet#1{Greeting: #1!}\n\\dump\n'
    out.append({
        'name': 'tex-dump-and-fmt',
        'prog': 'tex',
        'files': {
            'myfmt.tex': fmt_src,
            'use.tex': '\\mygreet{TeX}\n\\par\\end\n',
        },
        'two_step': [
            ('tex', ['-ini', '-interaction=nonstopmode', '-jobname=myfmt', 'myfmt.tex'], b''),
            ('tex', ['-interaction=nonstopmode', '-output-comment=parity', '-fmt=myfmt', 'use.tex'], b''),
        ],
    })
    out.append({
        'name': 'tex-dump-and-parse-first-line',
        'prog': 'tex',
        'files': {
            'myfmt.tex': fmt_src,
            'use.tex': '%&myfmt\n\\mygreet{FirstLine}\n\\par\\end\n',
        },
        'two_step': [
            ('tex', ['-ini', '-interaction=nonstopmode', '-jobname=myfmt', 'myfmt.tex'], b''),
            ('tex', ['-interaction=nonstopmode', '-output-comment=parity', '-parse-first-line', 'use.tex'], b''),
        ],
    })
    out.append({
        'name': 'pdftex-dump-and-amp-fmt',
        'prog': 'pdftex',
        'files': {
            'myefmt.tex': fmt_src,
            'use.tex': '\\mygreet{eTeX}\\message{V=\\the\\eTeXversion}\n\\par\\end\n',
        },
        'two_step': [
            ('pdftex', ['-ini', '-etex', '-interaction=nonstopmode', '-jobname=myefmt', 'myefmt.tex'], b''),
            ('pdftex', ['-output-format=dvi', '-interaction=nonstopmode', '&myefmt', 'use.tex'], b''),
        ],
    })

    # Format-loaded cases (using per-binary dumped plain, etex, pdfetex, latex formats)
    plain_doc = r"""
\centerline{\bf Plain \TeX\ Parity Test}
\bigskip
Here is a paragraph with math $\sum_{n=1}^\infty {1\over n^2} = {\pi^2\over 6}$,
ligatures (difficult office waffle), and a footnote.\footnote{$^1$}{A note.}
$$\int_0^\infty e^{-x^2}\,dx = {\sqrt{\pi}\over 2} \eqno(1)$$
\halign{#\hfil&\quad#\hfil\cr
  Alpha&123\cr
  Beta&456\cr
}
\bye
"""
    out.append({
        'name': 'plain-tex-doc',
        'prog': 'tex',
        'fmt': 'plain',
        'files': {'doc.tex': plain_doc},
        'args': ['-interaction=nonstopmode', '-output-comment=parity', 'doc.tex'],
    })
    out.append({
        'name': 'plain-tex-tracingall',
        'prog': 'tex',
        'fmt': 'plain',
        'files': {'doc.tex': '\\tracingall\nHello $x+1$.\n\\bye\n'},
        'args': ['-interaction=nonstopmode', '-output-comment=parity', 'doc.tex'],
    })
    out.append({
        'name': 'etex-fmt-doc',
        'prog': 'etex',
        'fmt': 'etex',
        'files': {'doc.tex': plain_doc.replace('\\bye', '\\message{ETEX=\\the\\eTeXversion\\eTeXrevision}\\bye')},
        'args': ['-interaction=nonstopmode', '-synctex=1', 'doc.tex'],
        'same_dir': True,
    })
    out.append({
        'name': 'pdftex-dvi-fmt-doc',
        'prog': 'pdftex',
        'fmt': 'pdfetex',
        'files': {'doc.tex': plain_doc},
        'args': ['-output-format=dvi', '-interaction=nonstopmode', '-synctex=-1', 'doc.tex'],
        'same_dir': True,
    })

    latex_doc = r"""\documentclass{article}
\begin{document}
\title{Parity Test}
\author{TeX Engine}
\date{Fixed Date}
\maketitle
\section{First}
Hello \LaTeX! Inline math $E=mc^2$, display:
\begin{equation}
  \sum_{k=0}^n \binom{n}{k} = 2^n
\end{equation}
\begin{itemize}
  \item First item with \emph{emphasis} and \textbf{bold}.
  \item Second item with \texttt{monospace}.
\end{itemize}
\begin{tabular}{|l|r|}
\hline
Name & Count \\
\hline
One & 1 \\
Two & 2 \\
\hline
\end{tabular}
\input{sec2}
\end{document}
"""
    # Avoid \binom (needs amsmath); use {n \choose k}
    latex_doc = latex_doc.replace(r'\binom{n}{k}', r'{n \choose k}')
    sec2 = '\\section{Second}\nIncluded section with a rule \\rule{1cm}{0.5pt} and \\fbox{box}.\n'

    out.append({
        'name': 'latex-article-synctex-gz',
        'prog': 'latex',
        'fmt': 'latex',
        'files': {'doc.tex': latex_doc, 'sec2.tex': sec2},
        'args': ['-interaction=nonstopmode', '-synctex=1', '-recorder', 'doc.tex'],
        'same_dir': True,
    })
    out.append({
        'name': 'latex-article-synctex-plain',
        'prog': 'latex',
        'fmt': 'latex',
        'files': {'doc.tex': latex_doc, 'sec2.tex': sec2},
        'args': ['-interaction=nonstopmode', '-synctex=-1', '-file-line-error', 'doc.tex'],
        'same_dir': True,
    })
    out.append({
        'name': 'latex-error-recovery',
        'prog': 'latex',
        'fmt': 'latex',
        'files': {'doc.tex': '\\documentclass{article}\n\\begin{document}\n\\nosuchcommand{x}\nOK.\n\\end{document}\n'},
        'args': ['-interaction=nonstopmode', '-file-line-error', 'doc.tex'],
    })

    # Format path/suffix, &fmt, %&fmt, -progname, -jobname parity cases
    dump_step = ('tex', ['-ini', '-jobname=myfmt', '-interaction=nonstopmode', r'\catcode`{=1\catcode`}=2\dump'], b'')
    for label, step2_args in [
        ('fmt-dot-slash-ext', ['-fmt=./myfmt.fmt', '-interaction=nonstopmode', r'\end']),
        ('fmt-dot-slash-bare', ['-fmt=./myfmt', '-interaction=nonstopmode', r'\end']),
        ('fmt-name-ext', ['-fmt=myfmt.fmt', '-interaction=nonstopmode', r'\end']),
        ('fmt-amp-ext', ['&./myfmt.fmt', r'\end']),
        ('fmt-amp-bare', ['&./myfmt', r'\end']),
        ('fmt-progname-ext', ['-progname=foo', '-fmt=./myfmt.fmt', '-interaction=nonstopmode', r'\end']),
        ('fmt-jobname-dot', ['-fmt=./myfmt.fmt', '-jobname=./a.b', '-interaction=nonstopmode', r'\message{JOB=\jobname}\end']),
        ('fmt-missing-ext', ['-fmt=./missing.fmt', '-interaction=nonstopmode', r'\end']),
    ]:
        out.append({
            'name': 'tex-' + label,
            'prog': 'tex',
            'env': {'MKTEXFMT': '0'},
            'two_step': [dump_step, ('tex', step2_args, b'')],
        })
    out.append({
        'name': 'tex-firstline-dot-slash',
        'prog': 'tex',
        'files': {'p.tex': '%&./myfmt\n\\end\n'},
        'env': {'MKTEXFMT': '0'},
        'two_step': [dump_step, ('tex', ['-parse-first-line', '-interaction=nonstopmode', 'p.tex'], b'')],
    })
    out.append({
        'name': 'pdftex-fmt-dot-slash-ext',
        'prog': 'pdftex',
        'env': {'MKTEXFMT': '0'},
        'two_step': [
            ('pdftex', ['-ini', '-jobname=myfmt', '-interaction=nonstopmode', r'\catcode`{=1\catcode`}=2\dump'], b''),
            ('pdftex', ['-fmt=./myfmt.fmt', '-interaction=nonstopmode', r'\end'], b''),
        ],
    })

    for c in out:
        c.setdefault('files', {})
    return out


MEM_LINE_RE = re.compile(r'^\s*\d+ words of memory out of \d+$')
UNTOUCHED_RE = re.compile(r'(still untouched: )\d+')


def normalize_log(data):
    """Mask only the two allocator-dependent numbers allowed by the spec."""
    lines = data.decode('latin-1').split('\n')
    out = []
    for line in lines:
        if MEM_LINE_RE.match(line):
            out.append(' <MEM> words of memory out of <MAX>')
        else:
            out.append(UNTOUCHED_RE.sub(r'\1<N>', line))
    return '\n'.join(out).encode('latin-1')


def prepare_formats(bin_dir, fmt_dir, needed):
    os.makedirs(fmt_dir, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
    env.update(FIXED_ENV, PATH=bin_dir + ':/usr/bin:/bin')
    specs = {
        'plain': ('tex', ['-ini', '-jobname=tex', '-progname=tex', '-interaction=nonstopmode', 'tex.ini']),
        'etex': ('etex', ['-ini', '-jobname=etex', '-progname=etex', '-interaction=nonstopmode', '*etex.ini']),
        'pdfetex': ('pdftex', ['-ini', '-jobname=pdftex', '-progname=pdftex', '-interaction=nonstopmode', '*pdfetex.ini']),
        'latex': ('pdftex', ['-ini', '-jobname=latex', '-progname=latex', '-interaction=nonstopmode', '*latex.ini']),
    }
    def dump_one(key):
        prog, args = specs[key]
        exe = os.path.join(bin_dir, prog)
        r = subprocess.run([prog] + args, cwd=fmt_dir, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=120, executable=exe)
        if r.returncode != 0:
            raise RuntimeError(f'Failed to dump format with {exe} {args}: rc={r.returncode}\n{r.stdout.decode("latin-1")}\n{r.stderr.decode("latin-1")}')
    with ThreadPoolExecutor(max_workers=len(needed) or 1) as pool:
        for fut in [pool.submit(dump_one, k) for k in sorted(needed)]:
            fut.result()


def run_case_one(bin_dir, fmt_dir, work_dir, case):
    if os.path.exists(work_dir):
        shutil.rmtree(work_dir)
    os.makedirs(work_dir)
    files = case.get('files', {})
    for name, data in files.items():
        p = os.path.join(work_dir, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if data is None:
            os.makedirs(p, exist_ok=True)
        else:
            with open(p, 'wb') as f:
                f.write(data.encode() if isinstance(data, str) else data)
    e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
    e.update(FIXED_ENV)
    e.update(case.get('env', {}))
    e['PATH'] = bin_dir + ':/usr/bin:/bin'
    if case.get('alone'):  # without the other programs of TeX Live
        os.mkdir(os.path.join(work_dir, 'alone'))
        os.symlink(os.path.join(bin_dir, case['prog']), os.path.join(work_dir, 'alone', case['prog']))
        e['PATH'] = './alone:/usr/bin:/bin'
    if case.get('fmt'):
        e['TEXFORMATS'] = fmt_dir + ':'
    steps = case.get('two_step')
    if not steps:
        steps = [(case['prog'], case['args'], case.get('stdin', b''))]
    got = {}
    for idx, (prog, args, stdin_bytes) in enumerate(steps):
        suffix = '' if len(steps) == 1 else f'.step{idx}'
        try:
            r = subprocess.run([prog] + args, cwd=work_dir, env=e, input=stdin_bytes,
                               capture_output=True, timeout=60, executable=os.path.join(bin_dir, prog))
            got['status' + suffix] = str(r.returncode).encode()
            got['stdout' + suffix] = r.stdout
            got['stderr' + suffix] = r.stderr
        except subprocess.TimeoutExpired:
            got['status' + suffix] = b'timeout'
            got['stdout' + suffix] = b''
            got['stderr' + suffix] = b''
    for base, _, names in os.walk(work_dir):
        for n in names:
            p = os.path.join(base, n)
            rel = os.path.relpath(p, work_dir)
            if rel.endswith('.fmt') or os.path.islink(p):
                continue
            with open(p, 'rb') as f:
                data = f.read()
            orig = files.get(rel)
            if orig is None or data != (orig.encode() if isinstance(orig, str) else orig):
                got[rel] = data
    rd = os.path.realpath(work_dir).encode()
    db = work_dir.encode()
    bb = bin_dir.encode()
    fb = fmt_dir.encode()
    cleaned = {}
    for k, v in got.items():
        if k.endswith('.gz') or (len(v) >= 2 and v[:2] == b'\x1f\x8b'):
            cleaned[k] = v
        else:
            v = v.replace(rd, b'WORK').replace(db, b'WORK').replace(bb, b'BIN').replace(fb, b'FMTS')
            if k.endswith('.log') or k.startswith('stdout'):
                v = normalize_log(v)
            cleaned[k] = v
    return cleaned


def run_pair(rel_bin, new_bin, rel_fmt, new_fmt, case):
    with tempfile.TemporaryDirectory() as top:
        if case.get('same_dir'):
            w = os.path.join(top, 'w')
            a = run_case_one(rel_bin, rel_fmt, w, case)
            b = run_case_one(new_bin, new_fmt, w, case)
        else:
            a = run_case_one(rel_bin, rel_fmt, os.path.join(top, 'rel'), case)
            b = run_case_one(new_bin, new_fmt, os.path.join(top, 'new'), case)
    return a, b


def main():
    ap = argparse.ArgumentParser(description='Run tex/etex/pdftex(dvi)/latex parity suite.')
    ap.add_argument('-k', default='', help='only run cases containing SUBSTRING')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--new-bin', default=DEFAULT_NEW_BIN, help='directory containing Blood engine symlinks')
    ap.add_argument('-j', type=int, default=6, help='parallel workers')
    o = ap.parse_args()
    o.new_bin = os.path.abspath(o.new_bin)

    all_cases = [c for c in full_cases() if o.k in c['name']]
    need_fmts = {c['fmt'] for c in all_cases if c.get('fmt')}

    with tempfile.TemporaryDirectory() as ftop:
        rel_fmt = os.path.join(ftop, 'rel_fmts')
        new_fmt = os.path.join(ftop, 'new_fmts')
        if need_fmts:
            print('Dumping formats for release and blood binaries...', flush=True)
            with ThreadPoolExecutor(2) as pool:
                f1 = pool.submit(prepare_formats, REL_BIN, rel_fmt, need_fmts)
                f2 = pool.submit(prepare_formats, o.new_bin, new_fmt, need_fmts)
                f1.result()
                f2.result()

        bad = 0
        with ThreadPoolExecutor(o.j) as pool:
            futs = [(c, pool.submit(run_pair, REL_BIN, o.new_bin, rel_fmt, new_fmt, c)) for c in all_cases]
            for c, fut in futs:
                a, b = fut.result()
                wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
                if not wrong:
                    continue
                bad += 1
                print('DIFFERS %s: %s' % (c['name'], ', '.join(wrong)))
                for k in wrong:
                    va, vb = a.get(k, b'(no file)'), b.get(k, b'(no file)')
                    if k.endswith('.gz') or (va[:2] == b'\x1f\x8b' and vb[:2] == b'\x1f\x8b'):
                        try:
                            ua, ub = gzip.decompress(va), gzip.decompress(vb)
                            print(f'    {k}: gz len {len(va)} vs {len(vb)}, uncompressed equal? {ua == ub}')
                            if ua != ub:
                                x, y = ua.decode('latin-1').split('\n'), ub.decode('latin-1').split('\n')
                                lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
                                print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:14])))
                        except Exception as ex:
                            print(f'    {k}: gz error {ex}')
                    else:
                        x, y = va.decode('latin-1').split('\n'), vb.decode('latin-1').split('\n')
                        lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
                        print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:14])))
        print('%d cases, %d differ' % (len(all_cases), bad))
        return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
