#!/usr/bin/env python3
"""Runs the official biber and its Blood replacement on the same files and compares exit status, output and all files left.

usage: biber.py [-k SUBSTRING] [-v] [-n LINES] [--bin DIR] [--list] [--fresh] [--jobs N] [--styles TEXMF] [--seed S]

Cases: every .bcf and data source of biber's own test suite, with the options its tests set and with others (see `cases`), and at each
step of its tests, whose expected entries are counted; made-up control files and data; and documents typeset by the official pdflatex with many biblatex styles, sortings and options.
With --styles, the biblatex styles of another texmf tree are used as well; with --seed, other random files. What the official program leaves is kept in build/parity/biber, as each of its runs takes a second (--fresh runs it again).

Left out of the comparison: the times in the log, the order of messages that comes from the random order of Perl's hashes, and what
Perl itself says about the original's source (`... at .../X.pm line N.`).
"""
import argparse, difflib, hashlib, html, os, pickle, random, re, shutil, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree

import biber_steps
from biber_made import made

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, 'texlive-release/bin')
OFFICIAL = os.path.join(BIN, 'universal-darwin')
SUITE = os.path.join(ROOT, 'vendor/biber/t')
TDATA = os.path.join(SUITE, 'tdata')
KEPT = os.path.join(ROOT, 'build/parity/biber')
RANDOM = (b'Overriding locale', b"Field 'entryset' is no longer needed")


class Case:
    """A run of biber with `args` in a folder that holds `files` (name -> bytes) and, with `suite`, the test suite's data;
    and what comes from typesetting `tex` or what the official biber leaves of the case `first`"""
    def __init__(self, name, args, files={}, suite=False, env={}, stdin=b'', tex=None, first=None, expected=()):
        self.name, self.args, self.files, self.suite, self.env, self.stdin, self.tex, self.first, self.expected = name, args, files, suite, env, stdin, tex, first, expected


def suite_files():
    if not hasattr(suite_files, 'names'):
        suite_files.names = {n: open(os.path.join(TDATA, n), 'rb').read() for n in sorted(os.listdir(TDATA)) if os.path.isfile(os.path.join(TDATA, n))}
    return suite_files.names


# options of the test files that are no options of the command line, or that would make a run depend on the machine
NOT_OPTIONS = {'bcf', 'dsn', 'tool'}


def test_options(name):
    """the options that a file of the test suite sets, as they'd be given on the command line"""
    out = []
    for line in open(os.path.join(SUITE, name), encoding='utf-8', errors='replace'):
        m = re.match(r"\s*Biber::Config->setoption\('(\w+)',\s*(.*?)\);", line)
        if not m or m[1] in NOT_OPTIONS:
            continue
        key, value = m[1].replace('_', '-'), m[2].strip()
        if value[:1] in '\'"' and value[-1:] == value[:1] and len(value) > 1:
            value = value[1:-1]
        elif not re.fullmatch(r'\d+', value):
            continue
        out.append((key, value))
    return out


FLAGS = set('''clrmacros debug dieondatamodel fixinits isbn10 isbn13 isbn-normalise no-bblxml-schema no-bltxml-schema noconf no-default-datamodel nodieonerror
glob-datasources nolog noskipduplicates nostdmacros noxname onlylog output-align output-all-macrodefs output-legacy-dates output-no-macrodefs
output-resolve output-resolve-xdata output-resolve-crossrefs output-resolve-sets output-safechars output-xname quiet sortcase sortupper
strip-comments trace validate-datamodel wraplines no-xname'''.split())


def as_arguments(options):
    out = []
    for key, value in dict(options).items():
        if key in FLAGS:
            if value == '1':
                out.append('--' + key)
        elif key == 'xname':
            if value == '0':
                out.append('--noxname')
        else:
            out.append('--%s=%s' % (key, value))
    return out


def suite_cases():
    names = suite_files()
    controls = [n[:-4] for n in names if n.endswith('.bcf')]
    for n in controls:
        yield Case('suite ' + n, [n], suite=True)
    for t in sorted(os.listdir(SUITE)):
        if not t.endswith('.t'):
            continue
        text = open(os.path.join(SUITE, t), encoding='utf-8', errors='replace').read()
        options = test_options(t)
        args = as_arguments(options)
        for n in dict.fromkeys(re.findall(r"parse_ctrlfile\(['\"]([\w-]+)(?:\.bcf)?['\"]\)", text)):
            if n in controls and args:
                yield Case('test %s %s' % (t, n), args + [n], suite=True)
        for i, (n, control, options, conf) in enumerate(biber_steps.steps(text, names)):
            if n in controls:
                files = {n + '.bcf': control.encode(), **({'biber.conf': conf.encode()} if conf else {})}
                more = ['--sortdebug'] if t.startswith('sort') else []
                yield Case('step %s %d' % (t, i + 1), as_arguments([(k.replace('_', '-'), v) for k, v in options.items() if k not in NOT_OPTIONS]) + more + [n], files, suite=True, expected=biber_steps.expected(text))
    for f in ('bibtex', 'bblxml', 'dot', 'biblatexml'):
        for n in controls:
            yield Case('format %s %s' % (f, n), ['--output-format=' + f, n], suite=True)
    for n in names:
        if n.endswith(('.bib', '.bltxml')):
            kind = [] if n.endswith('.bib') else ['--input-format=biblatexml']
            for f in ('bibtex', 'biblatexml'):
                yield Case('tool %s %s' % (f, n), ['--tool', '--output-format=' + f, *kind, n], suite=True)
                yield Case('tool %s resolved %s' % (f, n), ['--tool', '--output-resolve', '--output-format=' + f, *kind, n], suite=True)
            yield Case('tool options ' + n, ['--tool', '--output-align', '--output-indent=4', '--output-fieldcase=title', '--output-xname', '--output-safechars', *kind, n], suite=True)
            yield Case('tool legacy ' + n, ['--tool', '--output-legacy-dates', '--output-fieldcase=lower', '--output-field-replace=location:address,journaltitle:journal',
                                            '--output-field-order=title,names,dates', '--nostdmacros', '--output-all-macrodefs', '--strip-comments', *kind, n], suite=True)
            yield Case('tool checked ' + n, ['--tool', '--validate-datamodel', '--isbn-normalise', '--isbn13', '--fixinits', '--output-encoding=latin1', '--sortcase=false', *kind, n], suite=True)


