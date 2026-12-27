"""Made-up files for biber.py: configurations with every option, and random source maps, templates, inheritance and data, the same in every run."""
import unicodedata, random, re
from xml.sax.saxutils import quoteattr, escape

FLAGS = '''clrmacros collate convert_control debug dieondatamodel dieonwarning fastsort fixinits nodieonerror nolog nostdmacros onlylog output_align output_all_macrodefs output_legacy_dates
output_no_macrodefs output_resolve_xdata output_resolve_crossrefs output_resolve_sets output_safechars output_xname quiet sortcase ssl-nointernalca sortupper glob_datasources isbn10 isbn13 isbn_normalise
no_bltxml_schema no_default_datamodel noskipduplicates nouri_encode sortdebug strip_comments tool_noremove_missing_dependants validate_datamodel wraplines xname'''.split()
TEXTS = {
    'annotation_marker': '~~', 'dot_include': 'section,xdata,crossref', 'decodecharsset': 'full', 'input_encoding': 'latin1', 'listsep': 'und', 'logfile': 'elsewhere', 'mincrossrefs': '1', 'mssplit': '=', 'namesep': '&',
    'others_string': 'usw', 'output_annotation_marker': '~~', 'output_directory': 'sub', 'output_encoding': 'latin1', 'output_fieldcase': 'title', 'output_field_replace': 'author:writer,title:name', 'output_file': 'made',
    'output_format': 'bibtex', 'output_indent': '3t', 'output_listsep': 'oder', 'output_namesep': 'und', 'output_safecharsset': 'full', 'output_xdatamarker': 'xd', 'output_xdatasep': '+', 'output_xnamesep': ':', 'sortlocale': 'sv',
    'input_format': 'bibtex', 'minxrefs': '1', 'named_annotation_marker': ';', 'output_field_order': 'title,names,dates', 'output_named_annotation_marker': '%', 'xsvsep': '\\s*;\\s*', 'xdatamarker': 'xd', 'xdatasep': '+', 'xnamesep': ':',
    'nosuchoption': '1',
}
LISTS = {
    'noinit': '<noinit><option value="\\b\\p{Ll}{2}\\p{Pd}"/><option value="[\\x{2bf}\\x{2018}]"/></noinit>', 'nolabel': '<nolabel><option value="[aeiou]"/><option value="\\p{Lu}"/></nolabel>',
    'nolabelwidthcount': '<nolabelwidthcount><option value="[a-c]"/></nolabelwidthcount>',
    'nosort': '<nosort><option name="setnames" value="\\A\\p{L}{2}\\p{Pd}"/><option name="author" value="[aeiou]"/><option name="settitles" value="(The|A)\\s+"/></nosort>',
    'nosort old': '<nosort name="author">[aeiou]</nosort>', 'nonamestring': '<nonamestring><option name="author" value="[aeiou]"/></nonamestring>',
    'collate': '<collate_options><option name="level" value="1"/><option name="table" value="nosuch.txt"/></collate_options>', 'collate more': '<collate_options><option name="level" value="2"/><option name="backwards" value="2"/></collate_options>',
    'presort': '<presort>zz</presort><presort type="book">aa</presort><presort type="article">mm</presort>', 'exclusion': '<sortexclusion type="book"><exclusion>author</exclusion></sortexclusion><sortexclusion type="*"><exclusion>title</exclusion></sortexclusion><sortinclusion type="article"><inclusion>title</inclusion></sortinclusion>',
    'translit': '<transliteration entrytype="*"><translit target="author" from="iast" to="devanagari"/><translit target="settitles" from="russian" to="ala-lc"/></transliteration>',
    'datafieldset': '<datafieldset name="setnames"><member datatype="name" fieldtype="list"/><member field="title"/></datafieldset><nosort><option name="setnames" value="[aeiou]"/></nosort>',
    'nothing': '', 'comment': '<!-- nothing -->', 'twice': '<sortlocale>sv</sortlocale><sortlocale>de</sortlocale>', 'empty': '<namesep></namesep>', 'blank': '<namesep> </namesep>',
}
FIELDS = 'author editor title subtitle date year journaltitle booktitle publisher location note usera userb userc keywords shorttitle volume number pages entrykey entrytype langid abstract nosuch options crossref doi url annotation'.split()
TYPES = 'article book collection incollection inproceedings thesis online misc report manual unpublished set nosuch patent proceedings'.split()
PATTERNS = ['a', '.', '^(.)', '(.+)', '\\s+', '(\\w+)\\s+(\\w+)', '[aeiou]+', '\\d+', '(\\d)(\\d)', '\\A\\W*', '$', 'the', 'x*', '\\p{Lu}', '\\P{L}', '(?i:AN)', '\\bof\\b', '(', '[', '\\N{U+e9}', '(a|b)(c)?', '{', '\\{[^}]*\\}', '.*?,']
TARGETS = ['x', '', '$1', '$2$1', '<$1>', '\\L$1', '\\U$1', '\\u$1', '\\u\\L$1', '$&amp;', '$0', '$3', '${1}0', '\\$1', '\\\\', '"', '@', 'é', '\\x{e9}', '\\n', '$', '%', '~{}']


