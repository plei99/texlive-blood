#!/usr/bin/env python3
"""Runs the official latexmk and its Blood replacement on small projects, each through a sequence of runs with changes between them, and
compares after each step exit status, output and all files left (the times in `.fdb_latexmk` aside).

usage: latexmk.py [-k SUBSTRING] [-v] [--keep DIR] [--bin DIR] [--list]

Each case runs twice: with both outputs going to one place, which shows their order, and apart. The programs that latexmk starts are the
official ones for both sides. The new program gets no way to find the original one, so that a hand-over shows as a failure,
except in cases that ask for it.
"""
import argparse, difflib, gzip, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, 'texlive-release/bin')
OFFICIAL = os.path.join(BIN, 'universal-darwin')

DOC = '\\documentclass{article}\n%s\\begin{document}\n%s\n\\end{document}\n'


def doc(body, preamble=''):
    return DOC % (preamble + '\n' if preamble else '', body)


BIB = '''@book{knuth, author={Donald Knuth}, title={The TeXbook}, year=1984, publisher={Addison-Wesley}}
@article{lamport, author={Leslie Lamport}, title={Time and Clocks}, journal={CACM}, year=1978}
'''
CITING = doc('Text \\cite{knuth}.\n\\bibliographystyle{plain}\n\\bibliography{refs}')
INDEXED = doc('One\\index{one} two\\index{two}.\\printindex', '\\usepackage{makeidx}\\makeindex')
SECTIONS = doc('\\tableofcontents\n\\section{A}\\label{a}\nSee \\ref{b}.\n\\section{B}\\label{b}\nSee \\ref{a}.')
BIBLATEX = doc('Text \\autocite{knuth}.\\printbibliography', '\\usepackage[backend=%s]{biblatex}\\addbibresource{refs.bib}')
EPS = '%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 20 20\n%%EndComments\n0 0 moveto 20 20 lineto stroke\nshowpage\n%%EOF\n'
MP = 'beginfig(1); draw (0,0)--(%d,20); endfig; end\n'
MP_RULE = r"""add_cus_dep('mp', '1', 0, 'mpost');
sub mpost { return system("mpost -interaction=nonstopmode \"$_[0].mp\""); }
"""
GLOSSARY_RC = r"""
add_cus_dep('glo', 'gls', 0, 'run_makeglossaries');
add_cus_dep('acn', 'acr', 0, 'run_makeglossaries');

sub run_makeglossaries {
    my ($base_name, $path) = fileparse( $_[0] ); #handle -outdir param by splitting path and file, ...
    pushd $path; # ... cd-ing into folder first, then running makeglossaries ...
    my $return = 0;
    if ( $silent ) {
        $return = system("makeglossaries", "-q", $base_name);
    }
    else {
        $return = system("makeglossaries", $base_name);
    }
    popd; # ... and cd-ing back again
    return $return;
}

push @generated_exts, 'glo', 'gls', 'glg';
push @generated_exts, 'acn', 'acr', 'alg';
$clean_ext .= ' %R.ist %R.xdy';
"""


class Run:
    """A run of latexmk. `later` says that some seconds pass before."""
    def __init__(self, *args, env={}):
        self.args, self.env = args, env


class Write:
    def __init__(self, name, text):
        self.name, self.text = name, text


class Remove:
    def __init__(self, *names):
        self.names = names


