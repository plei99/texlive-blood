"""BibTeX: every style in the distribution over real databases, and all kinds of mistakes."""
import glob, os
from run import ROOT

DIST = os.path.join(ROOT, 'texlive-release/texmf-dist')
TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tests')


def aux(style, bib, *keys):
    return '\\relax\n\\citation{%s}\n\\bibstyle{%s}\n\\bibdata{%s}\n' % (','.join(keys) or '*', style, bib)


def read(p):
    with open(p, 'rb') as f:
        return f.read()


TINY = '''ENTRY{author title key}{n}{label}
INTEGERS{i j} STRINGS{s t}
FUNCTION{article}{ label write$ newline$ author empty$ {"none"}{author} if$ write$ newline$ title missing$ {"-"}{title} if$ write$ newline$}
FUNCTION{default.type}{"default " cite$ * write$ newline$}
FUNCTION{presort}{cite$ 'sort.key$ := cite$ 'label := #3 'n :=}
%s
READ
%s
ITERATE{presort} SORT ITERATE{call.type$}
'''
DB = '''@string{me = "Ann" # " Bee"}
@preamble{"\\newcommand{\\x}{y} " # me}
@article{one, author = me # { and John {von} Neumann, Jr.}, title = "The {T}itle {\\"O} of " # 12, crossref={two}}
@ARTICLE{two, author = {Ludwig  van   Beethoven and Smith, John}, title={A: {\\ss}x}, extra = 5, title = {again}}
@misc(three, title = "paren", )
@odd{four, title = {x}}
'''


def tiny(before='', after='', db=DB, keys=('one', 'two', 'three', 'four')):
    return {'t.aux': aux('t', 'd', *keys), 't.bst': TINY % (before, after), 'd.bib': db}


def body(code):
    """A style that runs `code` for one entry."""
    return tiny('FUNCTION{go}{%s}' % code, 'ITERATE{go}', keys=('one',))