def step(r):
    a = {}
    kind = r.random()
    if kind < .06:
        a['map_entry_clone'] = r.choice(['c-', 'clone', 'two-'])
    elif kind < .1:
        a.update(map_entry_new='new%d' % r.randrange(3), map_entry_newtype=r.choice(TYPES[:6]))
        if r.random() < .3:
            a['map_entrytarget'] = 'loopkey'
    elif kind < .13:
        a['map_entry_null'] = '1'
    elif kind < .25:
        a['map_type_source'] = r.choice(TYPES)
        if r.random() < .8:
            a['map_type_target'] = r.choice(TYPES)
    elif kind < .65:
        a['map_field_source'] = r.choice(FIELDS)
        what = r.random()
        if what < .2:
            a['map_field_target'] = r.choice(FIELDS)
        elif what < .9:
            a[r.choice('map_match map_match map_matchi map_notmatch map_notmatchi'.split())] = r.choice(PATTERNS)
            if r.random() < .6:
                a['map_replace'] = r.choice(TARGETS)
        elif what < .97:
            a[r.choice(['map_matches', 'map_matchesi'])] = 'the,of,a'
            a['map_replace'] = r.choice(['x,y,z', 'x,y'])
    elif kind < .72:
        a[r.choice(['map_notfield'])] = r.choice(FIELDS)
    elif kind < .77:
        a[r.choice('map_entrykey_cited map_entrykey_nocited map_entrykey_citedornocited map_entrykey_allnocited map_entrykey_starnocited'.split())] = '1'
    if kind >= .77 or r.random() < .1:
        a['map_field_set'] = r.choice(FIELDS)
        a.update(r.choice([{'map_null': '1'}, {'map_origfield': '1'}, {'map_origfieldval': '1'}, {'map_origentrytype': '1'}, *[{'map_field_value': v} for v in ('text', '$1', '$2-$1', 'a, b', '$MAPUNIQVAL', '$MAPLOOP', '\\U$1', 'Doe, John', '2001-02')]]))
        if r.random() < .3:
            a[r.choice(['map_append', 'map_appendstrict'])] = '1'
    if r.random() < .3:
        a['map_final'] = '1'
    return '<map_step %s/>' % ' '.join('%s=%s' % (k, quoteattr(v).replace('&amp;amp;', '&amp;')) for k, v in a.items())


def sourcemap(r):
    out = []
    for _ in range(r.randint(1, 4)):
        a = ''
        if r.random() < .5:
            a += ' map_overwrite="%d"' % r.randrange(2)
        if r.random() < .15:
            a += ' map_foreach="%s"' % r.choice(['a,b,c', 'title', 'keywords', 'usera'])
        limits = ''.join('<per_type>%s</per_type>' % r.choice(TYPES) for _ in range(r.randint(0, 2) if r.random() < .3 else 0))
        limits += r.choice(['<per_datasource>data.bib</per_datasource>', '<per_datasource>other.bib</per_datasource>']) if r.random() < .15 else ''
        out.append('<map%s>%s%s</map>' % (a, limits, ''.join(step(r) for _ in range(r.randint(1, 5)))))
    return '<sourcemap><maps datatype="bibtex"%s>%s</maps></sourcemap>' % (r.choice(['', ' map_overwrite="1"', ' map_overwrite="0"']), ''.join(out))


def sorting(r, name):
    out = ['<sortingtemplate name="%s">' % name]
    for i in range(r.randint(1, 5)):
        a = ''.join(' %s="%s"' % (k, r.choice(v)) for k, v in (('final', '1'), ('sort_direction', ('descending', 'ascending')), ('sortcase', '01'), ('sortupper', '01'), ('locale', ('sv', 'de', 'es__traditional'))) if r.random() < .2)
        out.append('<sort order="%d"%s>' % (i + 1, a))
        for k in range(r.randint(1, 4)):
            a = ''
            if r.random() < .15:
                a += ' substring_side="%s"' % r.choice(['left', 'right'])
            if r.random() < .25:
                a += ' substring_width="%d"' % r.randint(1, 6)
            if r.random() < .25:
                a += ' pad_side="%s"' % r.choice(['left', 'right'])
            if r.random() < .25:
                a += ' pad_width="%d"' % r.randint(1, 8)
            if r.random() < .15:
                a += ' pad_char="%s"' % r.choice('0x')
            if r.random() < .1:
                out.append('<sortitem order="%d" literal="1">%s</sortitem>' % (k + 1, r.choice(['9999', 'zz'])))
                continue
            out.append('<sortitem order="%d"%s>%s</sortitem>' % (k + 1, a, r.choice('presort sortname author editor translator sorttitle title sortyear year month day date labelalpha volume entrykey entrytype citeorder intciteorder extraalpha shorthand sortshorthand labelname labeltitle labelyear journaltitle publisher origyear editora issuetitle sortkey keywords'.split())))
        out.append('</sort>')
    return ''.join(out) + '</sortingtemplate>'


