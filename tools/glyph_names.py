#!/usr/bin/env python3
"""Writes lib/fontload/names.blood from the lists of glyph names in LuaTeX's copy of FontForge.

A name that several lists have means what the last of them says. Characters for private use are left out, as FontForge
does not recognize them.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'vendor/texlive-20260301-source/texk/web2c/luatexdir/luafontloader/fontforge/fontforge/namelist.c'


def main():
    text = re.sub(r'/\*.*?\*/', '', SOURCE.read_text(encoding='latin-1'), flags=re.S)
    arrays = dict(re.findall(r'static const char \*+(\w+)\[\] = \{(.*?)\};', text, re.S))

    def items(name):
        return [x.strip() for x in arrays[name].split(',') if x.strip()]

    codes = {}
    others = text[text.rindex('psaltnames[5488]'):]
    for name, code in re.findall(r'\{\s*"([^"]+)"\s*,\s*(0x[0-9a-fA-F]+|\d+)\s*,', others):
        codes[name] = int(code, 0)
    for which in ('agl', 'agl_sans', 'adobepua', 'greeksc', 'tex', 'ams'):
        for high, page in enumerate(items(f'{which}_p0')):
            if page in arrays:
                for low, name in enumerate(items(page)):
                    if name.startswith('"'):
                        codes[name.strip('"')] = high << 8 | low
    # what FontForge calls the glyph of a character
    chosen = {}
    for which in ('agl_sans', 'agl'):
        for high, page in enumerate(items(f'{which}_p0')):
            if page in arrays:
                for low, name in enumerate(items(page)):
                    if name.startswith('"'):
                        chosen[high << 8 | low] = name.strip('"')
    names = {}
    for name, code in codes.items():
        if not 0xE000 <= code <= 0xF8FF:
            names.setdefault(code, []).append(name)
    for code, name in chosen.items():
        assert not 0xE000 <= code <= 0xF8FF, name
        assert codes.get(name) == code, (name, code, codes.get(name))
    words = []
    last = -1
    for code in sorted(names):
        words.append('+' if code and code == last + 1 else str(code))
        first = chosen.get(code)
        words.append(first or '=')
        words += sorted(n for n in names[code] if n != first)
        last = code
    lines = ['']
    for w in words:
        if len(lines[-1]) + len(w) > 150:
            lines.append('')
        lines[-1] += (' ' if lines[-1] else '') + w
    body = '\n'.join(lines)
    (ROOT / 'lib/fontload/names.blood').write_text(f'''/// The characters that glyph names stand for. Written by tools/glyph_names.py.
namespace fontload

/// Each number is the code of a character whose names follow it; a plus sign is the number after the last one.
/// The first is the name FontForge gives to a glyph of the character; an equals sign tells that it has none.
const NAMES: str = "{body}"
''')


if __name__ == '__main__':
    main()