def cases():
    xampl = read(os.path.join(DIST, 'bibtex/bib/base/xampl.bib'))
    bibs = [p for p in glob.glob(DIST + '/bibtex/bib/**/*.bib', recursive=True)]
    styles = sorted(glob.glob(DIST + '/bibtex/bst/**/*.bst', recursive=True))
    for s in styles:
        n = os.path.basename(s)[:-4]
        yield 'style-%s' % n, {'x.aux': aux(n, 'xampl')}, ['x'], {}
        yield 'some-%s' % n, {'x.aux': aux(n, 'xampl', 'book-full', 'whole-journal', 'nokey', 'inbook-crossref')}, ['-terse', 'x'], {}
    for b in bibs:
        n = os.path.basename(b)[:-4]
        for s in ('plain', 'alpha', 'abbrv', 'unsrt'):
            yield 'bib-%s-%s' % (n, s), {'x.aux': aux(s, n)}, ['x.aux'], {}
    yield 'crlf', {'x.aux': aux('plain', 'y').replace('\n', '\r\n'), 'y.bib': xampl.replace(b'\n', b'\r\n')}, ['x'], {}
    yield 'crlf-bad', {'x.aux': aux('plain', 'y').replace('\n', '\r\n'), 'y.bib': DB.replace('\n', '\r\n').replace('"paren"', 'paren')}, ['x'], {}
    for n in ('bibtex-bigauth', 'longline', 'auxinclude'):
        yield 'upstream-' + n, {'x.aux': aux('plain', n), n + '.bib': read(os.path.join(TESTS, n + '.bib'))}, ['x'], {}
    yield 'openout', {'x.aux': aux('plain', 'xampl')}, ['../x'], {}
    yield 'openin', {'x.aux': aux('plain', '/etc/hosts')}, ['x'], {'openin_any': 'p'}

    yield 'tiny', tiny(), ['t'], {}
    yield 'tiny-all', tiny(keys=('*',)), ['t'], {}
    yield 'tiny-all-late', tiny(keys=('three', 'four', '*', 'One')), ['t'], {}
    yield 'tiny-all-missing', tiny(keys=('three', 'zero', '*', 'two', 'nine')), ['t'], {}
    yield 'min-crossrefs', tiny(keys=('one',)), ['-min-crossrefs=1', 't'], {}
    yield 'small-sizes', tiny('FUNCTION{go}{title \'label := title title * \'s := s write$ newline$}', 'ITERATE{go}'), ['t'], {'ent_str_size': '5', 'glob_str_size': '9', 'max_print_line': '4', 'max_strings': '77'}
    yield 'bad-size', tiny(), ['t'], {'ent_str_size': '-5'}
    for n, a in {
        'none': '\\relax\n', 'twice': aux('t', 'd', 'one') * 2, 'nocite': '\\bibstyle{t}\n\\bibdata{d}\n', 'nostyle': aux('nosuch', 'd', 'one'),
        'nobib': aux('t', 'nosuch', 'one'), 'dupbib': aux('t', 'd,d', 'one'), 'case': aux('t', 'd', 'one', 'ONE'), 'space': '\\citation{a b}\n',
        'stuff': '\\citation{a}x\n\\bibdata{d}\n', 'unclosed': '\\citation{a\n\\bibstyle{t\n\\bibdata{d', 'allall': aux('t', 'd', '*', '*'),
        'input': '\\@input{sub.aux}\n\\@input{sub.aux}\n\\@input{gone.aux}\n\\@input{sub}\n' + aux('t', 'd'), 'empty': '', 'loop': '\\@input{t.aux}\n',
        'emptycite': '\\citation{}\n\\bibstyle{t}\n\\bibdata{d}\n',
        'raw-nonutf8': b'\\bibstyle{alph\xffa}\n\\@input{sub\xff.aux}\n\\citation{one}\n',
    }.items():
        yield 'aux-' + n, dict(tiny(), **{'t.aux': a, 'sub.aux': '\\citation{two}\n\\citation{two\n'}), ['t'], {}
    deep = {'a%d.aux' % i: '\\@input{a%d.aux}\n' % (i + 1) for i in range(30)}
    yield 'aux-deep', deep, ['a0'], {}
    yield 'aux-dir', dict({'q/' + k: v for k, v in tiny().items() if k == 't.aux'}, **{'q/t.aux': '\\@input{s.aux}\n', 'q/s.aux': aux('t', 'd'), 't.bst': tiny()['t.bst'], 'd.bib': DB}), ['q/t'], {}
    for i, a in enumerate((['-help'], ['--version'], [], ['a', 'b'], ['-foo', 't'], ['-ter', 't'], ['-min-crossrefs'], ['-min', '1', 't'], ['-m=x', 't'], ['nofile'], ['--', 't'], ['./t'], ['t.aux'], ['-terse=1', 't'])):
        yield 'args-%d' % i, tiny(), a, {}

    for i, c in enumerate(BODIES):
        yield 'run-%02d' % i, body(c), ['t'], {}
    for i, c in enumerate(STYLES):
        yield 'bst-%02d' % i, dict(tiny(), **{'t.bst': c}), ['t'], {}
        yield 'bst-mid-%02d' % i, tiny(c + '\n\n'), ['t'], {}
    for i, c in enumerate(BIBS):
        yield 'db-%02d' % i, tiny(db=c), ['t'], {}
        yield 'db-all-%02d' % i, tiny(db='\n\n' + c + '\n' + DB, keys=('*',)), ['t'], {}
        yield 'db-cut-%02d' % i, tiny(db=c.rstrip() + '\n\n\n'), ['t'], {}
    long = '@article{one, title = {%s}, author = "%s"}\n' % ('word ' * 9000, 'And one, a and ' * 5000)
    yield 'long', tiny('FUNCTION{go}{title title * title * "u" change.case$ write$ newline$ author num.names$ int.to.str$ write$ author #4000 "{ff }{ll}" format.name$ write$ newline$}', 'ITERATE{go}', db=long, keys=('one',)), ['t'], {}
    many = '\n'.join('@article{k%d, title = {T%d}, author = {A %d}, crossref = {j%d}}' % (i, i, i, i % 50) for i in range(3000))
    yield 'many', tiny(db=many, keys=['k%d' % i for i in range(0, 3000, 2)]), ['t'], {}
    yield 'many-all', tiny(db=many + ''.join('@article{j%d, title={q}}' % i for i in range(40)), keys=('*',)), ['t'], {}
    names = 'FUNCTION{go}{#1 \'i := {i author num.names$ > not}{ %s i #1 + \'i := } while$ }'
    for i, f in enumerate(FORMATS):
        code = ' '.join('author #%d "%s" format.name$ write$ newline$' % (k, f) for k in range(1, len(NAMES) + 1))
        yield 'name-%02d' % i, tiny('FUNCTION{go}{%s}' % code, 'ITERATE{go}', db='@article{one, author = {%s}}' % ' and '.join(NAMES), keys=('one',)), ['t'], {}
    for i, t in enumerate(TEXTS):
        code = ' '.join('title %s write$ newline$' % f for f in (
            '"t" change.case$', '"l" change.case$', '"u" change.case$', '"x" change.case$', 'purify$', 'width$ int.to.str$', 'text.length$ int.to.str$',
            '#3 text.prefix$', '#1 #4 substring$', '#-1 #4 substring$', '#-3 #2 substring$', '#2 #100 substring$', 'add.period$', 'num.names$ int.to.str$'))
        yield 'text-%02d' % i, tiny('FUNCTION{go}{%s}' % code, 'ITERATE{go}', db='@article{one, title = {%s}}' % t, keys=('one',)), ['t'], {}