def labelalpha(r):
    out = ['<labelalphatemplate type="global">']
    for i in range(r.randint(1, 4)):
        out.append('<labelelement order="%d">' % (i + 1))
        for k in range(r.randint(1, 3)):
            a = ' final="1"' if r.random() < .25 else ''
            for name, values, how in (('substring_side', ('left', 'right'), .3), ('substring_width', ('1', '2', '3', 'v', 'vf', 'l'), .7), ('substring_width_max', '345', .15), ('substring_fixed_threshold', '12', .1), ('substring_compound', '1', .15), ('ifnames', ('1', '2', '2-', '-1', '1-3'), .2), ('names', ('1', '2', '1-2', '2-'), .15),
                                      ('namessep', '+-', .1), ('noalphaothers', '1', .1), ('uppercase', '1', .15), ('lowercase', '1', .1), ('pad_side', ('left', 'right'), .15), ('pad_char', '0x', .3), ('namestrim', '1', 0)):
                if r.random() < how:
                    a += ' %s="%s"' % (name, r.choice(values))
            out.append('<labelpart order="%d"%s>%s</labelpart>' % (k + 1, a, r.choice('shorthand label labelname author editor year title labeltitle journaltitle entrykey citekey date month volume entrytype translator publisher literal -'.split())))
        out.append('</labelelement>')
    return ''.join(out) + '</labelalphatemplate>'


def nameparts(r, element, name, extra):
    parts = ['prefix', 'family', 'given', 'suffix']
    if r.random() < .5:
        r.shuffle(parts)
    return '<%s name="%s">%s</%s>' % (element, name, ''.join('<namepart order="%d"%s>%s</namepart>' % (i + 1, extra(r, p), p) for i, p in enumerate(parts[:r.randint(1, 4)])), element)


def alphapart(r, _):
    return ''.join(' %s="%s"' % (n, r.choice(v)) for n, v, how in (('use', '1', .3), ('pre', '1', .3), ('substring_width', '123', .4), ('substring_side', ('left', 'right'), .2), ('substring_compound', '1', .2)) if r.random() < how)


def namekey(r, name):
    out = ['<sortingnamekeytemplate name="%s" visibility="%s">' % (name, r.choice(['sort', 'cite']))]
    for i in range(r.randint(1, 4)):
        out.append('<keypart order="%d">' % (i + 1))
        for k in range(r.randint(1, 2)):
            if r.random() < .1:
                out.append('<part type="literal" order="%d">%s</part>' % (k + 1, r.choice('xy')))
            else:
                out.append('<part type="namepart" order="%d"%s>%s</part>' % (k + 1, r.choice(['', '', ' use="1"', ' use="0"', ' inits="1"']), r.choice(['family', 'given', 'prefix', 'suffix'])))
        out.append('</keypart>')
    return ''.join(out) + '</sortingnamekeytemplate>'


def inheritance(r):
    yes = lambda: r.choice(['true', 'false'])
    out = ['<inheritance><defaults inherit_all="%s" override_target="%s"%s>' % (yes(), yes(), r.choice(['', '', ' ignore="singletitle,uniquetitle"']))]
    for _ in range(r.randint(0, 2)):
        out.append('<type_pair source="%s" target="%s" inherit_all="%s" override_target="%s"/>' % (r.choice(['*', *TYPES[:6]]), r.choice(['*', *TYPES[:6]]), yes(), yes()))
    out.append('</defaults>')
    for _ in range(r.randint(1, 4)):
        out.append('<inherit>')
        out += ['<type_pair source="%s" target="%s"/>' % (r.choice(['*', *TYPES[:6]]), r.choice(['*', *TYPES[:6]])) for _ in range(r.randint(1, 3))]
        for _ in range(r.randint(1, 3)):
            field = r.choice(['title', 'subtitle', 'editor', 'author', 'date', 'publisher', 'note', 'location'])
            out.append('<field source="%s" %s/>' % (field, r.choice(['skip="true"', 'target="booktitle"', 'target="usera" override_target="%s"' % yes(), 'target="note"', 'target="author"'])))
        out.append('</inherit>')
    return ''.join(out) + '</inheritance>'


NAMES = ['Doe, John', 'John Doe', 'von der Vogel, Anna', 'de la Cruz, Jr., Mar{\\\'\\i}a', '{Some Group}', 'Jean-Paul Sartre', 'M\\"uller, J.', 'others', 'Doe, Jane', 'Doe, John Q.', 'family=Doe, given=John, given-i={JX}', 'van Gogh, V.', '', 'a, b, c, d', 'Ångström, Åke', 'al-Hassan, Ali',
         'Chou, C{}hu', 'O\'Neil, {\\v S}ime', 'Knuth', 'family=Bo, prefix=von, useprefix=true, given=Al', 'ALL CAPS', 'jean de la fontaine', '王, 小明', 'Čapek, Karel and Čapek, Josef']
