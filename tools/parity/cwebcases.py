"""Cases for ctangle, cweave and ctwill: every CWEB file of the sources with its change files, all flags,
small programs for single features, and real files damaged at random."""
import os
import random
from run import ROOT

SOURCE = os.path.join(ROOT, 'vendor/texlive-20260301-source')
CWEB = os.path.join(SOURCE, 'texk/web2c/cwebdir')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def webs():
    out = []
    for d, _, fs in sorted(os.walk(SOURCE)):
        for f in sorted(fs):
            if f.endswith('.w'):
                data = read(os.path.join(d, f))
                if b'\n@' in data:
                    out.append((os.path.relpath(os.path.join(d, f), SOURCE), data))
    return out


def beside(path):
    """The files a web includes with @i, as far as they are at hand."""
    d = os.path.dirname(os.path.join(SOURCE, path))
    out = {}
    for x in (d, CWEB, os.path.join(CWEB, 'cwebinputs')):
        for f in sorted(os.listdir(x)):
            if f.endswith(('.h', '.w', '.bux')) and os.path.isfile(os.path.join(x, f)) and f not in out:
                out[f] = read(os.path.join(x, f))
    return out


CHANGES = {'common.w': ['comm-w2c.ch', 'comm-man.ch', 'comm-pc.ch', 'comm-vms.ch', 'comm-mini.ch', 'comm-amiga.ch', 'comm-os2.ch'],
           'ctangle.w': ['ctang-w2c.ch', 'ctang-man.ch', 'ctang-pc.ch', 'ctang-vms.ch', 'ctang-bs.ch'],
           'cweave.w': ['cweav-w2c.ch', 'cweav-man.ch', 'cweav-pc.ch', 'cweav-vms.ch', 'ctwill-w2c.ch', 'ctwill-mini.ch', 'ctwill-hint.ch'],
           'refsort.w': ['refsort.ch'], 'twinx.w': ['twinx.ch'], 'wmerge.w': ['wmerg-pc.ch'], 'prod.w': []}

SMALL = {
    'types': '@ A. @d N 10\n@d f(x) ((x)+1)\n@f line int\n@s foo int\n@c\ntypedef struct node_ { int a[N]; struct node_ *next; } node;\nstatic const char *s="a\\"b@@", c=\'\\n\', d=\'\\\'\';\nunsigned long long x = 0x1FuLL + 017 + 1.5e-3f + 0b101 + 1\'000;\nint main(int argc, char **argv) { node *p; for (;;) { if (p->next && !(p->a[0] <= 3)) break; else continue; } do { x++; } while (x != 5); switch (argc) { case 1: return 0; default: goto end; } end: return f(2) ? 1 : ~x; }\n',
    'sections': '\\def\\title{T}\n@* Intro. Some |x+y| text and \\.{tt}.\n@c\n@<Head@>@;\nint main(void) {@<Body of it@>@; @<Bo...@>}\n@ @<Head@>=\n#include <stdio.h>\n#define X(a) a\\\n b\n@ @<Body of it@>=\nprintf("hi");@/ x=y@,+z; @+ y=2;@#\n@ @<Body...@>=\nmore();@|even()@& glue;\n@*1 Sub. @^Index entry@> @.TT entry@> @:9@>\n@ @(out.h@>=\nextern int x;\n@ @(sub/out2.h@>=\nint y;\n@* Index.\n',
    'cpp': '@ C++. @c\nclass A : public B { public: A(); virtual ~A() {} template <class T> T get() const; private: int x; friend class C; };\nnamespace n { using std::vector; }\nA::A() : x(0) { try { throw 1; } catch (...) { delete this; } auto f = new int[3]; bool b = true and not false; x = static_cast<int>(3.0); }\n',
    'comments': '@ T. @c\nint x; /* a |code| comment with \\TeX\\ and $x$ */ int y; // short |y|\nint z; @q ignored @>\n@ More /* not */ |a[|b|]| text.\n@c x@!=@?y; @$ z@~=1;\n',
    'errors': '@ T. @c\nint x = "unterminated\n;\n@<Undefined@>\n} ) ]\n@<Never used@>=\nx;\n@z\n@ |unfinished\n@c /* open\n',
    'errors2': '@d a 1\n@ @ @d\n@c @d x\n@<A@>=@<A@>\n@<A@>\n@ @<A b@>=1\n@ @<A c@>=2\n@ @<A...@>=3\n@c @<A@>@<A ...@>',
    'verbatim': "@ V. @c\n@=verbatim text@> @'a@' @t\\hbox{x}@> @'\\\\@' 'ab' L\"wide\" u8\"x\" L'c'\n\"line one\\\nline two\"\n#if 0\n x\n#elif defined(Y)\n y\n#endif\n#pragma once\n",
    'limbo': 'limbo text @s a b\n@l e4 AE\n@q comment @>\n\\def\\x{y}\n@ A. @c\n\xe4 = 1;\n',
    'ansi': '@ A. @c\nint f(int a, char b[], int (*g)(void), ...);\nint f(a,b) int a; char b; { register int i=0; extern int q; {int i; } return sizeof(int) + sizeof i + (int)i; }\nstruct { int a:3; } s = {1}; enum {R,G=2} e; union u { int x; }; int *const p; volatile int v; a?b:c; x<<=2; x>>1; a->b.c; i++ + ++i; a&&b||c; a.*b; a->*b;\n',
    'empty': '', 'onlylimbo': 'just limbo\n', 'longline': '@ L. @c\n' + 'x+' * 700 + 'y;\n', 'crlf': '@ A.\r\n@c\r\nint x;\r\n',
    'include': '@i part.w\n@ B. @c y;\n@i nosuch.w\n@i "part.w"\n',
    'sharp': '@ A. @c a@&b #x ##y @# @/ @| @, @; @[int x@] @[@@@]\n@ @<Z\n  z@>= @t@> @^@> @.@> @:@>\n@ @c @<Z z@>\n',
}
PART = {'part.w': '@ Part. @c part;\n'}