# arguments for a run on some of the test suite's files; `-` is put in front of words that begin with it and `--` of the others
ARGUMENTS = """
| -v | -h | nosuch | nosuch names | -nosuch names | o names | sort names | debugg names | output_file names --output-file | logfile= names | names.bcf | names.bib | ./names | names xdata | -- names
q names | -q -q names | quiet --quiet names | nolog names | onlylog names | logfile=other names | logfile=sub/other.blg names | logfile other names | output-file=x.bbl names | output-file=x names | O=y names
output-file=- names | output-file=- quiet names | output-directory=sub names | output-directory=missing names | output-directory=sub output-file=z.bbl names | input-directory=sub names | input-directory=missing names
nodieonerror names | dieondatamodel validate-datamodel dm-constraints | validate-datamodel dm-constraints | dieonwarning names | dieonwarning full-bbl | V full-bbl | sortdebug names | sortdebug output-format=bblxml names
w names | w=40 full-bbl | wraplines full-bbl | wraplines=20 full-bbl | wraplines=x names | wraplines=0 names | mincrossrefs=1 crossrefs | m=1 crossrefs | mincrossrefs=x crossrefs | u names | U names | u U names
e=latin1 names | e=ascii names | e=nosuch names | e=UTF-16 names | input-encoding=latin2 encoding1 | output-encoding=ascii names | E=latin1 names | E=latin2 encoding1 | E=UTF-16 names | E=nosuch names | E=x-ascii names | E=applemac names
output-safechars names | output-safechars output-safecharsset=full encoding1 | output-safechars output-safecharsset=null encoding1 | output-safechars output-safecharsset=nosuch encoding1 | bblsafechars names | bblsafecharsset=full bblsafechars names
decodecharsset=full encoding6 | decodecharsset=null encoding6 | decodecharsset=nosuch encoding6 | noremove-tmp-dir names | show-tmp-dir names | no-default-datamodel names | noxname names_x | noxname names | xsvsep=; keyalias | xsvsep=[a] keyalias
namesep=und names | namesep=& names | listsep=and names | others-string=etal names | others-string=OTHERS names | c level=1 sort-names | collate-options=level=1 names | collate-options level=1 collate-options=table=x names | c names | c x names | c 1=2 names
c normalization=NFC names | c upper_before_lower=1 names | c backwards=2 names | c nosuch=1 names | l=sv names | l=de__phonebook names | l=nosuch names | sortlocale=xx names | l=english names | l=C names | sortcase=false names | sortcase=x names | sortupper=0 names
bblencoding=latin1 names | bibencoding=latin1 names | annotation-marker=~~ annotations | named-annotation-marker=; annotations | strip-comments names | isbn10 basic-misc | isbn13 basic-misc | isbn10 isbn13 basic-misc | isbn-normalise basic-misc
isbn-normalise isbn10 basic-misc | isbn-normalise isbn13 basic-misc | fixinits names | nostdmacros names | clrmacros names | recodedata=x names | noskipduplicates skips | noskipduplicates bibtex-output | nouri-encode names | fastsort names | f names
validate-control names | no-bblxml-schema output-format=bblxml names | output-format=nosuch names | output-format=biblatexml names | output-format=BBL names | output-format=dot dot-include= names | dot-include=field names | output-format=dot dot-include=nosuch names
output-format=dot dot-include=field full-dot | output-format=dot dot-include=section,field,crossref,xref,xdata,related full-dot | output-format=dot dot-include=section,field,crossref,xref,xdata,related related
output-format=dot dot-include=related,xref related | output-format=dot dot-include=field,xdata xdata | output-format=dot dot-include=section output-file=- names | output-format=dot dot-include section dot-include xref names | output-format=dot output-directory=sub names
output-format=bblxml output-indent=4 names | output-format=bblxml output-file=- names | output-format=bblxml output-directory=sub names | output-format=bblxml output-file=x names | output-format=bblxml sortdebug names | output-format=bblxml E=latin1 names
xdatamarker=xx xdata | xdatasep=: xdata | xnamesep=: names_x | winunicode names | ssl-noverify-host names | tool-align names | tool names.bib | tool | tool nosuch.bib | tool output-format=bbl names.bib | tool output-format=dot names.bib | tool names.bib xdata.bib
tool names.bltxml | tool input-format=nosuch names.bib | input-format=bibtex names | tool input-format=biblatexml names.bib | tool output-file=- names.bib | tool output-file=- quiet names.bib | tool output-file=- output-format=biblatexml names.bib
tool output-directory=sub names.bib | tool output-directory=sub output-format=biblatexml names.bib | tool no-bltxml-schema output-format=biblatexml names.bib | tool output-format=bibtex output-indent=2t names.bib | tool output-indent=x names.bib | tool output-indent=0 names.bib
tool output-align output-indent=3 names.bib | tool wraplines=50 output-align examples.bib | tool wraplines examples.bib | tool output-fieldcase=nosuch names.bib | tool output-fieldcase=TITLE names.bib | tool output-listsep=; output-namesep=und names.bib
tool output-xname output-xnamesep=: names_x.bib | tool output-annotation-marker=@@ output-named-annotation-marker=@ annotations.bib | tool output-xdatamarker=XX output-xdatasep=; output-xnamesep=: xdata.bib | tool output-legacy-dates dateformats.bib
tool output-field-order=nosuch,title,names,lists,dates,author names.bib | tool output-field-replace=title names.bib | tool output-field-replace=title:t,author:a names.bib | tool output-macro-fields=month names.bib | tool output-no-macrodefs names.bib | tool output-all-macrodefs names.bib
tool output-resolve-sets sets.bib | tool output-resolve-crossrefs crossrefs.bib | tool output-resolve-xdata xdata.bib | tool noskipduplicates examples.bib | tool nostdmacros examples.bib | tool strip-comments examples.bib | tool E=latin1 examples.bib | tool E=ascii output-safecharsset=full examples.bib
tool e=latin1 encoding1.bib | tool l=de names.bib | tool sortdebug names.bib | tool nolog names.bib | tool logfile=x names.bib | tool onlylog names.bib | tool isbn-normalise isbn13 examples.bib | tool validate-datamodel dm-constraints.bib | tool nodieonerror validate-datamodel examples.bib
tool configfile=tool-test.conf tool.bib | tool configfile=tool-testsort.conf tool.bib | tool configfile=tool-testconfig.conf tool.bib | tool g=tool-test.conf output-format=biblatexml output-resolve tool.bib | configfile=biber-test.conf names | configfile=biber-test.conf general | g=nosuch.conf names
g=biber-test.conf noconf names | noconf names | validate-config g=biber-test.conf names | tool g=tool-testsort.conf output-align examples.bib | tool g=biber-test.conf examples.bib | g=tool-test.conf names
"""