VALUES = {
    'title': ['A Title', 'The {Big} Thing: of \\emph{All}', 'Über alles', '$x^2$ and more', '', 'Title--Dash', 'The Same', 'the same', '{Braced}', 'Ein\nZeilenende', '10 Things', 'Zebra', '\\LaTeX{} at \\& co.'],
    'date': ['2001', '2001-02', '2001-02-03', '2001/2003', '2001-02/..', '../2001', '1999~', '2003?', '-0044', '199X', '2001-13', 'nonsense', '2001-21', '2004-02-30', '2001-02-03T10:11:12Z', '1723%', '17uu', '2002/', '/2002', '0000', 'Y-17000', '2001-04-05T01:02:03+05:30/2001-05'],
    'year': ['2001', 'in press', '1999--2000', '-5', '2001a'], 'month': ['3', 'jan', 'March', '13', 'x', 'dec # " 5"'], 'volume': ['1', 'XII', '3--5', '12a'], 'pages': ['1--10', '5', '1-2,7', 'i--xx', '10--5', '100-09', '12f.', 'e12--e13', '1–2'],
    'keywords': ['a,b', 'primary', 'x , y,z', ''], 'options': ['useprefix=true', 'skipbib', 'maxnames=1,uniquelist=false', 'nosuch=1', 'skiplab=true,labelalpha=false', 'dataonly=true', 'uniquename=false', 'useauthor=false', 'sortingnamekeytemplatename=x'],
    'publisher': ['Pub', 'One and Two', 'One and others', ''], 'location': ['Here and There', 'Z\\"urich'], 'journaltitle': ['Journal of X', 'J. Y'], 'journal': ['Old Journal'], 'booktitle': ['Book of Books'], 'note': ['A note.', 'x' * 90 + ' ' + 'word ' * 30],
    'doi': ['10.1000/x_y%z', 'https://doi.org/10.1/2'], 'url': ['http://example.com/a b?c=ü&d=%20', 'http://ex.am/~x'], 'isbn': ['978-3-16-148410-0', '3-16-148410-X', '123'], 'issn': ['0378-5955', '1'], 'language': ['german', 'english and french'], 'langid': ['german', 'english'],
    'shorthand': ['SH', 'sh2'], 'sortkey': ['aaa', 'zzz'], 'presort': ['a', 'zz'], 'sortname': ['Aaa, B.'], 'sorttitle': ['Aaa'], 'sortyear': ['1', '9999'], 'label': ['Lab'], 'usera': ['k1,k2', 'text'], 'related': ['k1', 'k2,k3', 'nosuch'], 'relatedtype': ['reprintof', 'multivolume'],
    'relatedoptions': ['dataonly', 'usenames=x'], 'xdata': ['xd1', 'nosuch'], 'crossref': ['k0', 'k1', 'nosuch'], 'xref': ['k2'], 'ids': ['alias1', 'alias2, k3'], 'gender': ['sf', 'pm'], 'eprint': ['1234.5678'], 'eprinttype': ['arxiv'], 'entryset': ['k1,k2', 'k3'], 'author+an': ['1=x;2=y', '1:family=z'], 'title+an:default': ['="q"'],
    'origdate': ['1950', '1950/1951'], 'urldate': ['2020-01-02'], 'eventdate': ['2001-05-06/2001-05-08'], 'number': ['7', '7/8'], 'edition': ['2', 'second'], 'series': ['S'], 'pagetotal': ['300'], 'type': ['phdthesis', 'Report'], 'institution': ['Inst'], 'school': ['Uni'], 'address': ['Town'],
}


WRONG = {'nonsense', '2001-13', '2004-02-30', '1723%', '17uu', '2002/', '/2002', '-0044', '0000', 'Y-17000', '2001-21'}


def entry(r, i, count, good=False):
    fields = []
    for name in ('author', 'editor', 'translator', 'bookauthor', 'editora'):
        if r.random() < (.85 if name == 'author' else .15):
            fields.append((name, ' and '.join(r.choice(NAMES) for _ in range(r.choice([1, 1, 2, 2, 3, 4, 6])))))
    for name, values in VALUES.items():
        if r.random() < (.8 if name in ('title', 'date') else .12):
            fields.append((name, r.choice([v for v in values if not good or v not in WRONG])))
    r.shuffle(fields)
    out = ['@%s{k%d' % (r.choice([*TYPES[:12], 'phdthesis', 'xdata', 'BOOK', 'www']), i if r.random() < .97 else r.randrange(count))]
    for name, value in fields:
        out.append('  %s = %s' % (name, value if value in ('jan', '13') or value.startswith('dec #') else ('"%s"' % value if '"' not in value and r.random() < .1 else '{%s}' % value)))
    return ',\n'.join(out) + r.choice(['\n}\n', ',\n}\n'])


