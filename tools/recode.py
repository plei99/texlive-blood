#!/usr/bin/env python3
"""Generates lib/recode/tables.blood from vendor/biber/lib/Biber/LaTeX/recode_data.xml.

usage: tools/recode.py

Produces compact read-only constant tables for both decode (first-byte indexed,
sorted by descending key length) and encode (sorted packed codepoint keys with
precomputed LaTeX replacement strings). Zero regex engine at runtime.
"""
import os, unicodedata, xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XML_PATH = os.path.join(ROOT, 'vendor/biber/lib/Biber/LaTeX/recode_data.xml')
OUT_PATH = os.path.join(ROOT, 'lib/recode/tables.blood')

TYPES = [
    'letters', 'diacritics', 'punctuation', 'symbols',
    'negatedsymbols', 'superscripts', 'cmdsuperscripts', 'dings', 'greek',
]


def nfd(s: str) -> str:
    return unicodedata.normalize('NFD', s or '')


def esc_blood_str(s: str) -> str:
    out = []
    for ch in s:
        cp = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '$':
            out.append('$$')
        elif 0x20 <= cp <= 0x7E:
            out.append(ch)
        else:
            out.append(f'\\u{{{cp:X}}}')
    return '"' + ''.join(out) + '"'


def load_maps(root, set_name):
    dec_excl = {nfd(c.text) for c in root.findall('decode_exclude/char')}
    enc_excl = {nfd(c.text) for c in root.findall('encode_exclude/char')}

    dec = {}
    enc = {}
    raw_set = set()

    for typ in TYPES:
        dmap = {}
        emap = {}
        found_d = False
        found_e = False
        for m in root.findall(f"maps[@type='{typ}']"):
            sets = [x.strip() for x in m.attrib['set'].split(',')]
            if set_name not in sets:
                continue
            found_d = True
            found_e = True
            for mp in m.findall('map'):
                fr = mp.find('from')
                to = mp.find('to')
                ft = nfd(fr.text)
                tt = nfd(to.text)
                dmap[ft] = tt
                emap[tt] = ft
            for mp in m.findall('map'):
                fr = mp.find('from')
                to = mp.find('to')
                if 'preferred' in fr.attrib:
                    emap[nfd(to.text)] = nfd(fr.text)
                if 'raw' in fr.attrib:
                    raw_set.add(nfd(to.text))
        for x in dec_excl:
            dmap.pop(x, None)
        for x in enc_excl:
            emap.pop(x, None)
        if found_d and dmap:
            dec[typ] = dmap
        if found_e and emap:
            enc[typ] = emap

    return dec, enc, raw_set


def format_encode_val(typ: str, to_s: str, fr_s: str, raw_set: set) -> str:
    if typ == 'negatedsymbols':
        return '{$\\not\\' + fr_s + '$}'
    if typ == 'superscripts':
        return '\\textsuperscript{' + fr_s + '}'
    if typ == 'cmdsuperscripts':
        return '\\textsuperscript{\\' + fr_s + '}'
    if typ == 'dings':
        return '\\ding{' + str(int(fr_s, 16)) + '}'
    if typ == 'letters':
        if to_s in raw_set:
            return fr_s
        return '\\' + fr_s + '{}'
    if typ in ('punctuation', 'symbols', 'greek'):
        if fr_s.startswith('text') or fr_s.startswith('guil'):
            return '\\' + fr_s + '{}'
        if to_s in raw_set:
            return fr_s
        return '{$\\' + fr_s + '$}'
    if typ == 'diacritics':
        return fr_s
    raise ValueError(typ)


def emit_dec_bucketed(parts, name: str, dmap: dict, doc: str):
    buckets = [[] for _ in range(128)]
    for k, v in dmap.items():
        kb = k.encode('utf-8')
        assert kb and kb[0] < 128, f'non-ASCII decode key: {k!r}'
        buckets[kb[0]].append((k, v))
    offs = [0]
    keys = []
    vals = []
    for b in range(128):
        # Descending length (exact Perl $re order)
        buckets[b].sort(key=lambda kv: (-len(kv[0]), kv[0]))
        for k, v in buckets[b]:
            keys.append(k)
            vals.append(v)
        offs.append(len(keys))
    parts.append(f'/// {doc}\n')
    parts.append(f'const DEC_{name}_OFF: [u16; 129] = [{",".join(map(str, offs))}]\n')
    parts.append(f'const DEC_{name}_KEY: [str; {len(keys)}] = [{",".join(esc_blood_str(k) for k in keys)}]\n')
    parts.append(f'const DEC_{name}_VAL: [str; {len(vals)}] = [{",".join(esc_blood_str(v) for v in vals)}]\n')


def emit_dec_dings(parts, dmap: dict):
    items = sorted((int(k, 16), v) for k, v in dmap.items())
    nums = [n for n, _ in items]
    vals = [v for _, v in items]
    parts.append('/// Decode table for \\ding{N} (sorted decimal numbers).\n')
    parts.append(f'const DEC_DINGS_NUM: [u16; {len(nums)}] = [{",".join(map(str, nums))}]\n')
    parts.append(f'const DEC_DINGS_VAL: [str; {len(vals)}] = [{",".join(esc_blood_str(v) for v in vals)}]\n')


