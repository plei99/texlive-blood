import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('version', {}, ['-v'], {})
    yield ('unknown_opt', {}, ['-Z'], {})
    yield ('missing_e_arg', {}, ['-e'], {})
    yield ('missing_file', {}, ['nosuch.tex'], {})
    yield ('empty_stdin', {}, [], {})

    tfile = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/detex/test.tex')
    if os.path.exists(tfile):
        with open(tfile, 'rb') as f:
            tdata = f.read()
        for name, args in [
            ('upstream_default', ['test.tex']),
            ('upstream_latex', ['-l', 'test.tex']),
            ('upstream_tex', ['-t', 'test.tex']),
            ('upstream_word', ['-w', 'test.tex']),
            ('upstream_cite', ['-c', 'test.tex']),
            ('upstream_space', ['-s', 'test.tex']),
            ('upstream_replace', ['-r', 'test.tex']),
            ('upstream_srcloc', ['-1', 'test.tex']),
            ('upstream_env', ['-e', 'equation', 'test.tex']),
        ]:
            yield (name, {'test.tex': tdata}, args, {})

    sample = b"""\\documentclass{article}
\\usepackage[utf8]{inputenc}
\\begin{document}
Hello ``world'' -- and --- `test' ,,quote'' \\% \\slash \\aa \\AE{} \\O{} \\ss !` ?` ~
Math $x = y \\leq z$ and $$a \\in b$$ and \\(c \\sim d\\) and \\[e \\neq f\\].
\\footnote[1]{A footnote {nested} here} and \\cite[p. 2]{knuth} and \\ref{sec:1}.
\\verb|raw \\macro $x$| and \\begin{verbatim}verb \\text\\end{verbatim}.
\\begin{equation}x=1\\end{equation}
\\section*{Intro}
\\input{sub}
\\includeonly{inc1}
\\include{inc1}
\\include{inc2}
\\end{document}
"""
    files = {
        'main.tex': sample,
        'sub.tex': b'From subfile.\n',
        'inc1.tex': b'Included one.\n',
        'inc2.tex': b'Not included.\n',
    }
    yield ('full_latex', files, ['main.tex'], {})
    yield ('full_nofollow', files, ['-n', 'main.tex'], {})
    yield ('full_replace', files, ['-r', 'main.tex'], {})
    yield ('full_srcloc', files, ['-1', 'main.tex'], {})
    yield ('full_cite_space', files, ['-c', '-s', 'main.tex'], {})
    yield ('full_word', files, ['-w', 'main.tex'], {})
    files = {'a.tex': b"\\begin{document}a\0b\0\n\\input{b}|\\input{\xe9\0x}\\includeonly{\xe9,b}\\include{\xe9.tex}\\include{c}\n"
                      b"\\begin{verbatim}a\0b\nc\\\0d\\end{verbatim}\\verb+a\0", 'b.tex': b"\\verb|in b"}
    yield ('bytes_and_included_verb', files, ['-1', 'a'], {})
    yield ('full_verb_eof', {'v.tex': b'\\documentclass{a}\\begin{document}\\verb|unclosed\n'}, ['v.tex'], {})