def data(r, good=False):
    """some entries, on request without wrong dates"""
    out = ['@string{pub = "A Publisher"}\n', '@xdata{xd1, publisher = {XPub}, location = {XTown}}\n', '@preamble{"\\newcommand{\\x}{y}"}\n'] if r.random() < .5 else []
    count = r.randint(2, 14)
    return '\n'.join(out + [entry(r, i, count, good) for i in range(count)])


def damaged(r, text):
    """data with something wrong in its syntax"""
    for _ in range(r.randint(1, 3)):
        at = r.randrange(len(text))
        what = r.randrange(5)
        if what == 0:
            text = text[:at] + text[at + r.randint(1, 3):]
        elif what == 1:
            text = text[:at] + r.choice(['{', '}', '"', ',', '=', '@', '#', '%', '(', ')', '\\', ' ', '\n', '@book{', '@comment{', 'é']) + text[at:]
        elif what == 2:
            places = [m.start() for m in re.finditer(r'[{},="@]', text)] or [0]
            at = r.choice(places)
            text = text[:at] + text[at + 1:]
        elif what == 3:
            text = text[:at]
        else:
            places = [m.start() for m in re.finditer(r'\n', text)] or [0]
            at = r.choice(places)
            text = text[:at] + r.choice(['}', '\n}', ',,', ' junk', '"', '\n@', '\n@foo', '\n@book', '\n@book{', '\n@book{x', '\n@string{a}', '\n@string{a=}', '\n@comment x']) + text[at:]
        text = text or 'x'
    return text


ENTRYLESS = {
    'nothing': '', 'blank': '\n\n', 'words': 'just words', 'comment': '@comment{x}', 'string': '@string{a = "b"}', 'preamble': '@preamble{"x"}', 'at': '@', 'open': '@book{', 'key': '@book{k1', 'comma': '@book{k1,', 'field': '@book{k1, title', 'equals': '@book{k1, title =', 'value': '@book{k1, title = {x', 'quote': '@book{k1, title = "x}',
    'nokey': '@book{title = {x}}', 'emptykey': '@book{, title = {x}}', 'round': '@book(k1, title = {x})', 'mixed': '@book(k1, title = {x}}', 'macro': '@book{k1, title = nosuch}', 'join': '@string{a="x"}@book{k1, title = a # " y" # {z} # 12}', 'number': '@book{k1, title = 2001}', 'two': '@book{k1, title={x}, title={y}}',
    'twokeys': '@book{k1, title={x}}\n@book{k1, title={y}}', 'casekeys': '@book{k1, title={x}}\n@book{K1, title={y}}', 'junk': 'junk @book{k1, title={x}} more junk', 'percent': '% @book{k0, title={y}}\n@book{k1, title={x}}', 'nocomma': '@book{k1, title={x} year=2001}', 'commas': '@book{k1, title={x},,}', 'spaces': '@ book { k1 , title = { x  y } }',
    'odd key': "@book{k1:a/b.c+d*e'f, title={x}}", 'key space': '@book{k 1, title={x}}', 'unicode key': '@book{kü, title={x}}', 'bom': '\ufeff@book{k1, title={x}}', 'crlf': '@book{k1,\r\n title={x\r\n y},\r\n}\r\n', 'cr': '@book{k1,\r title={x}\r}', 'tab': '@book{k1,\ttitle={x\ty}}', 'nested': '@book{k1, title={a {b {c} d} e}}',
    'close': '@book{k1, title={a} b}}', 'quotes': '@book{k1, title="a {"}b{"} c"}', 'field digits': '@book{k1, 2x={a}, x-y={b}, x:y={c}, x.y={d}}', 'control': '@book{k1, title={a\x01b\x7f}}', 'long': '@book{k1, title={%s}}' % ('long ' * 3000), 'type only': '@book', 'numbers': '@book{123, title={x}}',
}


def config(inner):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<config>%s</config>\n' % inner).encode()


