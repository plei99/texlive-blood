#!/usr/bin/env python3
"""marks.py PropList.txt: writes the dashes and diacritics of Unicode to lib/perlre/marks.blood.

The file is that of the Unicode version of Perl 5.44, https://www.unicode.org/Public/17.0.0/ucd/PropList.txt, with which biber's program for macOS is made."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = sys.argv[1]


def runs(name):
    """Where each run of characters with the property begins and ends."""
    r = sorted((int(m[1], 16), int(m[2] or m[1], 16) + 1) for m in re.finditer(r'(?m)^(\w+)(?:\.\.(\w+))?\s*; %s\b' % name, open(FILE, encoding='utf-8').read()))
    out = []
    for a, b in r:
        if out and out[-1] == a: out[-1] = b
        else: out += [a, b]
    if not out: sys.exit('no characters are ' + name)
    return out


def table(name, values):
    lines = [', '.join(map(str, values[i:i + 16])) for i in range(0, len(values), 16)]
    return 'const %s: [u32; %d] = [\n    %s\n]\n' % (name, len(values), '\n    '.join(lines))


p = ROOT + '/lib/perlre/marks.blood'
s = open(p).read()
for name, prop in (('DASHES', 'Dash'), ('DIACRITICS', 'Diacritic')):
    s, n = re.subn(r'const %s: \[u32; \d+\] = \[[^\]]*\]\n' % name, lambda m: table(name, runs(prop)), s)
    assert n == 1
open(p, 'w').write(s)