def argument_cases():
    for row in ARGUMENTS.strip().split('\n'):
        for words in row.split('|'):
            args = []
            for w in words.split():
                bare = w in ('level=1', 'x', '1=2', 'normalization=NFC', 'upper_before_lower=1', 'backwards=2', 'nosuch=1', 'other', 'section', 'xref', 'nosuch', 'o', 'sort') and args and args[-1] in ('-c', '--logfile', '--dot-include', '--collate-options')
                file = w == 'names' or w == words.split()[-1] and '=' not in w and w not in ('nosuch', 'tool', 'quiet')
                args.append(w if bare or file or w.startswith('-') else ('-' if len(w.split('=')[0]) == 1 else '--') + w)
            yield Case('args ' + (' '.join(args) or 'none'), args, files={'sub/names.bib': b'@book{Doe1, author={Doe, John}, title={In a folder}}\n'}, suite=True)


def recode_cases():
    """tables of the user's own for LaTeX's commands, and commands of all kinds in odd places"""
    with open(os.path.join(ROOT, 'vendor/biber/lib/Biber/LaTeX/recode_data.xml'), encoding='utf-8') as f:
        table = f.read()
    names, texts = (list(dict.fromkeys(html.unescape(t) for t in re.findall(p, table))) for p in (r'<from[^>]*>([^<]+)</from>', r'<to[^>]*>([^<]+)</to>'))
    own = table.replace('<map><from>AA</from> ', '<map><from>myfoo</from><to hex="1FA">\u01fa</to></map>\n<map><from>AA</from> ', 1).replace('<maps type="diacritics" set="base,full">', '<maps type="diacritics" set="base,full">\n<map><from>zz</from><to hex="361">\u0361</to></map>', 1)
    odd = ['a', 'e', 'i', 'Z', '\\i', '{a}', '{\\i}', '{ab}', '\\j', 'é', 'ß', ' ', '  ', '{}', '{\\textsuperscript{', '}}', '\\"', "\\'", '\\`', '\\c', '\\v ', '\\v{', '}', '{', 'x^', '$', '\\foo{bar}{a}', '\\char"41 ', '--', '---', '\\not\\', '\\ding{33}', '\\hbox {a}', ', ', '.', '\\t{oo}', '\\H ', '\\zz{b}', '\\myfoo ']
    r = random.Random('recode')
    def text():
        out, depth = '', 0
        for _ in range(r.randint(1, 7)):
            for c in r.choice([r.choice(odd), r.choice(odd), '\\' + r.choice(names) + r.choice(['', '{}', ' ', '{a}']), r.choice(texts)]):
                depth += (c == '{') - (c == '}')
                if depth < 0:
                    depth = 0
                else:
                    out += c
        return out.rstrip('\\') + '}' * depth
    data = '\n'.join('@book{k%d,\n  title = {%s},\n  note = {%s},\n}\n' % (i, text(), text()) for i in range(400)).encode()
    for sets in ('', 'decodecharsset=full', 'decodecharsset=full output-safechars output-safecharsset=full', 'output-safechars decodecharsset=null', 'output-safechars output-safecharsset=full decodecharsset=null'):
        for name in ('', 'same.xml', 'own.xml'):
            args = ['--' + a for a in sets.split() + (['recodedata=' + name] if name else [])]
            yield Case('recode ' + (' '.join(args) or 'none'), ['--tool', *args, 'data.bib'], files={'data.bib': data, 'same.xml': table.encode(), 'own.xml': own.encode()})


