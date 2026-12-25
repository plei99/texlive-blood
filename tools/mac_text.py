#!/usr/bin/env python3
"""Makes lib/fontview/mactext.blood: the upper halves of the Macintosh character sets and the names of languages, from FontForge's tables."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'vendor/texlive-20260301-source/texk/web2c/luatexdir/luafontloader/fontforge/fontforge'
MAC = (SOURCE / 'macenc.c').read_text(encoding='latin-1')
NAMES = (SOURCE / 'python.c').read_text(encoding='utf-8')
LOCALES = (SOURCE / 'parsettf.c').read_text(encoding='latin-1')


def body(text, name):
    found = re.search(r'\b' + re.escape(name) + r'\s*\[[^\]]*\]\s*=\s*\{(.*?)\};', text, re.S)
    return re.sub(r'/\*.*?\*/', '', found.group(1), flags=re.S)


def shown(code):
    if code == 0 or code < 32 or 0x7f <= code < 0xa0 or 0xe000 <= code < 0xf900 or 0x2000 <= code < 0x2010 or 0x2028 <= code < 0x2030 \
            or code in (0x22, 0x24, 0x5c, 0xa0, 0xad) or 0x300 <= code < 0x370 or 0x590 <= code < 0x700:
        return '\\u{%x}' % code
    return chr(code)


def main():
    # stated by name in the table of scripts
    scripts = [s.strip() for s in body(MAC, 'macencodings').split(',') if s.strip()]
    tables = {}
    for name in re.findall(r'unichar_t (\w+)\[256\]', MAC):
        codes = [int(c, 0) for c in body(MAC, name).replace('\n', ' ').split(',') if c.strip()]
        codes += [0] * (256 - len(codes))
        if codes[:128] != list(range(128)): print(name, [(i, hex(c)) for i, c in enumerate(codes[:128]) if i != c])
        tables[name] = codes[128:]
    out = ['/// Macintosh character sets above 127 and names of languages, made by tools/mac_text.py.', 'namespace fontview', '']
    order = list(tables)
    out.append('/// ' + ', '.join(f'{i} {n}' for i, n in enumerate(order)) + '.')
    out.append('const MAC_SETS: [str; %d] = [' % len(order))
    for name in order:
        out.append('    "' + ''.join(shown(c) for c in tables[name]) + '",')
    out.append(']')
    out.append('')
    out.append('/// The set of each script, or 255.')
    out.append('const MAC_SCRIPTS: [u8; %d] = [%s]' % (len(scripts), ', '.join('255' if s == 'NULL' else str(order.index(s)) for s in scripts)))
    langs = [int(c, 0) for c in body(MAC, '_WinLangFromMac').split(',') if c.strip()]
    out.append('')
    out.append('/// The language number of Windows for each of the Macintosh.')
    out.append('const WINDOWS_LANGUAGES: [u16; %d] = [%s]' % (len(langs), ', '.join(hex(v) for v in langs)))
    names = re.findall(r'\{ "([^"]*)", (0x[0-9a-fA-F]+)\}', body(NAMES, 'sfnt_name_mslangs'))
    out.append('')
    out.append('/// Languages of Windows: a number in hexadecimal and a name.')
    out.append('const LANGUAGE_NAMES: str = "' + '\n'.join(f'{int(code, 16):x} {name}' for name, code in names) + '"')
    locales = re.findall(r'\{ "([^"]*)", (0x[0-9a-fA-F]+) \}', body(LOCALES, 'ms_2_locals'))
    out.append('')
    out.append('/// Language numbers for the names of locales.')
    out.append('const LOCALE_NUMBERS: str = "' + ' '.join(f'{name} {int(code, 16):x}' for name, code in locales) + '"')
    (ROOT / 'lib/fontview/mactext.blood').write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(len(order), 'sets', len(scripts), 'scripts', len(langs), 'languages', len(names), 'names', len(locales), 'locales')


main()
