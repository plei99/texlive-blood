"""otangle: upstream otangle.test (cftest), pooltype.web, strings/pool, macros, errors, and CLI options."""
import os
from run import ROOT

W2C = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


POOL_WEB = """@* Test with strings and macros.
@d big_const = 200000
@d add_one(#) == (# + 1)
@p program test;
var x: integer;
begin
  x := "hello" + "world" + "a" + big_const + add_one(41);
  @<Helper@>;
end.
@ @<Helper@>=
x := x + @'10 + @"FF;
"""


def cases():
    yield 'upstream-cftest', {
        'ocftest.web': read(os.path.join(W2C, 'cftests/cftest.web')),
        'cftest.ch': read(os.path.join(W2C, 'cftests/cftest.ch')),
    }, ['ocftest', 'cftest'], {}
    yield 'pooltype-web', {
        'pooltype.web': read(os.path.join(W2C, 'pooltype.web')),
        'pooltype.ch': read(os.path.join(W2C, 'pooltype.ch')),
    }, ['pooltype', 'pooltype'], {}
    yield 'with-pool', {'t.web': POOL_WEB}, ['t'], {}
    yield 'patgen-web', {'patgen.web': read(os.path.join(W2C, 'patgen.web'))}, ['patgen'], {}
    yield 'err-undef-mod', {'b.web': '@* Bad.\n@p begin @<Missing@> end.\n'}, ['b'], {}
    yield 'err-unbal-paren', {'b.web': '@* Bad.\n@p begin x := (1; end.\n'}, ['b'], {}
    yield 'err-recursive-mod', {'r.web': '@* Rec.\n@p begin @<H@>; end.\n@ @<H@>=\n@<H@>;\n'}, ['r'], {}
    for a in ([], ['a', 'b', 'c'], ['--help'], ['--version'], ['-bogus', 'a'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