def documents(options):
    """documents with all styles there are, and with many options and settings: name, options of the package, what comes before the text, the text"""
    cites = r'\nocite{*}\cite{aksin,angenendt,companion,knuth:ct:a}\printbibliography'
    folders = [os.path.join(ROOT, 'texlive-release/texmf-dist')] + ([os.path.abspath(options.styles)] if options.styles else [])
    styles = sorted({n[:-4] for top in folders for _, _, names in os.walk(os.path.join(top, 'tex')) for n in names if n.endswith('.bbx')} - {'standard'})
    for style in styles:
        yield 'style ' + style, 'style=' + style, '', cites
    for sorting in 'nty nyt nyvt anyt anyvt ynt ydnt none debug'.split():
        for style in ('numeric', 'alphabetic', 'authoryear'):
            yield 'sorting %s %s' % (sorting, style), 'style=%s,sorting=%s' % (style, sorting), '', cites
    for uniquename in 'true false full init allfull allinit mininit minfull'.split():
        for uniquelist in 'true false minyear'.split():
            yield 'unique %s %s' % (uniquename, uniquelist), 'style=authoryear,uniquename=%s,uniquelist=%s' % (uniquename, uniquelist), '', cites
    for name, choice in OPTIONS.items():
        for style in ('alphabetic', 'authoryear-comp'):
            yield 'option %s %s' % (name, style), 'style=%s,%s' % (style, choice), '', cites
    for locale in 'de de__phonebook sv es es__traditional pl cs da fr__CA hu tr ru zh__pinyin zh__stroke ja ko ar lt vi et'.split():
        yield 'locale ' + locale, 'style=authoryear,sortlocale=' + locale, '', cites
    for language in 'german ngerman french spanish swedish czech polish'.split():
        yield 'language ' + language, 'style=alphabetic,language=' + language, '', cites
    for name, (before, text) in SETTINGS.items():
        for style in ('alphabetic', 'authoryear', 'numeric'):
            yield 'setting %s %s' % (name, style), 'style=' + style, before, text or cites


OPTIONS = {
    'maxnames': 'maxnames=1,minnames=1', 'maxbibnames': 'maxbibnames=99,maxcitenames=2', 'maxalphanames': 'maxalphanames=1', 'maxsortnames': 'maxsortnames=1',
    'giveninits': 'giveninits=true', 'useprefix': 'useprefix=true', 'useauthor': 'useauthor=false', 'useeditor': 'useeditor=false', 'terseinits': 'giveninits=true,terseinits=true',
    'singletitle': 'singletitle=true,uniquetitle=true,uniquework=true,uniquebaretitle=true,uniqueprimaryauthor=true', 'labeldate': 'labeldateparts=true', 'nolabeldate': 'labeldateparts=false',
    'labelalpha': 'labelalpha=true', 'labeltitle': 'labeltitle=true,labeltitleyear=true', 'labelnumber': 'labelnumber=true', 'defernumbers': 'defernumbers=true',
    'dates': 'date=iso,seconds=true', 'julian': 'julian=true', 'era': 'dateera=secular,datecirca=true,dateuncertain=true', 'nodateparts': 'datezeros=false',
    'crossrefs': 'mincrossrefs=1', 'crossrefs9': 'mincrossrefs=99,minxrefs=99', 'dataonly': 'dataonly=true', 'skipbib': 'skipbib=true', 'skiplab': 'skiplab=true', 'refsegment': 'refsegment=section',
    'nosorting': 'sortcites=true,sorting=none', 'safeinputenc': 'safeinputenc=true', 'bibencoding': 'bibencoding=latin1', 'texencoding': 'texencoding=ascii', 'texlatin': 'texencoding=latin1',
    'datamodel': 'datamodel=', 'nohashothers': 'nohashothers=true', 'nosortothers': 'nosortothers=true', 'nohash': 'nohashothers=true,nosortothers=true,maxnames=1', 'related': 'related=false', 'origdate': 'origdate=year,urldate=short',
    'sortcase': 'sortcase=false,sortupper=false', 'uniqueall': 'uniquename=allfull,maxnames=1,uniquelist=true',
}

