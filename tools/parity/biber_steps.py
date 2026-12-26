"""Cases for biber.py from the steps of biber's own test suite: its tests change options and prepare a document anew several times; here each
such step is a control file with these options, and the entries that the tests expect are looked for in the .bbl."""

import ast, os, re

TOKEN = re.compile(r'''\s+|q/[^/]*/|\#[^\n]*|=>|[\[\]{},]|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[\w.+-]+''')


def value(text):
    """a constant of Perl, or None if there is more to it"""
    out, at = [], 0
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            return None
        t, at = m[0], m.end()
        if t[0].isspace() or t[0] == '#':
            continue
        if t[:2] == 'q/':
            out.append(repr(t[2:-1]))
            continue
        out.append(':' if t == '=>' else 'None' if t == 'undef' else t if t[0] in '[]{},' or t[0] in '\'"' else repr(t))
    try:
        return ast.literal_eval('(%s,)' % ' '.join(out))
    except (SyntaxError, ValueError):
        return None


def escape(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def element(name, v, order=None):
    """what the original keeps of an XML element, as this element"""
    v = v if isinstance(v, dict) else {'content': v}
    plain = {k: x for k, x in v.items() if k != 'content' and not isinstance(x, (list, dict))}
    if order:
        plain.setdefault('order', order)
    inside = ''.join(element(k, x) for k, xs in v.items() if isinstance(xs, list) for x in xs)
    return '<bcf:%s%s>%s%s</bcf:%s>' % (name, ''.join(' %s="%s"' % (k, escape(x)) for k, x in plain.items()), escape(v.get('content', '')), inside, name)


def conf_element(name, v):
    return '<%s%s>%s</%s>' % (name, ''.join(' %s="%s"' % (k, escape(x)) for k, x in v.items() if not isinstance(x, list)), ''.join(conf_element(k, x) for k, xs in v.items() if isinstance(xs, list) for x in xs), name)


def with_option(control, name, v, scope):
    """the control file with another value for an option of biblatex, for all entries or one type; None if it can't be said there"""
    kind = scope or 'global'
    if name == 'labelalphatemplate':
        e = element(name, {**v, 'type': kind})
        there = re.compile(r'<bcf:labelalphatemplate type="%s">.*?</bcf:labelalphatemplate>' % kind, re.S)
        return there.sub(lambda m: e, control, count=1) if there.search(control) else control.replace('<bcf:labelalphatemplate ', e + '\n  <bcf:labelalphatemplate ', 1)
    if name == 'extradatespec':
        e = '<bcf:extradatespec>%s</bcf:extradatespec>' % ''.join('<bcf:scope>%s</bcf:scope>' % ''.join(element('field', f, i + 1) for i, f in enumerate(s)) for s in v)
        return re.sub(r'<bcf:extradatespec>.*?</bcf:extradatespec>', lambda m: e, control, count=1, flags=re.S)
    if isinstance(v, dict) or v is None:
        return None
    many = isinstance(v, list)
    e = '<bcf:option type="%svalued"><bcf:key>%s</bcf:key>%s</bcf:option>' % ('multi' if many else 'single', name, ''.join(element('value', x, i + 1) for i, x in enumerate(v)) if many else element('value', v))
    head = '<bcf:options component="biblatex" type="%s">' % kind
    if head not in control:
        end = control.index('<!-- BIBLATEX OPTION SCOPE -->')
        return control[:end] + head + e + '</bcf:options>\n  ' + control[end:]
    a = control.index(head) + len(head)
    b = control.index('</bcf:options>', a)
    rest = re.sub(r'\s*<bcf:option type="\w+">\s*<bcf:key>%s</bcf:key>.*?</bcf:option>' % name, '', control[a:b], flags=re.S)
    return control[:a] + rest + e + control[b:]


def with_names(control, v):
    """the control file with another template for the parts of names, that for sorting or that for labels"""
    if isinstance(v, dict):
        parts = ''.join('<bcf:keypart order="%d">%s</bcf:keypart>' % (i + 1, ''.join('<bcf:part%s order="%d">%s</bcf:part>' % (''.join(' %s="%s"' % (k, x) for k, x in p.items() if k != 'value'), j + 1, escape(p['value']))
                        for j, p in enumerate(ps))) for i, ps in enumerate(v['template']))
        return re.sub(r'(<bcf:sortingnamekeytemplate name="global"[^>]*>).*?(</bcf:sortingnamekeytemplate>)', lambda m: m[1] + parts + m[2], control, count=1, flags=re.S)
    parts = ''.join('<bcf:namepart order="%d"%s>%s</bcf:namepart>' % (i + 1, ''.join(' %s="%s"' % (k, x) for k, x in p.items() if k != 'namepart' and x is not None), p['namepart']) for i, p in enumerate(v))
    return re.sub(r'(<bcf:labelalphanametemplate name="global"[^>]*>).*?(</bcf:labelalphanametemplate>)', lambda m: m[1] + parts + m[2], control, count=1, flags=re.S)


def with_sorting(control, name):
    """the control file with another sorting template for the first list"""
    a = control.index('<bcf:datalist')
    return control[:a] + re.sub(r'sortingtemplatename="[^"]*"', 'sortingtemplatename="%s"' % name, control[a:], count=1)


def with_template(control, v):
    """the control file with a sorting template of its own for the first list"""
    sorts = ''
    for i, items in enumerate(v['spec'] if isinstance(v, dict) else v):
        about = items[0]
        inside = ''.join('<bcf:sortitem order="%d"%s>%s</bcf:sortitem>' % (j + 1, ''.join(' %s="%s"' % (a, escape(x)) for a, x in (what or {}).items()), k)
                         for j, (k, what) in enumerate((k, w) for item in items[1:] for k, w in item.items()))
        sorts += '<bcf:sort order="%d"%s>%s</bcf:sort>' % (i + 1, ''.join(' %s="%s"' % (a, escape(x)) for a, x in about.items() if x is not None), inside)
    a = control.index('<bcf:sortingtemplate ')
    return with_sorting(control[:a] + '<bcf:sortingtemplate name="own">%s</bcf:sortingtemplate>\n  ' % sorts + control[a:], 'own')


STEP = re.compile(r'''^\s*(?:\$\w+->parse_ctrlfile\(['"](?P<control>[\w-]+)(?:\.bcf)?['"]\)
    |Biber::Config->setoption\('(?P<option>\w+)',(?P<to>.*?)\);[^\n]*$
    |Biber::Config->setblxoption\(undef,\s*'(?P<blx>\w+)',(?P<be>.*?)\);[^\n]*$
    |change_ds_encoding\('(?P<source>[\w.]+)',\s*'(?P<encoding>[\w-]+)'\)
    |\$main->set_sortingtemplatename\('(?P<sorting>\w+)'\)
    |\$main->set_sortingtemplate\(\$S\)(?P<own>)
    |\$S\s*=(?P<template>.*?);\n
    |\$(?:SNK|lant)->\{global\}\s*=(?P<names>.*?);\n
    |(?:my\s*\([^)]*\)\s*=\s*capture\s*\{\s*)?(?P<prepare>\$\w+->prepare)\b)''', re.M | re.S | re.X)


def steps(text, controls):
    """the name of the control file, its text, the options of the command line and the user's configuration, if any"""
    options, control, name, conf, template = {}, None, None, {}, None
    for m in STEP.finditer(text):
        if m['control']:
            name = m['control']
            control = controls.get(name + '.bcf', b'').decode('utf-8') or None
        elif m['option']:
            v = value(m['to'])
            if m['option'] in ('sortcase', 'sortupper') and v:
                v = ('true' if v[0] in (1, '1', 'true') else 'false',)
            if m['option'] == 'sourcemap' and v:
                conf[m['option']] = '<sourcemap>%s</sourcemap>' % ''.join(conf_element('maps', x) for x in v[0] or [])
            elif v and not isinstance(v[0], (list, dict)) and v[0] is not None:
                options[m['option']] = str(v[0])
            elif v and isinstance(v[0], list) and v[0] and 'value' in v[0][0]:
                conf[m['option']] = '<%s>%s</%s>' % (m['option'], ''.join('<option%s/>' % ''.join(' %s="%s"' % (k, escape(x)) for k, x in o.items()) for o in v[0]), m['option'])
        elif m['blx'] and control:
            v = value(m['be'])
            if v:
                control = with_option(control, m['blx'], v[0], v[2] if len(v) > 2 else None) or control
        elif m['template'] is not None:
            template = value(m['template'])
        elif m['names'] is not None and control:
            v = value(m['names'])
            control = with_names(control, v[0]) if v else control
        elif m['sorting'] and control:
            control = with_sorting(control, m['sorting'])
        elif m['own'] is not None and control and template:
            control = with_template(control, template[0])
        elif m['source'] and control:
            control = re.sub(r'(<bcf:datasource )([^>]*>%s<)' % re.escape(m['source']), r'\1encoding="%s" \2' % m['encoding'], control)
        elif m['prepare'] and control:
            yield name, control, dict(options), '<config>%s</config>' % ''.join(conf.values()) if conf else None


ENTRY = re.compile(r'[ \t]*\\{1,2}entry\{[^\n]*\n.*?^ *\\{1,2}endentry\b', re.M | re.S)


def expected(text):
    """the entries that a test expects"""
    return [m[0].replace('\\\\', '\\') for m in ENTRY.finditer(text)]