BODIES = [
    'pop$', '"a" "b"', '#1 "a" =', '#1 "a" +', '"a" #1 -', "'skip$ 'skip$ =", 'title author = int.to.str$ write$', '"a" #1 *', '#1 "a" *', '#1 #2 *',
    '#1 #1', 'title missing$ write$', '#5 write$', '"x" #200 int.to.chr$ * write$', '#-1 int.to.chr$', '"ab" chr.to.int$ int.to.str$ write$', '#3 empty$',
    'key empty$ int.to.str$ write$ key write$', 'key "a" =', '"a" key swap$ stack$', '#1 \'s :=', '"a" \'i :=', "#1 'title :=", "#1 'skip$ :=", '#1 #2 :=',
    '"a" "b" "c" stack$', '#1 "a" \'skip$ key title stack$', 'top$', '"q" top$', '#1 top$ \'go2 top$', '#1 #2 #3 if$', '\'skip$ \'skip$ "a" if$', '\'skip$ #2 while$',
    '{"a"} \'skip$ while$', '"warn" warning$ #4 warning$', 'global.max$ int.to.str$ write$ entry.max$ int.to.str$ write$', '#70 \'global.max$ := global.max$ int.to.str$ write$',
    '"a" \'s := s s * \'s := s s * \'s := s write$ s "b" = int.to.str$ write$', 'title \'label := label "x" * \'label := label write$ sort.key$ write$',
    'preamble$ write$ quote$ write$ type$ write$ cite$ write$', 'title "a" * "b" swap$ * write$', '"a" title "b" * swap$ * write$', '"a" title swap$ * write$', '"" title * "" * write$',
    'title #1 #3 substring$ duplicate$ * duplicate$ swap$ * write$', '"aa" #1 #1 substring$ "bb" #2 #1 substring$ swap$ * write$', '"" add.period$ "}" add.period$ * "a!}}" add.period$ * "{x}" add.period$ * write$',
    '"{a" purify$ write$ "{a" "t" change.case$ write$ "a}" "u" change.case$ write$ "a}b{" width$ int.to.str$ write$', '"a" "" change.case$ write$', '"a" "tt" change.case$ write$',
    '#1 "a" #1 format.name$', '"a" "b" "c" format.name$', '"" #1 "{ff}" format.name$ write$', '"A B" #0 "{ff}" format.name$ write$', '"A B" #-1 "{ff}" format.name$ write$',
    '"A B" #1 "{ff}{x}{ff vv}}{ll" format.name$ write$', '"A B," #1 "{ff}{ll}" format.name$ write$', '"A, B, C, D" #1 "{ff}{ll}{jj}" format.name$ write$', '"A} B and {C" #1 "{ff}{ll}" format.name$ write$',
    '"a" #0 #3 substring$ * write$ "abc" #9 #1 substring$ write$ "abc" #-9 #1 substring$ write$', '"    " write$ newline$ "  a  " write$ newline$ newline$', '{#1}{"x" write$} while$' if False else 'skip$',
    '#0 \'i := {i #40 <}{ "word " write$ i #1 + \'i := } while$ newline$', '#0 \'i := {i #40 <}{ "wordword" write$ i #1 + \'i := } while$ " x   y" write$ newline$',
    '#2147483647 #1 + int.to.str$ write$', '#1 {"a"} {"b"} if$ write$', '#0 {"a"} {"b"} if$ write$', "#1 'skip$ {pop$} if$", '#0 \'i := {i #60 <}{ i i #1 + \'i := } while$',
]
STYLES = [
    '', 'bogus{a}', 'ENTRY{a}{b}{c}\nENTRY{a}{}{}', 'ENTRY{}{}{}', 'READ', 'ENTRY{a}{}{} READ READ', 'ENTRY{a a}{}{}', 'ENTRY{a}{1b}{}', 'ENTRY{a}', 'ENTRY a', 'ENTRY{a', '!', 'FUNCTION{f}{f}',
    'FUNCTION{f}{nope}', 'FUNCTION{f}{#x #1x "a"b "abc\n}\nINTEGERS{q}', 'FUNCTION{f}{ \'nope {\'f} }', 'FUNCTION{skip$}{}', 'FUNCTION{f#}{}', 'FUNCTION{f}{ {{ "a" } \n\n STRINGS{zz}', 'MACRO{jan}{"J"} MACRO{jan}{"K"}',
    'MACRO{jan}{x}', 'MACRO{jan}{"x', 'MACRO{jan}"x"', 'MACRO{feb}{"x" y}', 'EXECUTE{skip$}', 'ITERATE{skip$}', 'REVERSE{skip$}', 'SORT', 'INTEGERS{skip$}', 'STRINGS{%c\n a b c d e f g h k l m n o p}', 'STRINGS{x y',
    'ENTRY{a}{}{} READ EXECUTE{nope}', 'ENTRY{a}{}{} READ EXECUTE{a}', 'ENTRY{a}{}{} READ EXECUTE{stack$} REVERSE{cite$}', 'ENTRY{a}{}{} READ EXECUTE{cite$}', 'ENTRY{a}{}{} READ EXECUTE stack$', 'ENTRY{a}{}{} READ EXECUTE{stack$ x}',
    'ENTRY{a}{}{} READ MACRO{x}{"y"}', 'ENTRY{a}{}{x} READ FUNCTION{f}{cite$ "q" * \'x := x write$ newline$} ITERATE{f} REVERSE{f} REVERSE{nope$}',
    'FUNCTION{f}{' + ' '.join('#%d pop$' % i for i in range(900)) + '}', 'FUNCTION{f}{' + ' '.join('{#%d pop$}' % i for i in range(60)) + '}',
]
BIBS = [
    '', 'no entries here', '@', '@article', '@article{', '@article{one', '@article{one,', '@article{one,}', '@article{one, title', '@article{one, title =', '@article{one, title = {', '@article{one, title = {a}', '@article{one, title = "a}b"}',
    '@article{one, title = {a{b}c}, }', '@article{one title = {x}}', '@article{one, title {x}}', '@article{one, title = }', '@article{one, title = nope}', '@article{one, title = {x} junk}', '@article{one, 1title = {x}}',
    '@article{one, title = a"b}', '@article<one, title={x}>', '@ article { one , title = 5 # five # "x" }', '@article{one, author={x}}\n@article{one, author={y}}', '@article{ONE, title={up}}\n@article{one, title={low}}',
    '@string{a = "x"}\n@string{a = a # "y"}@article{one, title = a}', '@string{a = b}', '@string(a = {x}) @article(one, title = a)', '@string{a "x"}', '@string{a = "x"', '@string{a = "x")', '@string{1 = "x"}', '@string x', '@preamble{x', '@preamble{"x")', '@preamble x', '@preamble{"a" # "b"}@preamble{{c}}',
    '@comment{@article{one, title={in comment}}}', '@article{one, title = {  a   b\n\n c  } # "  d  " # {  }}', '@article{one, title = "a {"} b"}', '@article{one, title={}, author={ }}', '@article{one, crossref={two}}@article{two, crossref={three}, title={T}}@article{three, author={A}}',
    '@article{one, crossref={nowhere}}', '@article{one, crossref={ONE}, title={x}}', '@article{two, title={x}} @article{one, crossref={two}}', '@@article{one, title={x}}', '@article{one, title={x}} @article{two, title={y}}',
    '@article{one, title={x}}\n@article{two, title={y}} @article{three, title={y}}', '@article{one,\n\ttitle\t=\t{tab\tbed}}', '@article{one, title={\x01\x7f}}', '@article{o"n#e, title={x}}', '@article(on}e, title={x})', '@article{caf\xe9, title={\xe9t\xe9}}',
    '@article{one, foo=nope, title=nope}', '@article{one, unknown={a{b}c", title = "x" }, title={z}}', '@article{one, unknown = "}" }', '@string{jan="J"}@article{one, title = JAN}',
]
FORMATS = ['{ff }{vv }{ll}{, jj}', '{f.}{v.}{l.}{j.}', '{f. }{vv~}{ll}{, jj}', '{vv~}{ll}{, jj}{, f.}', '{ff{-}}{ll{ }}', '{f{}}{v{}}{l{}}', '{v{}}{l{}}', '{{x}ff{y}z}{{a{b}}ll}', '{ll~}{f.~}', '{f}~{l}{ll{/}}', 'a{ff }b}', '{ff', '{f{', '{}', '{FF}{Ll}', '{ff~~}{ll}', '{f~}{l~}']
NAMES = ['John Smith', 'Smith, John', 'Smith, Jr., John', 'Ludwig van Beethoven', 'van Beethoven, Ludwig', 'van der Berg', 'Jean-Paul Sartre', 'Charles Louis Xavier Joseph de la Vall{\\\'e}e Poussin',
         '{\\\'E}mile Zola', '{Barnes and Noble}', 'J. R. R. Tolkien', 'X', 'x y', 'x', '{\\oe}x Yy Zz', '{\\OE}x Yy Zz', 'Aa {\\relax von} Bb', 'Aa {\\relax Von} Bb', 'Aa {bb} Cc Dd', 'Per~Brinch Hansen', 'Brinch Hansen, Per', 'A-B~C D',
         ', John', 'John,', 'Al b C d E', 'd E, F', 'Aa bb, Cc', 'A {', 'others', '{\\i}a B c', 'Ab- Cd']
TEXTS = ['The Title: A Sub: {B}race', '{\\"O}sterreich {\\OE}uvre {\\ss} {\\i}', '{\\AE sop} And {\\L}{\\\'{\\j}}', 'a', '', '{', '{\\', '{\\x', '}a', 'A-b~c 9*!', '{\\relax Foo} {\\TeX} {{Nested {Deep}}}', '{\\"{U}}ber: {\\"{U}}ber', '\\LaTeX and AND\tand b and c',
         'x {\\ss } y {\\ss} z', '{\\oe\\OE\\aa}', 'caf\xe9 \xc9', 'a. ', 'Q?}', '{\\o a{B}c} D: {\\O}']