SETTINGS = {
    'sections': ('', r'''\begin{refsection}\cite{aksin,angenendt}\printbibliography\end{refsection}\begin{refsection}\cite{knuth:ct:a,knuth:ct}\nocite{*}\printbibliography[sorting=ynt]\end{refsection}\cite{companion}\printbibliography'''),
    'sections apart': ('', r'''\begin{refsection}[biblatex-examples.bib]\cite{aksin,no:such:key}\printbibliography\end{refsection}\begin{refsection}\cite{no:such:key}\printbibliography\end{refsection}'''),
    'nothing': ('', r'\printbibliography'),
    'lists': ('', r'''\nocite{*}\printbibliography[sorting=nyt,type=book]\printbibliography[sorting=ydnt,nottype=book]\printbiblist{shorthand}\printbibliography[keyword=primary]'''),
    'contexts': (r'''\DeclareRefcontext{a}{sorting=nyt,labelprefix=A}\newrefcontext[labelprefix=B,sorting=ynt]''', r'''\nocite{*}\cite{aksin}\printbibliography\newrefcontext{a}\cite{angenendt}\printbibliography\endrefcontext'''),
    'sets': (r'''\DeclareBibliographyCategory{x}\addtocategory{x}{aksin}''', r'''\defbibentryset{one}{aksin,angenendt,companion}\cite{one,set}\nocite{*}\printbibliography[category=x]'''),
    'template sort': (r'''\DeclareSortingTemplate[locale=de]{own}{\sort{\citeorder}\sort[direction=descending]{\field{year}\literal{9999}}\sort[final]{\field{sortkey}}\sort{\name{author}\name{editor}}\sort{\field[padside=left,padwidth=5,padchar=0]{volume}\literal{0000}}\sort[sortcase=true]{\field[strside=right,strwidth=3]{title}}}\ExecuteBibliographyOptions{sorting=own}''', ''),
    'template alpha': (r'''\DeclareLabelalphaTemplate{\labelelement{\field[final]{shorthand}\field{label}\field[varwidthlist]{labelname}\field[strwidth=2,strside=left,ifnames=1]{labelname}}\labelelement{\literal{:}}\labelelement{\field[strwidthmax=4,compound=true]{title}}\labelelement{\field[strwidth=2,strside=right]{year}}}\ExecuteBibliographyOptions{labelalpha=true}''', ''),
    'template alpha types': (r'''\DeclareLabelalphaTemplate[book,article]{\labelelement{\field[varwidth,names=2,namessep={/},noalphaothers=true]{labelname}}\labelelement{\field[varwidth]{title}}}\DeclareLabelalphaTemplate{\labelelement{\field[varwidthnorm]{labelname}}\labelelement{\field[strwidthfixed=1,varwidthnorm]{title}}}\ExecuteBibliographyOptions{labelalpha=true}''', ''),
    'template names': (r'''\DeclareSortingNamekeyTemplate{\keypart{\namepart[use=true]{prefix}\namepart{family}}\keypart{\namepart[inits=true]{given}}\keypart{\literal{x}}\keypart{\namepart{suffix}}}\DeclareLabelalphaNameTemplate{\namepart[use=true,pre=true,strwidth=1,compound=true]{prefix}\namepart[strwidth=2]{family}\namepart[strwidth=1]{given}}\DeclareUniquenameTemplate{\namepart[use=true,base=true]{prefix}\namepart[base=true]{family}\namepart[disambiguation=none]{given}\namepart{suffix}}''', ''),
    'template hash': (r'''\DeclareNamehashTemplate{\namepart{family}\namepart[hashscope=init]{given}\namepart{prefix}\namepart{suffix}}''', ''),
    'label fields': (r'''\DeclareLabelname{\field{editor}\field{author}}\DeclareLabeltitle{\field{shorttitle}\field{title}\field{maintitle}}\DeclareLabeldate{\field{origdate}\field{date}\field{eventdate}\literal{nodate}}\DeclareExtradate{\scope{\field{labelyear}\field{year}}\scope{\field{labelmonth}}}''', ''),
    'presort': (r'''\DeclarePresort{xx}\DeclarePresort[book]{aa}\DeclarePresort[article]{zz}''', ''),
    'nosort': (r'''\DeclareNosort{\nosort{settitles}{\regexp{The\s+}}\nosort{setnames}{\regexp{[\x{2bf}\x{2018}]}}\nosort{type_name}{\regexp{a}}}\DeclareNolabel{\nolabel{\regexp{[\p{P}\p{S}\p{C}]+}}}\DeclareNolabelwidthcount{\nolabelwidthcount{\regexp{e}}}\DeclareNonamestring{\nonamestring{labelname}{\regexp{[A-F]}}}''', ''),
    'sort sets': (r'''\DeclareSortExclusion{book}{title}\DeclareSortInclusion{book}{sorttitle}\DeclareSortTranslit{\translit[ru]{sorttitle}{din1505}}''', ''),
    'inheritance': (r'''\DeclareDataInheritance{collection}{incollection}{\inherit{introduction}{note}\noinherit{title}}\DefaultInheritance{all=true,override=true}\DefaultInheritance[except]{*}{*}{all=false}\ResetDataInheritance''', ''),
    'maps': (r'''\DeclareSourcemap{\maps[datatype=bibtex,overwrite]{\map{\pertype{book}\pernottype{article}\step[fieldsource=title,match=\regexp{\A(.)(\w+)},final]\step[fieldset=note,fieldvalue={$2-$1}]\step[fieldset=note,origfieldval,append]}\map[foreach={title,note,publisher}]{\step[fieldsource=\regexp{$MAPLOOP},match=\regexp{(?i)the},replace={THE}]}\map{\step[typesource=thesis,typetarget=book,final]\step[fieldset=keywords,fieldvalue={thesis,x}]}\map{\step[notfield=year,final]\step[fieldset=usera,fieldvalue={none}]\step[fieldsource=usera,fieldtarget=userb]}\map{\step[entrynull,entrytarget=x]\step[fieldset=note,null]}}}''', ''),
    'map entries': (r'''\DeclareStyleSourcemap{\maps[datatype=bibtex]{\map{\pertype{article}\step[entryclone=c-,entrytarget=c]\step[fieldsource=entrykey,match=\regexp{knuth}]\step[entrynew=new\regexp{1},entrynewtype=misc]\step[entrytarget=new1,fieldset=title,fieldvalue=New]}}}''', ''),
    'constraints': (r'''\DeclareDatamodelEntrytypes{thing}\DeclareDatamodelFields[type=field,datatype=literal]{colour}\DeclareDatamodelEntryfields[thing]{colour}''', ''),
    'options by type': (r'''\ExecuteBibliographyOptions[book]{maxnames=1,useprefix=true,skipbib=false}\ExecuteBibliographyOptions[article]{uniquename=init,labeltitle=true,skiplab=true}\ExecuteBibliographyOptions[online]{useauthor=false,singletitle=true}''', ''),
    'entries': (r'''\begin{filecontents*}[overwrite]{own.bib}
@string{me = "Doe, Jane and van der Berg, Jan and others"}
@preamble{"\newcommand{\x}{y}"}
@comment{nothing}
@book{a, author = me, title = {{\"U}ber} # " alles", date = {1990/}, options = {useprefix=true}, keywords={a, b ,c}, ids={a1,a2}}
@book{b, author = {Doe, John and Doe, Jane}, title = {Und}, date = {-0043-03-15~}, crossref = {a}, shorthand={BB}, pages={1--3, 5, vii-x}}
@article{c, author = {family=Doe, given=Jane, prefix=de, useprefix=true and {The Company}}, title = {A \emph{b} c}, journaltitle={J}, date={2001-21/2003?}, url={http://x.y/ä b}, doi={10.1/ä}, related={a,b}, relatedtype={reprint}, relatedstring={x}}
@misc{d, author = {Doe, J.}, date = {199X}, xdata={e}, title+an = {=highlight}, author+an = {1=self;1:family="lit"}, isbn={9780306406157}}
@xdata{e, title={From elsewhere}, publisher={P and Q}, location={A and others}}
@set{f, entryset={a,c}}
@book{a, title={again}}
@incollection{g, author={Ng, A. and Ng, B}, booktitle={B}, year=2000, month=jan, editor=me, gender={sm}}
@unknowntype{h, title={x}, foo={bar}, year={c. 1900}, month={Foo}}
\end{filecontents*}\addbibresource{own.bib}''', r'\cite{a,a1,b,c,d}\nocite{*}\printbibliography'),
}