def cases():
    """name, files, steps, and options for the comparison"""
    R, W, D = Run, Write, Remove
    plain = {'a.tex': doc('Hello.')}
    yield 'plain dvi', plain, [R('a'), R('a'), R('a.tex'), R('-g', 'a'), R('-c', 'a'), R('a'), R('-C', 'a')]
    yield 'plain pdf', plain, [R('-pdf', 'a'), R('-pdf', 'a'), W('a.tex', doc('Changed.')), R('-pdf', 'a'), R('-c'), R('-pdf'), R('-C')]
    for way in ('-xelatex', '-pdfxe', '-lualatex', '-pdflua', '-pdfdvi', '-ps', '-dvilua', '-xdv', '-latex', '-hnt'):
        yield 'way ' + way, plain, [R(way, 'a'), R(way, 'a'), R('-c', way, 'a'), R('-C', way, 'a')]
    yield 'two ways', plain, [R('-dvi', '-pdfdvi', 'a'), R('-ps', '-pdf-', 'a'), R('-ps', '-pdfdvi', 'a'), R('-pdf', '-ps', 'a')]
    yield 'silent', plain, [R('-silent', '-pdf', 'a'), R('-silent', '-pdf', 'a'), R('-quiet', '-g', '-pdf', 'a'), R('-silent', '-C')]
    yield 'sections', {'a.tex': SECTIONS}, [R('-pdf', 'a'), R('-pdf', 'a'), W('a.tex', SECTIONS.replace('{A}', '{Aa}')), R('-pdf', 'a'), R('-pdf', '-gt', 'a'), R('-pdf', '-gg', 'a')]
    yield 'bibtex', {'a.tex': CITING, 'refs.bib': BIB}, [
        R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985') + '\n'), R('-pdf', 'a'),
        W('a.tex', CITING.replace('Text', 'More \\cite{lamport}')), R('-pdf', 'a'), W('a.tex', CITING.replace('knuth', 'nobody')), R('-pdf', 'a'), R('-pdf', 'a'),
        R('-bibtex', '-c', 'a'), R('-pdf', 'a'), R('-C', '-bibtex', 'a')]
    yield 'bibtex missing bib', {'a.tex': CITING}, [R('-pdf', 'a'), R('-pdf', 'a'), R('-bibtex', '-pdf', 'a'), W('refs.bib', BIB), R('-pdf', 'a'), D('refs.bib'), R('-pdf', 'a'), R('-bibtex-cond1', '-C', 'a')]
    yield 'bibtex off', {'a.tex': CITING, 'refs.bib': BIB}, [R('-bibtex-', '-pdf', 'a'), R('-pdf', 'a'), R('-nobibtex', '-g', '-pdf', 'a')]
    yield 'bibtex error', {'a.tex': CITING, 'refs.bib': BIB.replace('title={The', 'title={{The')}, [R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB), R('-pdf', 'a')]
    yield 'bibtex style', {'a.tex': CITING.replace('{plain}', '{nostyle}'), 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'biber', {'a.tex': BIBLATEX % 'biber', 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', 'a'), R('-pdf', '-silent', '-g', 'a'), D('refs.bib'), R('-pdf', 'a'), R('-C', 'a')]
    yield 'biber missing entry', {'a.tex': (BIBLATEX % 'biber').replace('knuth', 'nobody'), 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'biblatex bibtex', {'a.tex': BIBLATEX % 'bibtex', 'refs.bib': BIB}, [R('-pdf', 'a'), R('-pdf', 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', 'a'), R('-c', 'a')]
    yield 'index', {'a.tex': INDEXED}, [R('-pdf', 'a'), R('-pdf', 'a'), W('a.tex', INDEXED.replace('{one}', '{none}')), R('-pdf', 'a'), R('-silent', '-g', '-pdf', 'a'), R('-c', 'a')]
    yield 'index error', {'a.tex': INDEXED.replace('{one}', '{a!b!c!d!e}')}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'index outdir', {'a.tex': INDEXED}, [R('-pdf', '-outdir=out', 'a'), R('-pdf', '-outdir=out', 'a'), R('-C', '-outdir=out', 'a')]
    yield 'error', {'a.tex': doc('\\undefined')}, [
        R('-pdf', '-interaction=nonstopmode', 'a'), R('-pdf', 'a'), R('-pdf', '-f', '-interaction=nonstopmode', 'a'), R('-f', '-pdf', 'a'), W('a.tex', doc('Good.')), R('-pdf', 'a')]
    yield 'error halt', {'a.tex': doc('\\undefined')}, [R('-pdf', '-halt-on-error', '-file-line-error', 'a'), R('-pdf', '-halt-on-error', 'a'), R('-pdf', '-silent', 'a')]
    yield 'error later', {'a.tex': SECTIONS}, [R('-pdf', 'a'), W('a.tex', SECTIONS.replace('See', '\\oops See')), R('-pdf', '-interaction=nonstopmode', 'a'), W('a.tex', SECTIONS), R('-pdf', 'a')]
    yield 'include', {'a.tex': doc('\\include{one}\\include{sub/two}\\input{three}'), 'one.tex': 'One\n', 'sub/two.tex': 'Two\n', 'three.tex': 'Three\n'}, [
        R('-pdf', 'a'), R('-pdf', 'a'), W('sub/two.tex', 'Other\n'), R('-pdf', 'a'), D('three.tex'), R('-pdf', '-interaction=nonstopmode', 'a'), R('-C')]
    yield 'include outdir', {'a.tex': doc('\\include{one}\\include{sub/two}'), 'one.tex': 'One\n', 'sub/two.tex': 'Two\n'}, [
        R('-pdf', '-outdir=out', '-interaction=nonstopmode', 'a'), R('-pdf', '-outdir=out', 'a'), R('-c', '-outdir=out', 'a'), R('-C', '-outdir=out', 'a')]
    yield 'missing input', {'a.tex': doc('\\input{lost}')}, [R('-pdf', '-interaction=nonstopmode', 'a'), W('lost.tex', 'Found.'), R('-pdf', 'a')]
    yield 'missing package', {'a.tex': doc('Hi', '\\usepackage{lost}')}, [R('-pdf', '-interaction=nonstopmode', 'a'), W('lost.sty', '\\relax'), R('-pdf', 'a'), W('lost.sty', '\\relax\\relax'), R('-pdf', 'a')]
    yield 'missing figure', {'a.tex': doc('\\includegraphics{pic}', '\\usepackage{graphicx}')}, [R('-pdf', '-interaction=nonstopmode', 'a'), R('-pdf', '-interaction=nonstopmode', 'a')]
    yield 'eps figure', {'a.tex': doc('\\includegraphics{pic}', '\\usepackage{graphicx}'), 'pic.eps': EPS}, [R('-dvi', 'a'), R('-ps', 'a'), W('pic.eps', EPS.replace('20 20 l', '10 20 l')), R('-ps', 'a')]
    yield 'make', {'a.tex': doc('\\input{made}'), 'makefile': 'made.tex: src\n\tcp src made.tex\n', 'src': 'Made.\n'}, [
        R('-pdf', '-use-make', '-interaction=nonstopmode', 'a'), R('-pdf', '-use-make', 'a'), R('-pdf', '-use-make-', 'a')]
    yield 'mpost', {'a.tex': doc('\\includegraphics{fig.1}', '\\usepackage{graphicx}\\DeclareGraphicsRule{*}{mps}{*}{}'), 'fig.mp': MP % 10, '.latexmkrc': MP_RULE}, [
        R('-pdf', '-interaction=nonstopmode', 'a'), R('-pdf', 'a'), W('fig.mp', MP % 15), R('-pdf', 'a'), D('fig.mp'), R('-pdf', 'a'), R('-C')]
    yield 'glossaries', {'a.tex': doc('\\gls{tex} \\acrshort{ab}\\printglossaries', '\\usepackage[acronym]{glossaries}\\makeglossaries\\newglossaryentry{tex}{name=TeX,description=x}\\newacronym{ab}{AB}{A B}'), '.latexmkrc': GLOSSARY_RC}, [
        R('-pdf', 'a'), R('-pdf', 'a'), R('-pdf', '-outdir=out', 'a'), R('-silent', '-g', '-pdf', 'a'), R('-c', 'a')]
    yield 'nomencl', {'a.tex': doc('$x$\\nomenclature{$x$}{thing}\\printnomenclature', '\\usepackage{nomencl}\\makenomenclature'), 'latexmkrc': r"""
@cus_dep_list = (@cus_dep_list, "nlo nls 0 makenlo2nls");
sub makenlo2nls { system("makeindex -s nomencl.ist -o \"$_[0].nls\" \"$_[0].nlo\""); }
"""}, [R('-pdf', 'a'), R('-pdf', 'a')]
    for name, args in (('outdir', ['-outdir=out']), ('auxdir', ['-auxdir=aux']), ('both', ['-auxdir=aux', '-outdir=out']), ('out2', ['-out2dir=final']), ('deep', ['-outdir=x/y/z']),
                       ('no emulation', ['-emulate-aux-dir-', '-auxdir=aux', '-outdir=out'])):
        yield 'dirs ' + name, {'a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', *args, 'a'), R('-pdf', *args, 'a'), W('refs.bib', BIB.replace('1984', '1985')), R('-pdf', *args, 'a'), R('-c', *args, 'a'), R('-C', *args, 'a')]
    yield 'dirs blocked', {'a.tex': doc('x'), 'out': 'file'}, [R('-pdf', '-outdir=out', 'a')]
    yield 'dirs report', {'a.tex': doc('x')}, [R('-pdf', '-dir-report', '-auxdir=aux', 'a'), R('-dir-report-only', '-outdir=o', 'a')]
    yield 'cd', {'sub/a.tex': CITING, 'sub/refs.bib': BIB, 'sub/b.tex': doc('b')}, [R('-cd', '-pdf', 'sub/a'), R('-cd', '-pdf', 'sub/a.tex', 'sub/b.tex'), R('-cd', '-silent', '-pdf', '-outdir=o', 'sub/b'), R('-cd', '-C', 'sub/a')]
    yield 'no cd', {'sub/a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', 'sub/a'), R('-pdf', 'sub/a')]
    yield 'several', {'a.tex': doc('a'), 'b.tex': doc('\\undefined'), 'c.tex': doc('c')}, [R('-pdf', '-interaction=nonstopmode'), R('-pdf'), R('-pdf', '-f', '-interaction=nonstopmode', 'c', 'b'), R('-c'), R('-C')]
    yield 'jobname', {'a.tex': CITING, 'refs.bib': BIB, 'b.tex': doc('b')}, [R('-pdf', '-jobname=job', 'a'), R('-pdf', '-jobname=x-%A', 'a', 'b'), R('-pdf', '-jobname=x', 'a', 'b'), R('-jobname=%B', 'a'), R('-C', '-jobname=job', 'a')]
    yield 'spaces', {'my file.tex': CITING, 'refs.bib': BIB}, [R('-pdf', 'my file'), R('-pdf', 'my file.tex'), R('-c', 'my file')]
    yield 'bad names', {'a.tex': doc('a')}, [R('a$b'), R('nope'), R('-cd', 'nope'), R('-f', '-interaction=nonstopmode', 'nope'), R('"a"'), R('"a'), R('&a')]
    yield 'bad options', {'a.tex': doc('a')}, [R('-foo', 'a'), R('-pv', '-p', 'a'), R('-print=x', 'a'), R('-output-format=x', 'a'), R('-deps-escape=x', 'a'), R('-pvc', 'a', 'b'), R('-r', 'none', 'a'), R('-parallel=x', 'a')]
    yield 'nothing there', {}, [R(), R('-pdf'), R('-pvc'), R('-v'), R('-help'), R('--version')]
    yield 'undefined refs', {'a.tex': doc('\\ref{x} \\cite{y} \\ref{z}\\label{d}\\label{d}')}, [R('-pdf', 'a'), R('-pdf', 'a'), R('-Werror', '-g', '-pdf', 'a'), R('-logfilewarnings-', '-g', '-pdf', 'a')]
    yield 'many warnings', {'a.tex': doc(' '.join('\\ref{x%d}' % i for i in range(12)))}, [R('-pdf', 'a')]
    yield 'never settles', {'a.tex': doc('\\newwrite\\w\\immediate\\openin\\w=n.dat \\newcount\\n \\n=0 \\ifeof\\w\\else\\read\\w to\\x \\n=\\x\\fi\\closein\\w \\advance\\n by 1 '
                                         '\\immediate\\openout\\w=n.dat \\immediate\\write\\w{\\the\\n}\\immediate\\closeout\\w \\label{l\\the\\n}\\the\\n')}, [R('-pdf', 'a'), R('-pdf', 'a')]
    yield 'reports', {'a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', '-deps', 'a'), R('-pdf', '-deps', '-MP', 'a'), R('-pdf', '-deps-out=d.mk', 'a'), R('-M', '-MF', 'e.mk', '-pdf', 'a'), R('-pdf', '-rules', 'a'), R('-pdf', '-g', '-rules', 'a')]
    yield 'time', {'a.tex': doc('a'), 'b.tex': doc('b')}, [R('-pdf', '-time', 'a'), R('-pdf', '-time', 'a', 'b')]
    yield 'passed options', {'a.tex': doc('a')}, [R('-pdf', '-synctex=1', '-shell-escape', '-file-line-error', '-interaction=nonstopmode', 'a'), R('-C', 'a'), R('--pdf', '--synctex=-1', 'a'), R('-latexoption=-draftmode', '-pdf', 'a')]
    yield 'pretex', {'a.tex': doc('\\ifdefined\\zz yes\\fi')}, [R('-pdf', '-usepretex=\\def\\zz{}', 'a'), R('-pdf', '-pretex=\\def\\zz{}', '-usepretex', '-g', 'a')]
    yield 'commands', {'a.tex': doc('a')}, [R('-pdf', '-pdflatex=pdflatex -interaction=batchmode', 'a'), R('-pdf', '-g', '-pdflatex=nosuchprogram %O %S', 'a'), R('-pdf', '-g', '-pdflatex=false', 'a'), R('-pdf', '-g', '-pdflatex=echo hi; pdflatex %O %S', 'a')]
    yield 'pdflatex makes dvi', {'a.tex': doc('a', '\\pdfoutput=0')}, [R('-pdf', 'a'), R('-pdf', 'a'), R('-ps', 'a')]
    yield 'latex makes pdf', {'a.tex': doc('a', '\\pdfoutput=1')}, [R('-pdfdvi', 'a'), R('-dvi', 'a'), R('-pdf', 'a')]
    yield 'print and view', {'a.tex': doc('a'), 'latexmkrc': "$pdf_previewer = 'echo VIEW %O %S';\n$lpr_pdf='echo PRINT %S';\n"}, [R('-pdf', '-p', 'a'), R('-dvi', '-print=dvi', 'a'), R('-pdf', '-view=none', '-pv', 'a')]
    yield 'config', {'a.tex': doc('a'), 'latexmkrc': r"""# usual things
$pdf_mode = 1;        # tex -> pdf
$pdflatex = 'pdflatex -interaction=nonstopmode -synctex=1 %O %S';
@default_files = ('a.tex');
$out_dir = 'build';
$aux_dir = "$out_dir/aux";
$clean_ext = 'synctex.gz nav snm';
$ENV{'TZ'} = 'UTC';
ensure_path('TEXINPUTS', './tex//');
$bibtex_use = 2;
1;
"""}, [R(), R(), R('-c'), R('-e', '$out_dir="o"', '-g'), R('-e', '$pdflatex=~s/nonstop/batch/', '-g'), R('-norc', 'a'), R('-r', 'latexmkrc', '-C')]
    yield 'config hooks', {'a.tex': doc('a'), 'latexmkrc': r"""
$pdf_mode = 1;
$compiling_cmd = 'echo compiling %D';
$success_cmd = 'echo success';
$failure_cmd = 'echo failure %R';
$warning_cmd = "echo warning";
"""}, [R('a'), R('a'), W('a.tex', doc('\\ref{q}')), R('a'), W('a.tex', doc('\\undefined')), R('-interaction=nonstopmode', 'a')]
    yield 'config internal', {'a.tex': CITING, 'refs.bib': BIB, 'latexmkrc': r"""
$pdf_mode = 1;
$pdflatex = 'internal mylatex %R %O %S';
sub mylatex {
    my ($root, @args) = @_;
    print "ROOT $root\n";
    return system 'pdflatex', @args;
}
END { }
""".replace('END { }\n', '')}, [R('a'), R('a')]
    yield 'filters', {'a.tex': doc('a'), 'latexmkrc': "$ps_filter = 'cat';\n$dvi_filter='cat %S > %D';\n"}, [R('-ps', 'a'), R('-ps', 'a'), R('-C')]
    yield 'old files', {'a.tex': CITING, 'refs.bib': BIB}, [R('-pdf', 'a'), D('a.fdb_latexmk'), R('-pdf', 'a'), D('a.aux'), R('-pdf', 'a'), W('a.fdb_latexmk', 'junk\n'), R('-pdf', 'a'), W('a.fdb_latexmk', '# Fdb version 3\n'), R('-pdf', 'a'), R('-CF', '-pdf', 'a')]
    yield 'deleted results', {'a.tex': SECTIONS}, [R('-pdf', 'a'), D('a.pdf'), R('-pdf', 'a'), D('a.toc'), R('-pdf', 'a'), D('a.log'), R('-pdf', 'a'), D('a.tex'), R('-pdf', 'a')]


def options():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('-k', default='', help='only cases with this in their name')
    p.add_argument('-v', action='store_true', help='show differences')
    p.add_argument('--keep', help='leave the projects in this directory')
    p.add_argument('--bin', default='latexmk', help='directory in texlive-release/bin with the new program')
    p.add_argument('--list', action='store_true')
    return p.parse_args()


def environment(side, where, home, scripts):
    first = {'old': OFFICIAL, 'new': os.path.join(BIN, where)}[side]
    env = {'PATH': ':'.join([first, OFFICIAL, '/usr/bin', '/bin', '/usr/sbin', '/sbin']), 'HOME': home, 'USER': os.environ.get('USER', 'me'), 'TMPDIR': home, 'LANG': 'en_US.UTF-8',
           'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'TEXMFVAR': os.path.join(home, 'var'), 'TEXMFHOME': os.path.join(home, 'texmf'), 'TEXMFCONFIG': os.path.join(home, 'conf'),
           'TEXMFCACHE': os.path.join(ROOT, 'build/instant/latexmk/cache')}
    if side == 'new' and not scripts:
        env['TEXMFSCRIPTS'] = '/nowhere'
    return env


def normal(data, top):
    """Without what differs between any two runs."""
    data = data.replace(b'/private' + top.encode(), b'TOP').replace(top.encode(), b'TOP')
    data = re.sub(rb'(?<![\w.])1[6-9]\d{8}(\.\d+)?', b'TIME', data)
    data = re.sub(rb'/ID ?\[.*?\]', b'/ID', data, flags=re.S)
    data = re.sub(rb'(time|Processing time|invoked rules|other|clock time|processing time) = -?[\d.]+', rb'\1 = N', data)
    data = re.sub(rb'(#latexmk-\S*?-)\w{4}', rb'\1XXXX', data)
    data = re.sub(rb'(?m)^(DEBUG|INFO) - .*?(biber-darwin|This is Biber|Logfile)', rb'\2', data)
    data = re.sub(rb'(?m)(^|(?<=Biber warning: ))\[\d+\] (\w+\.(pm|pl|exe)|Biber|main|biber-darwin):\d+> ', rb'', data)
    data = re.sub(rb'=== \w{3} \w{3} \d\d?, \d{4}, [\d:]+', b'=== DATE', data)
    # Biber says these in any order
    data = re.sub(rb'(?m)(^INFO - Overriding locale .*\n){2,}', lambda m: b''.join(sorted(m[0].splitlines(True))), data)
    data = re.sub(rb'(?m)biber_tmp_\w+|/par-\w+/\S*', b'TMP', data)
    return re.sub(rb"(?m)^(===Rules:\n)((?:Rule '.*\n|  .*\n)*)", sorted_rules, data)


def sorted_rules(m):
    """The list for -rules, which the original gives in the order of Perl's hashes."""
    rules = []
    for block in re.split(rb"(?m)^(?=Rule ')", m[2])[1:]:
        head, made = block.split(b'  and generates:\n')
        rules.append(head + b'  and generates:\n' + b''.join(sorted(made.splitlines(True))))
    return m[1] + b''.join(sorted(rules))


def everything(d, top):
    files = {}
    for at, dirs, names in os.walk(d):
        for n in dirs:
            files[os.path.relpath(os.path.join(at, n), d) + '/'] = b''
        for n in names:
            p = os.path.join(at, n)
            with open(p, 'rb') as f:
                data = f.read()
                files[os.path.relpath(p, d)] = normal(gzip.decompress(data) if n.endswith('.gz') else data, top)
    return files


def play(side, top, files, steps, joined, where, scripts=False):
    """Goes through the steps; gives for each what came out."""
    base = os.path.join(top, side)
    d, home = os.path.join(base, 'w'), os.path.join(base, 'home')
    os.makedirs(home)
    os.mkdir(d)
    for name, text in files.items():
        p = os.path.join(d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(text)
    env = environment(side, where, home, scripts)
    results = []
    for s in steps:
        if isinstance(s, Write):
            with open(os.path.join(d, s.name), 'w') as f:
                f.write(s.text)
        elif isinstance(s, Remove):
            for n in s.names:
                if os.path.exists(os.path.join(d, n)):
                    os.remove(os.path.join(d, n))
        else:
            try:
                p = subprocess.run(['latexmk', *s.args], cwd=d, env=dict(env, **s.env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if joined else subprocess.PIPE, timeout=240, executable=os.path.join(env['PATH'].split(':')[0], 'latexmk'))
                results.append((' '.join(s.args), p.returncode, normal(p.stdout, base), normal(p.stderr or b'', base), everything(d, base)))
            except subprocess.TimeoutExpired:
                results.append((' '.join(s.args), 'timeout', b'', b'', {}))
    return results


def differences(old, new, show):
    found = []
    for i, (a, b) in enumerate(zip(old, new)):
        bad = []
        if a[1] != b[1]:
            bad.append('exit status %s, not %s' % (b[1], a[1]))
        for what, x, y in [('stdout', a[2], b[2]), ('stderr', a[3], b[3])] + [(n, a[4].get(n), b[4].get(n)) for n in sorted(a[4].keys() | b[4].keys())]:
            if x == y:
                continue
            if x is None or y is None:
                bad.append('%s is %s' % (what, 'missing' if y is None else 'too much'))
                continue
            bad.append(what)
            if show:
                bad += ['    ' + l for l in list(difflib.unified_diff(x.decode('utf-8', 'replace').splitlines(), y.decode('utf-8', 'replace').splitlines(), 'old', 'new', lineterm='', n=2))[2:60]]
        if bad:
            found.append('  step %d: latexmk %s' % (i + 1, a[0]))
            found += ['    ' + x for x in bad]
    return found


def check(case, o):
    name, files, steps = case[:3]
    scripts = len(case) > 3 and case[3]
    found = []
    for joined in (True, False):
        top = os.path.realpath(tempfile.mkdtemp())
        try:
            old, new = (play(side, top, files, steps, joined, o.bin, scripts) for side in ('old', 'new'))
            found += differences(old, new, o.v)
        finally:
            if o.keep:
                to = os.path.join(o.keep, re.sub(r'\W+', '_', name) + ('_joined' if joined else ''))
                shutil.rmtree(to, ignore_errors=True)
                shutil.copytree(top, to, symlinks=True)
            shutil.rmtree(top)
        if found:
            break
    return name, sum(isinstance(s, Run) for s in steps), found


def main():
    o = options()
    todo = [c for c in cases() if o.k in c[0]]
    if o.list:
        return print('\n'.join(c[0] for c in todo))
    began = time.time()
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
        results = list(pool.map(lambda c: check(c, o), todo))
    for name, _, found in results:
        if found:
            print('%s\n%s' % (name, '\n'.join(found)))
    good = [r for r in results if not r[2]]
    print('latexmk: %d of %d cases are the same (%d runs in each of two ways), %.0f s' % (len(good), len(results), sum(r[1] for r in results), time.time() - began))
    return len(good) != len(results)


if __name__ == '__main__':
    sys.exit(main())
