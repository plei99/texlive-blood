"""otp2ocp: upstream uni2lat.otp, rich grammar coverage (tables, states, aliases, expressions, errors)."""
import os
from run import ROOT

OTPS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/otps')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


RICH_OTP = """% Full feature test
input: 2;
output: 2;
tables:
  tab1[4] = { 10, @"20, @'30, `A' };
  empty[0] = { };
states:
  S1, S2;
aliases:
  DIGIT = `0'-`9';
  VOWEL = (`a' | `e' | `i' | `o' | `u');
  NONV = ^(`a' | `e');
  PAIR = {DIGIT}<2>;
  RUN = {DIGIT}<1,3>;
  PLUS = {VOWEL}<1,>;
expressions:
  beg: "ab""c" => "XY" <S1>;
  <S1> {DIGIT} . => \\1 #(\\1 + tab1[0]) <= \\2 <push: S2>;
  <S2> {PAIR} {RUN} {PLUS} => \\* \\(*+1) \\(*-1) \\(*+1-1) \\$ \\($-1) <pop:>;
  {NONV} end: => #((\\1 * 2 - 1) div: 2 mod: 5) <>;
"""


def cases():
    yield 'upstream-uni2lat', {'uni2lat.otp': read(os.path.join(OTPS, 'uni2lat.otp'))}, ['uni2lat'], {}
    yield 'upstream-explicit-out', {'uni2lat.otp': read(os.path.join(OTPS, 'uni2lat.otp'))}, ['uni2lat.otp', 'out.ocp'], {}
    yield 'rich-grammar', {'rich.otp': RICH_OTP}, ['rich.otp', 'rich.ocp'], {}
    yield 'err-undef-state', {'bad.otp': 'expressions:\n <NOPE> `a\' => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-undef-alias', {'bad.otp': 'expressions:\n {NOPE} => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-dup-state', {'bad.otp': 'states: INITIAL;\nexpressions:\n `a\' => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-too-large-hex', {'bad.otp': 'input: @"10000;\nexpressions:\n `a\' => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-too-large-dec', {'bad.otp': 'input: 70000;\nexpressions:\n `a\' => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-syntax', {'bad.otp': 'input: ;\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-syntax-before-overflow', {'bad.otp': 'inpu: 70000;\nexpressions:\n `a\' => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'err-empty-tables', {'bad.otp': 'tables:\nstates:\n S1;\nexpressions:\n `a\' => `b\';\n'}, ['bad.otp', 'bad.ocp'], {}
    yield 'high-byte-eof', {'hi.otp': b'expressions:\n `a\' => `b\';\xff\n `c\' => `d\';\n'}, ['hi.otp', 'hi.ocp'], {}
    for a in ([], ['a', 'b', 'c'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