def made(Case, suite, seed=''):
    """all cases; `suite` gives the files of biber's own test suite; another `seed` gives other random files"""
    examples = lambda name: re.sub(rb'(?s)<bcf:sourcemap>.*?</bcf:sourcemap>', b'', suite[name + '.bcf'])
    settings = {**{'%s %s' % (f, v): '<%s>%s</%s>' % (f, v, f) for f in FLAGS for v in '10'}, **{n: '<%s>%s</%s>' % (n, escape(v), n) for n, v in TEXTS.items()}, **LISTS}
    for name, inner in settings.items():
        files = {'biber.conf': config(inner), 'sub/x': b''}
        yield Case('made option %s: names' % name, ['names'], files=files, suite=True)
        yield Case('made option %s: tool' % name, ['--tool', 'annotations.bib'], files=files, suite=True)
        yield Case('made option %s: examples' % name, ['sort-complex'], files=files, suite=True)

    for i in range(150):
        r = random.Random('map %d%s' % (i, seed))
        files = {'biber.conf': config(sourcemap(r)), 'data.bib': data(r).encode()}
        yield Case('made map %d' % i, ['--tool', 'data.bib'], files=files)
        if i % 3 == 0:
            yield Case('made map %d: maps' % i, ['maps'], files=files, suite=True)

    def path(r, name):
        # fields of BibLaTeXML as XPath
        if name in ('author', 'editor', 'translator'):
            return r.choice([name, './bltx:names[@type=\'%s\']' % name, './bltx:names[@type=\'%s\']/bltx:name[1]/bltx:namepart[@type=\'family\']' % name])
        return r.choice([name, './bltx:' + name, './bltx:' + name])

    for i in range(80):
        r = random.Random('xmap %d%s' % (i, seed))
        inner = re.sub(r'(map_field_(?:source|target|set|notsource)|map_notfield)="(\w+)"', lambda m: '%s="%s"' % (m[1], path(r, m[2].lower())), sourcemap(r).replace('datatype="bibtex"', 'datatype="biblatexml"').replace('data.bib', 'biblatexml.bltxml'))
        first = Case('', ['--tool', '--output-format=biblatexml', 'data.bib'], files={'data.bib': data(r, True).encode()})
        yield Case('made xmap %d' % i, ['--tool', '--input-format=biblatexml', 'data_bibertool.bltxml'], files={'biber.conf': config(inner)}, first=first)
        yield Case('made xmap %d suite' % i, ['--tool', '--input-format=biblatexml', 'biblatexml.bltxml'], files={'biber.conf': config(inner)}, suite=True)

    for name in ('nosort', 'noinit', 'nolabel', 'nolabelwidthcount', 'nonamestring'):
        for pattern in ('(a', '[a', 'a)', '*a', 'a b', 'A # c', '^.', '.$', '(?i)A', '(?x) a  # c', '\\p{Nosuch}', '', 'a|b', '\\s+', '(.)\\1', '(?<=a)b', '\\d', '.'):
            inner = '<%s><option name="author" value="%s"/><option name="title" value="%s"/><option value="%s"/></%s>' % (name, *[escape(pattern, {'"': '&quot;'})] * 3, name)
            for doc in ('labelalpha', 'sort-names'):
                yield Case('made pattern %s %s: %s' % (name, pattern, doc), [doc], files={'biber.conf': config(inner)}, suite=True)
            yield Case('made pattern %s %s: tool' % (name, pattern), ['--tool', 'names.bib'], files={'biber.conf': config(inner)}, suite=True)

    for i in range(150):
        r = random.Random('template %d%s' % (i, seed))
        name = r.choice('labelalpha labelalphaname names sort-complex uniqueness1 uniqueness2 uniqueness4 uniqueness-nameparts crossrefs related sets-x xdata options truncation general extradate sort-order translit'.split())
        name = 'general' if name + '.bcf' not in suite else name
        inner = ''.join(what for what in (sorting(r, r.choice(['nty', 'nyt', 'anyt', 'global'])), labelalpha(r), namekey(r, 'global'), inheritance(r), nameparts(r, 'labelalphanametemplate', 'global', alphapart),
                                          nameparts(r, 'uniquenametemplate', 'global', lambda r, p: r.choice([' base="1"', '', ' disambiguation="%s"' % r.choice(['none', 'init', 'full', 'initorfull']), ' use="1" base="1"'])),
                                          nameparts(r, 'namehashtemplate', 'global', lambda r, p: ' hashscope="%s"' % r.choice(['full', 'init']))) if r.random() < .5)
        yield Case('made template %d %s' % (i, name), [name], files={'biber.conf': config(inner)}, suite=True)
        yield Case('made template %d tool' % i, ['--tool', '--output-resolve', 'data.bib'], files={'biber.conf': config(re.sub('sortingtemplate name="[a-z]*"', 'sortingtemplate name="tool"', inner)), 'data.bib': data(r).encode()})

    for i in range(200):
        r = random.Random('data %d%s' % (i, seed))
        text = data(r)
        control = suite[r.choice('names labelalpha uniqueness1 crossrefs related options extradate sort-names'.split()) + '.bcf']
        control = re.sub(rb'(?s)(<bcf:bibdata section="0">).*?(</bcf:bibdata>)', rb'\1<bcf:datasource type="file" datatype="bibtex" glob="false">data.bib</bcf:datasource>\2', control)
        control = re.sub(rb'(?s)(<bcf:section number="0">).*?(</bcf:section>)', lambda m: m[1] + b''.join(b'<bcf:citekey order="%d" intorder="1">k%d</bcf:citekey>' % (k + 1, k) for k in range(12)) + m[2], control)
        yield Case('made data %d' % i, ['doc'], files={'doc.bcf': control, 'data.bib': text.encode()})
        yield Case('made data %d tool' % i, ['--tool', *r.choice([[], ['--validate-datamodel'], ['--output-resolve'], ['--output-align', '--output-fieldcase=lower'], ['--output-format=biblatexml']]), 'data.bib'], files={'data.bib': text.encode()})
        yield Case('made data %d damaged' % i, ['--tool', 'data.bib'], files={'data.bib': damaged(r, text).encode()})
    for i in range(120):
        r = random.Random('bltxml %d%s' % (i, seed))
        first = Case('', ['--tool', '--output-format=biblatexml', 'data.bib'], files={'data.bib': data(r, True).encode()})
        yield Case('made bltxml %d tool' % i, ['--tool', '--input-format=biblatexml', *r.choice([[], ['--output-format=biblatexml'], ['--output-resolve'], ['--output-field-order=title,names']]), 'data_bibertool.bltxml'], first=first)
        control = suite[r.choice('names labelalpha uniqueness1 crossrefs related options extradate sort-names'.split()) + '.bcf']
        control = re.sub(rb'(?s)(<bcf:bibdata section="0">).*?(</bcf:bibdata>)', rb'\1<bcf:datasource type="file" datatype="biblatexml" glob="false">data_bibertool.bltxml</bcf:datasource>\2', control)
        control = re.sub(rb'(?s)(<bcf:section number="0">).*?(</bcf:section>)', lambda m: m[1] + b''.join(b'<bcf:citekey order="%d" intorder="1">k%d</bcf:citekey>' % (k + 1, k) for k in range(12)) + m[2], control)
        yield Case('made bltxml %d' % i, ['doc'], files={'doc.bcf': control}, first=first)

    # initials after each dash, and with each diacritic before a letter
    marks = {prop: [chr(c) for c in range(0x80, 0x11000) if unicodedata.category(chr(c)) in kinds] for prop, kinds in (('dashes', ('Pd', 'Sm', 'Pc')), ('diacritics', ('Mn', 'Lm', 'Sk')))}
    for name, chars in marks.items():
        text = ''.join('@book{k%d, author={Doe, Jane%sBess and Roe, %sAnn}, title={x}}\n' % (i, c, c) for i, c in enumerate(chars))
        control = re.sub(rb'(?s)(<bcf:bibdata section="0">).*?(</bcf:bibdata>)', rb'\1<bcf:datasource type="file" datatype="bibtex" glob="false">data.bib</bcf:datasource>\2', suite['names.bcf'])
        control = re.sub(rb'(?s)(<bcf:section number="0">).*?(</bcf:section>)', lambda m: m[1] + b''.join(b'<bcf:citekey order="%d" intorder="1">k%d</bcf:citekey>' % (k + 1, k) for k in range(len(chars))) + m[2], control)
        yield Case('made names %s' % name, ['doc'], files={'doc.bcf': control, 'data.bib': text.encode()})

    for name, text in ENTRYLESS.items():
        yield Case('made syntax %s: tool' % name, ['--tool', 'data.bib'], files={'data.bib': text.encode()})
        control = re.sub(rb'<bcf:datasource[^>]*>[^<]*<', b'<bcf:datasource type="file" datatype="bibtex" glob="false">data.bib<', suite['general.bcf'])
        yield Case('made syntax %s' % name, ['doc'], files={'doc.bcf': control, 'data.bib': text.encode()})

    # page ranges with dashes, blanks and braces in odd places
    for i in range(6):
        r = random.Random('ranges%s %d' % (seed, i))
        some = [''.join(r.choice(['1', '0', 'A', 'x.4', ' ', ' ', '  ', '-', '-', '--', '\u2013', '\u2014', '~', '{', '}', ',', ';', 'LP'][:18 if i % 2 else 13]) for _ in range(r.randrange(1, 9))) for _ in range(150)]
        some = [x for x in some if x.count('{') == x.count('}') and not re.search(r'^[^{]*}', x)]
        text = ''.join('@article{k%d, author={A}, title={x}, pages={%s}}\n' % (j, x) for j, x in enumerate(some))
        control = re.sub(rb'<bcf:datasource[^>]*>[^<]*<', b'<bcf:datasource type="file" datatype="bibtex" glob="false">data.bib<', suite['general.bcf'])
        control = re.sub(rb'(?s)(<bcf:section number="0">).*?(</bcf:section>)', rb'\1<bcf:citekey order="1" intorder="1">*</bcf:citekey>\2', control)
        yield Case('made ranges %d' % i, ['doc'], files={'doc.bcf': control, 'data.bib': text.encode()})

    # properties of characters: by script a character may be of several, by category of one
    marks = ''.join(map(chr, [*range(0x300, 0x36f, 3), 0x2bc, 0x485, 0x64b, 0x660, 0x951, 0x964, 0x1cd0, 0x1df8, 0x202f, 0x3001, 0x3030, 0x30fc, 0xa66f, 0x10100]))
    names = 'Latin Latn Greek Cyrillic Cyrl Armenian Hebrew Arabic Syriac Devanagari Bengali Thai Georgian Hangul Ethiopic Mongolian Hiragana Katakana Han Hani Bopomofo Common Inherited Zinh Qaai Glagolitic Coptic Qaac Gothic Old_Italic Nko'.split()
    words = 'a\u00e9 \u03b1\u03ac \u0431\u0439 \u0561 \u05d0 \u0628 \u0710 \u0915 \u0995 \u0e01 \u10d0 \uac00 \u1200 \u1820 \u3042 \u30a2 \u4e00 \u3105 1.- \u2c00 \u2c80 \U00010330 \U00010300 \u07ca ' + ' '.join('x' + c for c in marks)
    for i, form in enumerate(('\\p{%s}', '\\p{sc=%s}', '\\p{Script_Extensions=%s}', '\\P{Is_%s}')):
        steps = ''.join('<map map_overwrite="1"><map_step map_field_source="entrykey" map_match="^k%d$" map_final="1"/><map_step map_field_source="note" map_match="%s" map_replace="_"/></map>' % (j, form % n) for j, n in enumerate(names))
        yield Case('made properties %d' % i, ['doc'], files={'doc.bcf': control, 'biber.conf': config('<sourcemap><maps datatype="bibtex">%s</maps></sourcemap>' % steps), 'data.bib': ''.join('@book{k%d, author={A}, title={x}, note={%s}}\n' % (j, words) for j in range(len(names))).encode()})

    # sections that share files, of which some have nothing new for one of them
    for i in range(40):
        r = random.Random('sections%s %d' % (seed, i))
        names, control = ['a', 'b', 'c'], suite['general.bcf']
        files = {n + '.bib': ''.join('@book{%s, title={%s}, year={2001}}\n' % (k, n + k) for k in r.sample('uvwxyz', r.randrange(1, 3))) for n in names}
        body = b''
        for k in range(3):
            body += b'<bcf:bibdata section="%d">' % k + b''.join(b'<bcf:datasource type="file" datatype="bibtex" glob="false">%s.bib</bcf:datasource>' % n.encode() for n in r.sample(names, r.randrange(1, 4))) + b'</bcf:bibdata>'
        for k in range(3):
            keys = ['*'] if not r.randrange(4) else r.sample('uvwxyz', r.randrange(1, 6))
            body += b'<bcf:section number="%d">' % k + b''.join(b'<bcf:citekey order="%d" intorder="1">%s</bcf:citekey>' % (j + 1, x.encode()) for j, x in enumerate(keys)) + b'</bcf:section>'
        control = re.sub(rb'(?s)<bcf:bibdata .*?</bcf:section>', lambda m: body, control, count=1)
        control = re.sub(rb'(?s)<bcf:datalist [^>]*/>', lambda m: b''.join(m[0].replace(b'section="0"', b'section="%d"' % k) for k in range(3)), control)
        yield Case('made sections %d' % i, ['doc'], files={'doc.bcf': control, **{n: x.encode() for n, x in files.items()}})

    # source files by patterns
    globbed = lambda pattern: {'doc.bcf': re.sub(rb'<bcf:datasource[^>]*>[^<]*<', b'<bcf:datasource type="file" datatype="bibtex" glob="true">' + pattern + b'<', suite['general.bcf']), **{n + '.bib': b'@book{%s, title={%s}, year={2001}}\n' % (n[-1:].encode(), n.encode()) for n in ('a', 'b', 'sub/c', 'sub/d', 'x y/e')}}
    for pattern in (b'*.bib', b'[ab].bib', b'{a,b}.bib', b'sub/*.bib', b'*/*.bib', b'?.bib', b'nosuch*.bib', b'a.bib', b'x y/*.bib', b'"x y/"*.bib', b'a.bib b.bib', b'[!a].bib', b'{b,a}.bib', b'~/a.bib'):
        yield Case('made glob ' + pattern.decode(), ['doc'], files=globbed(pattern))
        yield Case('made glob %s without' % pattern.decode(), ['doc'], files={**globbed(pattern), 'doc.bcf': globbed(pattern)['doc.bcf'].replace(b'glob="true"', b'glob="false"')})

    for args in ('level=9', 'variable=foo', 'variable=shifted', 'variable=shift-trimmed', 'variable=blanked', 'normalization=XX', 'normalization=NFKD', 'normalization=undef', 'UCA_Version=20', 'UCA_Version=7', 'identical=1', 'highestFFFF=1', 'minimalFFFE=1', 'hangul_terminator=16', 'locale=sv', 'entry=x', 'katakana_before_hiragana=1',
                 'upper_before_lower=0', 'ignoreName=a', 'ignoreChar=b', 'undefName=c', 'alternate=shifted', 'backwards=1', 'overrideHangul=0', 'level=2,upper_before_lower=1', 'level=x'):
        yield Case('made collate %s' % args, ['--collate-options=' + args.replace(',', ';'), 'sort-names'], suite=True)
        yield Case('made collate %s: several' % args, ['-c', args, 'sort-uc'], suite=True)
