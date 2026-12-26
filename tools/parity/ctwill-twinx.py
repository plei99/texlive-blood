"""ctwill-twinx: upstream ham.tex/ham.idx, multi-file merge, collapsing, and error cases."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/cwebdir/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    ham_tex = read(os.path.join(TESTS, 'ham.tex'))
    ham_idx = read(os.path.join(TESTS, 'ham.idx'))
    yield 'upstream-ham', {'ham.tex': ham_tex, 'ham.idx': ham_idx}, ['ham.tex'], {}
    yield 'multi-merge', {
        'a.tex': '\\def\\title{ALPHA}\n',
        'a.idx': '\\I\\\\{foo_bar}, 1, 2.\n\\I\\|{x}, 3.\n\\I\\${my_sym}, 4.\n',
        'b.tex': '\\def\\title{BETA}\n',
        'b.idx': '\\I\\\\{foo_bar}, 10,\n11, 12.\n\\I\\&{if}, 5.\n\\I  {plain}, 6.\n',
    }, ['a.tex', 'b.tex'], {}
    yield 'errors', {
        'notitle.tex': 'hello\n',
        'notitle.idx': '\\I\\\\{ok}, 1.\n\\I\\\\no_brace\n\\I\\\\{unbal, 1.\n\\I\\\\{nocomma} 1.\n\\I\\\\{nospace},1.\nbad line\n',
    }, ['notitle.tex', 'missing.tex'], {}
    yield 'no-args', {}, [], {}
    yield 'nul-in-entry', {
        'n.tex': '\\def\\title{NUL}\n',
        'n.idx': b'\\I\\\\{\x00foo}, 1.\n\\I\\|{x}, 2.\n',
    }, ['n.tex'], {}
    yield 'nul-in-msg', {
        'm.tex': '\\def\\title{MSG}\n',
        'm.idx': b'\\Ifoo}, 1,\x002.\n',
    }, ['m.tex'], {}