def cases(flags, prefix):
    for name, data in SMALL.items():
        files = dict(PART, **{'t.w': data.encode('latin-1')})
        for f in flags:
            yield 'small-%s%s' % (name, f), files, [f, 't'] if f else ['t'], {}
    ch = {'t.w': SMALL['sections'], 'c.ch': '@x\n\\def\\title{T}\n@y\n\\def\\title{Changed}\n@z\n\n@x l.5\nint main(void) {@<Body of it@>@; @<Bo...@>}\n@y\nint main() {@<Body of it@>@;}\n@z\n'}
    yield 'change', ch, ['t', 'c'], {}
    yield 'change-out', ch, ['t', 'c', 'other'], {}
    yield 'change-none', ch, ['t.w', '-', 'other'], {}
    for n, c in (('nomatch', '@x\nnever\n@y\nx\n@z\n'), ('noy', '@x\n\\def\\title{T}\n@z\n'), ('noz', '@x\n\\def\\title{T}\n@y\na'), ('bad', '@y\n@x\n@q\n'), ('include', '@i part.w\n@x\n\\def\\title{T}\n@y\n@i part.w\n@z\n')):
        yield 'change-' + n, dict(PART, **{'t.w': SMALL['sections'], 'c.ch': c}), ['t', 'c'], {}
    for a in ([], ['--help'], ['--version'], ['nosuch'], ['t', 'nosuch'], ['a', 'b', 'c', 'd'], ['+zz', 't'], ['-lde', 't'], ['--quiet', 't'], ['--verbose', 't']):
        yield 'args-' + '_'.join(a), {'t.w': SMALL['sections']}, a, {}
    r = random.Random(7)
    for path, data in webs():
        name = os.path.basename(path)
        files = beside(path)
        files[name] = data
        yield 'real-' + path, files, [name], {}
        yield 'flags-' + path, files, [flags[1 + r.randrange(len(flags) - 1)], name], {}
        for c in CHANGES.get(name, []):
            p = os.path.join(CWEB, c)
            if not os.path.exists(p):
                p = os.path.join(CWEB, 'examples', c)
            if os.path.exists(p):
                files[c] = read(p)
                yield 'change-%s-%s' % (path, c), files, [name, c], {}
        lines = data.split(b'\n')
        if len(lines) > 9000:
            continue
        for k in range(3):
            bad = list(lines)
            for _ in range(1 + k * 3):
                i = r.randrange(len(bad))
                bad[i] = r.choice([b'', bad[i][:len(bad[i]) // 2], bad[i] + b' @', b'}' + bad[i], bad[i].replace(b'@', b'', 1), bad[i].replace(b'(', b'[', 1), b'"' + bad[i], b'@<' + bad[i], b'@ ' + bad[i], bad[i].replace(b';', b'', 1)])
            yield 'damaged%d-%s' % (k, path), dict(files, **{name: b'\n'.join(bad)}), [name], {}