def emit_enc_table(parts, name: str, typ: str, emap: dict, raw_set: set, doc: str):
    items = []
    for to_s, fr_s in emap.items():
        cps = [ord(c) for c in to_s]
        assert 1 <= len(cps) <= 2, f'unexpected encode key length {len(cps)}: {to_s!r}'
        key = (cps[0] << 21) | (cps[1] if len(cps) == 2 else 0)
        val = format_encode_val(typ, to_s, fr_s, raw_set)
        items.append((key, val))
    items.sort(key=lambda kv: kv[0])
    keys = [k for k, _ in items]
    vals = [v for _, v in items]
    parts.append(f'/// {doc}\n')
    if typ == 'diacritics':
        u32_keys = [k >> 21 for k in keys]
        parts.append(f'const ENC_{name}_CP: [u32; {len(u32_keys)}] = [{",".join(map(str, u32_keys))}]\n')
    else:
        parts.append(f'const ENC_{name}_KEY: [u64; {len(keys)}] = [{",".join(map(str, keys))}]\n')
    parts.append(f'const ENC_{name}_VAL: [str; {len(vals)}] = [{",".join(esc_blood_str(v) for v in vals)}]\n')


def main():
    root = ET.parse(XML_PATH).getroot()
    dec_base, enc_base, raw_base = load_maps(root, 'base')
    dec_full, enc_full, raw_full = load_maps(root, 'full')

    # Verify shared types are identical between base and full
    for shared in ('letters', 'diacritics', 'punctuation'):
        assert dec_base[shared] == dec_full[shared], f'decode mismatch on {shared}'
        assert enc_base[shared] == enc_full[shared], f'encode mismatch on {shared}'
        for k in enc_base[shared]:
            assert (k in raw_base) == (k in raw_full)

    parts = [
        '/// LaTeX <-> Unicode recoding tables from Biber recode_data.xml.\n',
        '/// Written by tools/recode.py: do not edit.\n',
        'namespace recode\n\n',
    ]

    max_diac_len = max(len(k.encode('utf-8')) for k in dec_full['diacritics'])
    parts.append(f'const MAX_DIACRITIC_KEY_LEN: u64 = {max_diac_len}\n\n')

    # Decode tables
    emit_dec_bucketed(parts, 'GREEK', dec_full['greek'], 'Decode table for Greek letters (full).')
    emit_dec_dings(parts, dec_full['dings'])
    emit_dec_bucketed(parts, 'PUNCT', dec_full['punctuation'], 'Decode table for punctuation (base, full).')
    emit_dec_bucketed(parts, 'SYM_BASE', dec_base['symbols'], 'Decode table for symbols (base).')
    emit_dec_bucketed(parts, 'SYM_FULL', dec_full['symbols'], 'Decode table for symbols (full).')
    emit_dec_bucketed(parts, 'NEGSYM', dec_full['negatedsymbols'], 'Decode table for \\not\\... (full).')
    emit_dec_bucketed(parts, 'SUP', dec_full['superscripts'], 'Decode table for \\textsuperscript{...} (full).')
    emit_dec_bucketed(parts, 'CMDSUP', dec_full['cmdsuperscripts'], 'Decode table for \\textsuperscript{\\...} (full).')
    emit_dec_bucketed(parts, 'LETTERS', dec_full['letters'], 'Decode table for letters (base, full).')
    emit_dec_bucketed(parts, 'DIAC', dec_full['diacritics'], 'Decode table for diacritics (base, full).')
    parts.append('\n')

    # Encode tables
    emit_enc_table(parts, 'GREEK', 'greek', enc_full['greek'], raw_full, 'Encode table for Greek letters (full).')
    emit_enc_table(parts, 'DINGS', 'dings', enc_full['dings'], raw_full, 'Encode table for dingbats (full).')
    emit_enc_table(parts, 'NEGSYM', 'negatedsymbols', enc_full['negatedsymbols'], raw_full, 'Encode table for negated symbols (full).')
    emit_enc_table(parts, 'SUP', 'superscripts', enc_full['superscripts'], raw_full, 'Encode table for superscripts (full).')
    emit_enc_table(parts, 'CMDSUP', 'cmdsuperscripts', enc_full['cmdsuperscripts'], raw_full, 'Encode table for command superscripts (full).')
    emit_enc_table(parts, 'DIAC', 'diacritics', enc_full['diacritics'], raw_full, 'Encode table for diacritics (base, full).')
    emit_enc_table(parts, 'LETTERS', 'letters', enc_full['letters'], raw_full, 'Encode table for letters (base, full).')
    emit_enc_table(parts, 'PUNCT', 'punctuation', enc_full['punctuation'], raw_full, 'Encode table for punctuation (base, full).')
    emit_enc_table(parts, 'SYM_BASE', 'symbols', enc_base['symbols'], raw_base, 'Encode table for symbols (base).')
    emit_enc_table(parts, 'SYM_FULL', 'symbols', enc_full['symbols'], raw_full, 'Encode table for symbols (full).')

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        f.write(''.join(parts))

    total_entries = sum(len(d) for d in dec_full.values()) + sum(len(e) for e in enc_full.values())
    print(f'wrote {os.path.relpath(OUT_PATH, ROOT)} ({os.path.getsize(OUT_PATH)} bytes, {total_entries} full decode+encode entries)')


if __name__ == '__main__':
    main()
