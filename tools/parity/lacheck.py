import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('too_many_args', {}, ['a', 'b'], {})
    yield ('missing_file', {}, ['nosuch'], {})

    tdir = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/lacheck')
    for fname in ('test.tex', 'test-def.tex'):
        p = os.path.join(tdir, fname)
        if os.path.exists(p):
            with open(p, 'rb') as f:
                data = f.read()
            yield ('upstream_' + fname, {fname: data}, [fname], {})

    yield ('include_files', {
        'main.tex': b'\\begin{document}\n\\input{sub}\n\\input{foo.sty}\n\\input{missing}\n\\end{document}\n',
        'sub.tex': b'Hello ... world !\n',
    }, ['main'], {})

    yield ('verbatim_and_verb', {
        'v.tex': b'\\begin{verbatim}\n\ttab here\n\\end{verbatim}\n\\verb|line1\nline2|\n',
    }, ['v.tex'], {})

    yield ('math_mismatch', {
        'm.tex': b'$$x $ y.$ \\(z$ $a\\) x,...,y \\cdots\\;, \\verb*\nq*\n\\ \n\\space \\left \\\n',
    }, ['m'], {})
    yield ('bytes', {
        'b.tex': b'\\begin{caf\xe9}\\end{caf\xc3\xa9} \xe6i.e. x\n\\foo@\x00 a\xe6`\xff.$\x00 ~\\input{\xe9}\n\\bgroup ~\n',
    }, ['b'], {})
    yield ('directory', {}, ['.'], {})
    yield ('endinput_in_definition', {
        'a.tex': b'\\def\\a{\\input{b}\n}\\input{b}!\\input{b}\n',
        'b.tex': b'\\newcommand{\\b}{{{\n',
    }, ['a'], {})

    yield ('math_and_italic', {
        'm.tex': b'{\\it hello} world {\\it foo\\/} bar. {\\em x\\/}, foo\\/ bar.\n$$x = 1$$. $y.$ \\begin{x}\\end{y}\n',
    }, ['m.tex'], {})

    yield ('labels_dots_quotes', {
        'l.tex': b'\\label{bad label} a + ... + b, , \\cdots , c, \'bad\' good` ~ ~ \\ref{a} \\footnote{x}\n\\bf{arg} \\foo@bar \\def\\x{a\n',
    }, ['l.tex'], {})
