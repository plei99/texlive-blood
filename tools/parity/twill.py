"""twill: upstream twill.test (pooltype.web), custom types/consts/macros/changes, patgen.web, tangle.web, CLI."""
import os
from run import ROOT

W2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


SIMPLE_WEB = (
    "\\input webmac\n"
    "@z limbo z\n"
    "@* Introduction.\n"
    "A small program with constants and types.\n"
    "@d max_n = 100\n"
    "@d neg_c = -12\n"
    "@d expr_c = max_n + 5 - 2\n"
    "@d big_c = 40000\n"
    "@d add_one(#) == # + 1\n"
    "@d say_hi == write_ln('hi')\n"
    "@p program demo;\n"
    "const c_val = 42;\n"
    "  str_val = 'hello';\n"
    "  rng = 0..max_n;\n"
    "type idx = 0..10;\n"
    "  sub_t = -5..expr_c;\n"
    "  arr_t = array [idx] of integer;\n"
    "  parr_t = packed array [1..10] of char;\n"
    "  rec_t = record a: integer; b: arr_t; end;\n"
    "var @!x, @!y: integer;\n"
    "  @!z: 0..max_n;\n"
    "  @!a: packed record f: idx end;\n"
    "  @!s: 'long string';\n"
    "@<Procedures@>\n"
    "begin x := add_one(c_val); y := neg_c; z := expr_c;\n"
    "  {A comment mentioning |x| and |y| and |a|.}\n"
    "  say_hi;\n"
    "end.\n"
    "@ Section two.\n"
    "We define a procedure using |max_n| and |x|.\n"
    "@<Procedures@>=\n"
    "procedure foo(k: idx);\n"
    "begin x := k + big_c; end;\n"
    "@ Section three.\n"
    "More uses of |x| and |foo|.\n"
    "@<Procedures@>+=\n"
    "procedure bar;\n"
    "begin foo(1); x := x + 1; end;\n"
    "@ Section four.\n"
    "Another use of |x|.\n"
    "@<Procedures@>+=\n"
    "procedure baz;\n"
    "begin x := x + 2; end;\n"
)

SIMPLE_CH = (
    "@x\n"
    "@d max_n = 100\n"
    "@y\n"
    "@d max_n = 200\n"
    "@z\n"
    "@x\n"
    "begin foo(1); x := x + 1; end;\n"
    "@y\n"
    "begin foo(2); x := x + 3; end;\n"
    "@z\n"
)


def cases():
    yield 'simple', {'simple.web': SIMPLE_WEB}, ['simple'], {}
    yield 'simple-x', {'simple.web': SIMPLE_WEB}, ['-x', 'simple', '-', 'out.tex'], {}
    yield 'simple-ch', {'simple.web': SIMPLE_WEB, 'simple.ch': SIMPLE_CH}, ['simple', 'simple'], {}
    yield 'upstream-pooltype', {'pooltype.web': read(os.path.join(W2C, 'pooltype.web'))}, ['pooltype'], {}
    yield 'patgen-web', {'patgen.web': read(os.path.join(W2C, 'patgen.web'))}, ['patgen'], {}
    yield 'tangle-web', {'tangle.web': read(os.path.join(W2C, 'tangle.web'))}, ['tangle'], {}
    for a in ([], ['a', 'b', 'c', 'd'], ['--help'], ['--version'], ['-Z'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