DOCUMENT = r'''\documentclass{article}
\usepackage[utf8]{inputenc}
%s\usepackage[backend=biber,%s]{biblatex}
\addbibresource{biblatex-examples.bib}
%s
\begin{document}
%s
\end{document}
'''


def typeset(tex, options):
    """the control file and own data of a document"""
    path = os.path.join(KEPT, 'tex-' + hashlib.md5((tex + (options.styles or '')).encode()).hexdigest())
    if not os.path.exists(path):
        with tempfile.TemporaryDirectory(prefix='biber-') as top:
            with open(os.path.join(top, 'doc.tex'), 'w', encoding='utf-8') as f:
                f.write(tex)
            env = {'PATH': OFFICIAL + ':/usr/bin:/bin', 'HOME': top, 'TEXMFHOME': os.path.abspath(options.styles) if options.styles else top, 'LC_ALL': 'en_US.UTF-8'}
            for engine in ('pdflatex', 'xelatex'):
                if not os.path.exists(os.path.join(top, 'doc.bcf')):
                    subprocess.run([os.path.join(OFFICIAL, engine), '-no-shell-escape', '-interaction=batchmode', 'doc.tex'], cwd=top, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
            files = {n: open(os.path.join(top, n), 'rb').read() for n in ('doc.bcf', 'own.bib') if os.path.exists(os.path.join(top, n))}
        if 'doc.bcf' not in files:
            return files
        with open(path, 'wb') as f:
            pickle.dump(files, f)
    with open(path, 'rb') as f:
        return pickle.load(f)


def cases(options):
    yield from suite_cases()
    yield from argument_cases()
    yield from made(Case, suite_files(), options.seed)
    yield from recode_cases()
    for name in sorted(os.listdir(os.path.join(options.styles, 'doc'))) if options.styles else []:
        # the data that comes with a package, by its styles and others; named PACKAGE--FILE.bib
        folder = os.path.join(options.styles, 'tex/latex', name.split('--')[0])
        own = sorted(n[:-4] for _, _, names in os.walk(folder) for n in names if n.endswith('.bbx'))[:4]
        for style in dict.fromkeys(own + ['alphabetic', 'authoryear']):
            tex = DOCUMENT % ('', 'style=' + style, '', r'\nocite{*}\printbibliography\printbiblist{shorthand}')
            yield Case('data %s %s' % (name[:-4], style), ['doc'], files={'data.bib': open(os.path.join(options.styles, 'doc', name), 'rb').read()}, tex=tex.replace('biblatex-examples', 'data'))
    for name, choice, before, text in documents(options):
        extra = r'\usepackage[%s]{babel}' % choice.split('language=')[1] + '\n' if 'language=' in choice else ''
        yield Case('tex ' + name, ['doc'], tex=DOCUMENT % (extra, choice.replace('language=', 'autolang=hyphen,language=') if extra else choice, before, text))


def tidy(name, data, sort_warnings=False):
    """what is left to compare of a file or an output"""
    if name in ('stdout', 'stderr') or name.endswith('.blg'):
        data = re.sub(rb'^\[\d+\]', b'[0]', data, flags=re.M)
        data = re.sub(rb'(?m)=== .*$', b'=== time', data)
        data = re.sub(rb' at \S*\.pm line \d+(, <\w+> (line|chunk) \d+)?\.', b'', data)
        out, run = [], []
        for line in data.split(b'\n'):
            if any(r in line for r in RANDOM):
                run.append(line)
            else:
                out += sorted(run) + [line]
                run = []
        data = b'\n'.join(out + sorted(run))
        if sort_warnings:
            lines = data.split(b'\n')
            warned = sorted(l for l in lines if b'WARN' in l or b'ERROR' in l)
            data = b'\n'.join([l for l in lines if b'WARN' not in l and b'ERROR' not in l] + warned)
    if name.endswith('.bltxml'):
        # options and the attributes made from them come in the order of hashes
        data = re.sub(rb'(<bltx:options>)([^<]*)', lambda m: m[1] + b','.join(sorted(m[2].split(b','))), data)
        data = re.sub(rb'(<bltx:names?)((?: \w+="[^"]*")+)', lambda m: m[1] + b''.join(sorted(re.findall(rb' \w+="[^"]*"', m[2]))), data)
    if name.endswith('.bblxml'):
        data = re.sub(rb'(?:^ *<bbl:keyalias .*\n)+', lambda m: b''.join(sorted(m[0].splitlines(True))), data, flags=re.M)
    if name == 'stderr':
        data = b'\n'.join(l for l in data.split(b'\n') if not re.match(rb"(Use of uninit|Argument .* isn't numeric|Wide character|substr outside|Increasing \$Text::Wrap|splice\(\) offset)", l))
    return data


def schema(data):
    """a schema with the parts in a fixed order, as the original writes them in the order of its hashes; and its lines"""
    def form(e):
        return (e.tag, sorted(e.attrib.items()), (e.text or '').strip(), sorted(form(x) for x in e))
    try:
        return b'\n'.join([repr(form(ElementTree.fromstring(data))).encode()] + sorted(data.split(b'\n')))
    except ElementTree.ParseError:
        return data


def run(case, program):
    """status, output and files of a run in a new folder"""
    with tempfile.TemporaryDirectory(prefix='biber-') as top:
        top = os.path.realpath(top)
        here = os.path.join(top, 'work')
        os.makedirs(here)
        files = {**(suite_files() if case.suite else {}), **case.files}
        new_entries = len(re.findall(rb'map_entry_(?:clone|new)=', files.get('biber.conf', b'')))  # which Perl reports in the order of a hash
        for n, data in files.items():
            os.makedirs(os.path.dirname(os.path.join(here, n)), exist_ok=True)
            with open(os.path.join(here, n), 'wb') as f:
                f.write(data)
        env = {'PATH': OFFICIAL + ':/usr/bin:/bin', 'HOME': os.path.join(top, 'home'), 'LC_ALL': 'en_US.UTF-8', 'TMPDIR': '/tmp', 'PYTHONDONTWRITEBYTECODE': '1', **case.env}
        os.makedirs(env['HOME'], exist_ok=True)
        try:
            # `limited` puts both outputs together, so the errors go to a file
            p = subprocess.run([*program[:-1], '/bin/sh', '-c', 'exec "$0" "$@" 2>../stderr', program[-1], *case.args], cwd=here, env=env, input=case.stdin, capture_output=True, timeout=120)
            status, out = p.returncode, p.stdout
        except subprocess.TimeoutExpired:
            status, out = 'timeout', b''
        left = {'stdout': out}
        for folder, _, names in os.walk(top):
            for n in names:
                path = os.path.relpath(os.path.join(folder, n), here)
                with open(os.path.join(folder, n), 'rb') as f:
                    data = f.read()
                if files.get(path) != data:
                    left['stderr' if path == '../stderr' else path] = data
        return status, {n: tidy(n, d.replace(top.encode(), b'TOP'), new_entries > 1) for n, d in left.items()}


def official(case, fresh):
    files = {**(suite_files() if case.suite else {}), **case.files}
    key = hashlib.md5(repr((3 if b'map_entry' not in case.files.get('biber.conf', b'') else 5, case.args, case.env, case.stdin, sorted((n, hashlib.md5(d).digest()) for n, d in files.items()))).encode()).hexdigest()
    path = os.path.join(KEPT, key)
    if not fresh and os.path.exists(path):
        with open(path, 'rb') as f:
            return pickle.load(f)
    result = run(case, [os.path.join(OFFICIAL, 'biber')])
    new = '%s.%d' % (path, threading.get_ident())  # as two cases may come to the same
    with open(new, 'wb') as f:
        pickle.dump(result, f)
    os.replace(new, path)
    return result


# how Perl ends a program that has a bug: undefined subroutines in the output as bblxml, no file for the schema with --output-format=bibtex, no OpenSSL for https
CRASH = re.compile(rb"Undefined subroutine|Can't call method|Can't load '|Can't bless non-reference|Can't locate object method|empty XPath found|bad name|XPath error|Can't use .* as .* ref")


# what is known to differ: messages about how the original works inside, a style sheet for reading control files, and schemas
KNOWN = re.compile(r'debug|trace|convert.control|validate.(control|config|bblxml|bltxml)')


def compare(case, options):
    """what differs and how, or `None` and the reason why nothing can be compared"""
    if case.tex:
        case.files = {**case.files, **typeset(case.tex, options)}
        if 'doc.bcf' not in case.files:
            return None, 'the document gives no control file'
    if case.first:
        case.files = {**case.files, **{n: d for n, d in official(case.first, options.fresh)[1].items() if n.endswith(('.bltxml', '.bib'))}}
    want = official(case, options.fresh)
    if want[0] == 25 and CRASH.search(want[1].get('stderr', b'')):
        return None, 'the official biber crashes'
    limit = [os.path.join(ROOT, 'tools/limited'), '-m', '2', '-w', '1']
    got = run(case, [*limit, os.path.join(options.bin, 'biber')])
    case.found = [{x for x in case.expected if x.encode() in b.get(case.args[-1] + '.bbl', b'')} for b in (want[1], got[1])]
    bad, text = [], []
    if want[0] != got[0]:
        bad.append('status %s, not %s' % (got[0], want[0]))
    for n in sorted({*want[1], *got[1]}):
        a, b = want[1].get(n), got[1].get(n)
        if a is not None and b is not None and n.endswith('.rng'):
            a, b = schema(a), schema(b)
        if a is not None and n.endswith(('.bltxml', '.bblxml')):
            a = tidy(n, a)
        if a == b:
            continue
        bad.append(n if a is not None and b is not None else ('no ' if b is None else 'extra ') + n)
        if a is not None and b is not None:
            text += difflib.unified_diff(a.decode('utf-8', 'backslashreplace').split('\n'), b.decode('utf-8', 'backslashreplace').split('\n'), 'official ' + n, 'ours ' + n, n=1, lineterm='')
    return bad, text


def main():
    p = argparse.ArgumentParser(usage=__doc__.split('\n\n')[1][7:])
    p.add_argument('-k', default='')
    p.add_argument('-v', action='store_true')
    p.add_argument('-n', type=int, default=30)
    p.add_argument('--bin', default=os.path.join(BIN, 'new'))
    p.add_argument('--styles')
    p.add_argument('--seed', default='')
    p.add_argument('--list', action='store_true')
    p.add_argument('--fresh', action='store_true')
    p.add_argument('--jobs', type=int, default=8)
    options = p.parse_args()
    options.bin = os.path.abspath(options.bin)
    os.makedirs(KEPT, exist_ok=True)
    subprocess.run([os.path.join(OFFICIAL, 'biber'), '--version'], capture_output=True)  # unpacks itself into a folder in /tmp, which two at once cannot do
    chosen = [c for c in cases(options) if options.k in c.name]
    if options.list:
        for c in chosen:
            print(c.name, '  biber', *c.args)
        return 0
    same = left_out = known = 0
    with ThreadPoolExecutor(options.jobs) as pool:
        for case, (bad, text) in zip(chosen, pool.map(lambda c: compare(c, options), chosen)):
            if bad is None:
                print('LEFT OUT %s: %s' % (case.name, text))
                left_out += 1
                continue
            if not bad:
                same += 1
                continue
            if KNOWN.search(case.name):
                known += 1
                print('KNOWN %s: %s' % (case.name, ', '.join(bad)))
                continue
            print('DIFFERS %s: %s' % (case.name, ', '.join(bad)))
            if options.v:
                print('\n'.join('    ' + l[:300] for l in text[:options.n]))
    wanted = {x for c in chosen for x in c.expected}
    if wanted:
        there = [len(set().union(*(c.found[i] for c in chosen if getattr(c, 'found', None)))) for i in (0, 1)]
        print('of %d entries that the tests expect, %d are in the .bbl files, with the official biber %d' % (len(wanted), there[1], there[0]))
    print('%d of %d the same%s%s' % (same, len(chosen) - left_out, ', %d known to differ' % known if known else '', ', %d left out' % left_out if left_out else ''))
    return same + known + left_out != len(chosen)


if __name__ == '__main__':
    sys.exit(main())
