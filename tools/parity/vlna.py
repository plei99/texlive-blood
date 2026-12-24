import os

def cases():
    yield ('no_args', {}, [], {})
    yield ('bad_opt', {}, ['-z'], {})
    yield ('filter_empty', {}, ['-f'], {})
    yield ('filter_silent', {}, ['-f', '-s'], {})

    sample = b"""K lesu a k vod\\v{e} v noci u okna s v\\v{e}trem o p\\r{u}lnoci.
V lese (v noci) [s tebou] {z domu} ~k domu.
V
lese a v
noci.
\\bf{k} domu a \\emph{v} lese.
\\TeX a \\LaTeX v praxi.
Math $k a v$ and $$z a s$$ and \\begin{equation}k a v\\end{equation}.
\\verb|k a v| and \\begtt k a v \\endtt and \\begin{verbatim}k a v\\end{verbatim}.
% comment k a v
%~-
k a v
%~+
k a v
"""
    yield ('filter_stdout', {'in.tex': sample}, ['-f', 'in.tex'], {})
    yield ('filter_file', {'in.tex': sample}, ['-f', 'in.tex', 'out.tex'], {})
    yield ('filter_latex', {'in.tex': sample}, ['-f', '-l', 'in.tex'], {})
    yield ('filter_nomath_noverb', {'in.tex': sample}, ['-f', '-m', '-n', 'in.tex'], {})
    yield ('filter_custom_v_x', {'in.tex': sample}, ['-f', '-v', 'Aa', '-x', 'C2A0', 'in.tex'], {})
    yield ('filter_web', {'in.w': b'k a v @<k a v@> k a v @d k a v\n@ k a v\n'}, ['-f', '-w', 'in.w'], {})
    yield ('inplace_backup', {'a.tex': sample}, ['a.tex'], {})
    yield ('inplace_rmbackup', {'a.tex': sample}, ['-r', 'a.tex'], {})
    yield ('inplace_tilde_conflict', {'a~': sample}, ['a~'], {})
    yield ('mismatch_warning', {'bad.tex': b'Hello $k a v\n\nworld\n'}, ['-f', 'bad.tex'], {})
    yield ('mismatch_silent', {'bad.tex': b'Hello $k a v\n\nworld\n'}, ['-f', '-s', 'bad.tex'], {})
    yield ('missing_file', {}, ['-f', 'nope.tex'], {})
