#!/usr/bin/env python3
"""Generates lib/collate/tables.blood from Perl's Unicode::Collate 1.31 data in vendor/biber-runtime.

usage: tools/collate.py

Produces compact read-only constant tables:
- DUCET (allkeys.txt, UCA 13.0.0) in direct uncompressed tables: O(1) for U+0000..U+01FF,
  run-compressed binary search for the rest, plus sorted contractions and expansion pool.
- All 87 Locale/*.pl tailoring tables, binary-encoded and individually raw-deflated so
  only the chosen locale is decoded on Collator.new.
- All 7 CJK/*.pm override tables, split/binary-encoded and individually raw-deflated for
  lazy decoding when a CJK locale or override is selected.
"""
import glob, os, re, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'vendor/biber-runtime/Unicode/Collate')
OUT = os.path.join(ROOT, 'lib/collate/tables.blood')

LOCALE_FLAGS_UPPER = 1
LOCALE_FLAGS_BACK2 = 2
LOCALE_FLAGS_SHIFTED = 4
LOCALE_FLAGS_SUPPRESS_CYRL = 8

CJK_IDS = {
    'Big5': 1,
    'GB2312': 2,
    'JISX0208': 3,
    'Korean': 4,
    'Pinyin': 5,
    'Stroke': 6,
    'Zhuyin': 7,
}

# Exact %LocaleFile map from Unicode/Collate/Locale.pm (1.31), sorted by key.
LOCALE_MAP = {
    'af': 'af', 'ar': 'ar', 'as': 'as', 'az': 'az', 'be': 'be', 'bn': 'bn',
    'bs': 'hr', 'bs_Cyrl': 'sr', 'ca': 'ca', 'cs': 'cs', 'cu': 'cu', 'cy': 'cy',
    'da': 'da', 'de_AT_phonebook': 'de_at_ph', 'de__phonebook': 'de_phone',
    'dsb': 'dsb', 'ee': 'ee', 'eo': 'eo', 'es': 'es', 'es__traditional': 'es_trad',
    'et': 'et', 'fa': 'fa', 'fi': 'fi', 'fi__phonebook': 'fi_phone', 'fil': 'fil',
    'fo': 'fo', 'fr_CA': 'fr_ca', 'gu': 'gu', 'ha': 'ha', 'haw': 'haw', 'he': 'he',
    'hi': 'hi', 'hr': 'hr', 'hu': 'hu', 'hy': 'hy', 'ig': 'ig', 'is': 'is',
    'ja': 'ja', 'kk': 'kk', 'kl': 'kl', 'kn': 'kn', 'ko': 'ko', 'kok': 'kok',
    'lkt': 'lkt', 'ln': 'ln', 'lt': 'lt', 'lv': 'lv', 'mk': 'mk', 'ml': 'ml',
    'mr': 'mr', 'mt': 'mt', 'nb': 'nb', 'nn': 'nn', 'nso': 'nso', 'om': 'om',
    'or': 'or', 'pa': 'pa', 'pl': 'pl', 'ro': 'ro', 'sa': 'sa', 'se': 'se',
    'si': 'si', 'si__dictionary': 'si_dict', 'sk': 'sk', 'sl': 'sl', 'sq': 'sq',
    'sr': 'sr', 'sr_Latn': 'hr', 'sv': 'sv', 'sv__reformed': 'sv_refo',
    'ta': 'ta', 'te': 'te', 'th': 'th', 'tn': 'tn', 'to': 'to', 'tr': 'tr',
    'ug_Cyrl': 'ug_cyrl', 'uk': 'uk', 'ur': 'ur', 'vi': 'vi', 'vo': 'vo',
    'wae': 'wae', 'wo': 'wo', 'yo': 'yo', 'zh': 'zh',
    'zh__big5han': 'zh_big5', 'zh__gb2312han': 'zh_gb',
    'zh__pinyin': 'zh_pin', 'zh__stroke': 'zh_strk', 'zh__zhuyin': 'zh_zhu',
}

# Exact %jamo2prim from Unicode/Collate/CJK/Korean.pm (1.31, for DUCET 13.0.0).
KOREAN_JAMO_LIST = [
    (0x1100, 0x4175), (0x1101, 0x4176), (0x1102, 0x4177), (0x1103, 0x4178),
    (0x1105, 0x417A), (0x1106, 0x417B), (0x1107, 0x417C), (0x1109, 0x417E),
    (0x110A, 0x417F), (0x110B, 0x4180), (0x110C, 0x4181), (0x110E, 0x4183),
    (0x110F, 0x4184), (0x1110, 0x4185), (0x1111, 0x4186), (0x1112, 0x4187),
    (0x1161, 0x41F3), (0x1162, 0x41F4), (0x1163, 0x41F5), (0x1165, 0x41F7),
    (0x1166, 0x41F8), (0x1167, 0x41F9), (0x1168, 0x41FA), (0x1169, 0x41FB),
    (0x116A, 0x41FC), (0x116B, 0x41FD), (0x116C, 0x41FE), (0x116D, 0x41FF),
    (0x116E, 0x4200), (0x116F, 0x4201), (0x1170, 0x4202), (0x1171, 0x4203),
    (0x1172, 0x4204), (0x1173, 0x4205), (0x1174, 0x4206), (0x1175, 0x4207),
    (0x11A8, 0x4251), (0x11AB, 0x4254), (0x11AF, 0x4258), (0x11B7, 0x4260),
    (0x11B8, 0x4261), (0x11BC, 0x4265), (0x11BD, 0x4266),
]


def raw_deflate(data: bytes) -> bytes:
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    return co.compress(data) + co.flush()


def parse_ce_line(line: str):
    line = re.sub(r'[#%].*', '', line).strip()
    if not line or line.startswith('@') or ';' not in line:
        return None
    lhs, rhs = line.split(';', 1)
    cps = [int(x, 16) for x in re.findall(r'[0-9A-Fa-f]+', lhs)]
    if not cps:
        return None
    ces = []
    for m in re.finditer(r'\[([^\[\]]+)\]', rhs):
        s = m.group(1)
        var = 1 if '*' in s else 0
        wts = [int(x, 16) for x in re.findall(r'[0-9A-Fa-f]+', s)]
        while len(wts) < 4:
            wts.append(0)
        ces.append((var, wts[0], wts[1], wts[2], wts[3]))
    if all(c[1] == 0 and c[2] == 0 and c[3] == 0 for c in ces):
        ces = []
    return cps, ces


def build_ducet():
    singles = {}
    multis = []
    l2_set = {0}
    l3_set = {0}
    version = 'unknown'

    with open(os.path.join(SRC, 'allkeys.txt'), encoding='utf-8') as f:
        for line in f:
            s = line.strip()
            if s.startswith('@version'):
                version = s.split()[1]
                continue
            parsed = parse_ce_line(line)
            if not parsed:
                continue
            cps, ces = parsed
            for var, w1, w2, w3, w4 in ces:
                assert w4 == 0, f'unexpected L4 weight in allkeys.txt: {line}'
                l2_set.add(w2)
                l3_set.add(w3)
            if len(cps) == 1:
                singles[cps[0]] = ces
            else:
                multis.append((tuple(cps), ces))

    l2_list = sorted(l2_set)
    l3_list = sorted(l3_set)
    assert len(l2_list) <= 256, len(l2_list)
    assert len(l3_list) <= 32, len(l3_list)
    l2_idx = {v: i for i, v in enumerate(l2_list)}
    l3_idx = {v: i for i, v in enumerate(l3_list)}

    def pack_ce(ce):
        var, w1, w2, w3, _ = ce
        return (var << 30) | (l3_idx[w3] << 25) | (l2_idx[w2] << 16) | w1

    exp_pool = []
    exp_cache = {}

    def pack_entry(ces):
        if len(ces) == 0:
            return 0x80000001
        if len(ces) == 1:
            return pack_ce(ces[0])
        packed = tuple(pack_ce(c) for c in ces)
        off = exp_cache.get(packed)
        if off is None:
            off = len(exp_pool)
            exp_cache[packed] = off
            exp_pool.extend(packed)
        assert off < 65536 and len(ces) < 256
        return 0x80000000 | (len(ces) << 16) | off

    # Direct fast table for 0..0x200 (Latin)
    latin = [0x80000000] * 512
    for cp in range(512):
        if cp in singles:
            latin[cp] = pack_entry(singles[cp])

    # Run-compressed table for cp >= 0x200
    cps_hi = sorted(cp for cp in singles if cp >= 0x200)
    run_head = []
    run_val = []
    i = 0
    while i < len(cps_hi):
        cp = cps_hi[i]
        v0 = pack_entry(singles[cp])
        assert cp <= 0xFFFFF
        if (v0 & 0x80000000) == 0:
            # Try step=1 (w1 increments by 1 with same var/l2/l3)
            j1 = i + 1
            while (j1 < len(cps_hi) and j1 - i < 1024 and cps_hi[j1] == cps_hi[j1 - 1] + 1):
                vj = pack_entry(singles[cps_hi[j1]])
                if (vj & 0xFFFF0000) == (v0 & 0xFFFF0000) and (vj & 0xFFFF) == (v0 & 0xFFFF) + (j1 - i):
                    j1 += 1
                else:
                    break
            # Try step=0 (identical packed value)
            j0 = i + 1
            while (j0 < len(cps_hi) and j0 - i < 1024 and cps_hi[j0] == cps_hi[j0 - 1] + 1):
                if pack_entry(singles[cps_hi[j0]]) == v0:
                    j0 += 1
                else:
                    break
            if j1 > j0:
                length = j1 - i
                step = 1
                i = j1
            else:
                length = j0 - i
                step = 0
                i = j0
        else:
            # Ignorable or identical expansion run (step=0)
            j0 = i + 1
            while (j0 < len(cps_hi) and j0 - i < 1024 and cps_hi[j0] == cps_hi[j0 - 1] + 1):
                if pack_entry(singles[cps_hi[j0]]) == v0:
                    j0 += 1
                else:
                    break
            length = j0 - i
            step = 0
            i = j0
        run_head.append((cp << 12) | (step << 10) | (length - 1))
        run_val.append(v0)

    # Contractions (sorted by 63-bit key: cp0<<42 | cp1<<21 | cp2)
    contr_items = []
    maxlen = {}
    prefixes = set()
    for cps, ces in multis:
        assert 2 <= len(cps) <= 3
        c0 = cps[0]
        c1 = cps[1]
        c2 = cps[2] if len(cps) == 3 else 0
        key = (c0 << 42) | (c1 << 21) | c2
        contr_items.append((key, pack_entry(ces)))
        maxlen[c0] = max(maxlen.get(c0, 0), len(cps))
        if len(cps) == 3:
            prefixes.add((c0 << 21) | c1)

    contr_items.sort()
    contr_key = [k for k, _ in contr_items]
    contr_val = [v for _, v in contr_items]
    maxlen_items = sorted(maxlen.items())
    maxlen_cp = [c for c, _ in maxlen_items]
    maxlen_v = [m for _, m in maxlen_items]
    prefix_list = sorted(prefixes)

    return {
        'version': version,
        'l2': l2_list,
        'l3': l3_list,
        'latin': latin,
        'run_head': run_head,
        'run_val': run_val,
        'exp_pool': exp_pool,
        'contr_key': contr_key,
        'contr_val': contr_val,
        'maxlen_cp': maxlen_cp,
        'maxlen_v': maxlen_v,
        'prefix_list': prefix_list,
    }


def build_locales():
    files = sorted(glob.glob(os.path.join(SRC, 'Locale', '*.pl')))
    file_names = [os.path.basename(p)[:-3] for p in files]
    file_idx = {n: i for i, n in enumerate(file_names)}

    loc_data = bytearray()
    loc_off = [0]
    loc_raw_len = []
    loc_flags = []

    for p in files:
        txt = open(p, encoding='utf-8').read()
        flags = 0
        head = re.sub(r"entry\s*=>\s*<<'ENTRY'.*?\nENTRY", '', txt, flags=re.S)
        if re.search(r'\bupper_before_lower\s*=>\s*1\b', head):
            flags |= LOCALE_FLAGS_UPPER
        if re.search(r'\bbackwards\s*=>\s*2\b', head):
            flags |= LOCALE_FLAGS_BACK2
        if re.search(r"\bvariable\s*=>\s*'shifted'", head):
            flags |= LOCALE_FLAGS_SHIFTED
        if re.search(r'\bsuppress\s*=>\s*\[0x0418,\s*0x0438\]', head):
            flags |= LOCALE_FLAGS_SUPPRESS_CYRL
        m_cjk = re.search(r'Unicode::Collate::CJK::(\w+)::', head)
        if m_cjk:
            flags |= CJK_IDS[m_cjk.group(1)] << 4
        loc_flags.append(flags)

        buf = bytearray()
        m = re.search(r"entry\s*=>\s*<<'ENTRY'[^\n]*\n(.*?)\nENTRY", txt, re.S)
        if m:
            for line in m.group(1).splitlines():
                parsed = parse_ce_line(line)
                if not parsed:
                    continue
                cps, ces = parsed
                assert 1 <= len(cps) <= 15 and len(ces) <= 15
                buf.append((len(cps) << 4) | len(ces))
                for cp in cps:
                    if cp < 0x8000:
                        buf.extend(struct.pack('<H', cp))
                    else:
                        buf.extend(struct.pack('<H', 0x8000 | (cp >> 16)))
                        buf.extend(struct.pack('<H', cp & 0xFFFF))
                for var, w1, w2, w3, w4 in ces:
                    cf = var | (2 if w4 != 0 else 0) | (4 if w2 >= 256 else 0) | (8 if w3 >= 256 else 0)
                    buf.append(cf)
                    buf.extend(struct.pack('<H', w1))
                    if w2 >= 256:
                        buf.extend(struct.pack('<H', w2))
                    else:
                        buf.append(w2)
                    if w3 >= 256:
                        buf.extend(struct.pack('<H', w3))
                    else:
                        buf.append(w3)
                    if w4 != 0:
                        buf.extend(struct.pack('<H', w4))
        loc_raw_len.append(len(buf))
        z = raw_deflate(bytes(buf)) if buf else b''
        loc_data.extend(z)
        loc_off.append(len(loc_data))

    # Build canonical locale name -> file index table
    loc_keys = sorted(LOCALE_MAP.keys())
    loc_key_file = [file_idx[LOCALE_MAP[k]] for k in loc_keys]

    return {
        'loc_keys': loc_keys,
        'loc_key_file': loc_key_file,
        'loc_data': bytes(loc_data),
        'loc_off': loc_off,
        'loc_raw_len': loc_raw_len,
        'loc_flags': loc_flags,
    }


def build_cjk():
    jamo_idx = {cp: i for i, (cp, _) in enumerate(KOREAN_JAMO_LIST)}
    order = ['Big5', 'GB2312', 'JISX0208', 'Korean', 'Pinyin', 'Stroke', 'Zhuyin']
    cjk_data = bytearray()
    cjk_off = [0]
    cjk_raw_len = []
    cjk_count = []

    for name in order:
        txt = open(os.path.join(SRC, 'CJK', name + '.pm'), encoding='utf-8').read()
        data = txt.split('__DATA__\n', 1)[1].split('__END__', 1)[0]
        if name == 'Korean':
            kbuf = bytearray()
            hanja_count = 0
            for line in data.splitlines():
                toks = line.split()
                if not toks:
                    continue
                if len(toks) == 1 and toks[0][0] in 'ABCD' and ':' in toks[0]:
                    _, jamos = toks[0].split(':')
                    js = [jamo_idx[int(x, 16)] for x in jamos.split('-')]
                    assert 2 <= len(js) <= 3
                    kbuf.extend(struct.pack('<H', 0xFFFF))
                    kbuf.append(len(js))
                    for j in js:
                        kbuf.append(j)
                else:
                    for t in toks:
                        v = int(t, 16)
                        hanja_count += 1
                        if v < 0xFFFE:
                            kbuf.extend(struct.pack('<H', v))
                        else:
                            kbuf.extend(struct.pack('<H', 0xFFFE))
                            kbuf.extend(struct.pack('<I', v)[:3])
            raw = bytes(kbuf)
            z = raw_deflate(raw)
            cjk_data.extend(z)
            cjk_off.append(len(cjk_data))
            cjk_raw_len.append(len(raw))
            cjk_count.append(hanja_count)
        else:
            toks = data.split()
            hi = bytearray()
            lo = bytearray()
            ext = bytearray()
            for t in toks:
                if '-' in t:
                    hi.append(0xFE)
                    lo.append(0)
                else:
                    v = int(t, 16)
                    if v < 0xFE00:
                        hi.append(v >> 8)
                        lo.append(v & 0xFF)
                    else:
                        hi.append(0xFF)
                        lo.append(0)
                        ext.extend(struct.pack('<I', v)[:3])
            raw = bytes(hi) + bytes(lo) + bytes(ext)
            z = raw_deflate(raw)
            cjk_data.extend(z)
            cjk_off.append(len(cjk_data))
            cjk_raw_len.append(len(raw))
            cjk_count.append(len(toks))

    return {
        'cjk_data': bytes(cjk_data),
        'cjk_off': cjk_off,
        'cjk_raw_len': cjk_raw_len,
        'cjk_count': cjk_count,
        'korean_jamo_prim': [p for _, p in KOREAN_JAMO_LIST],
    }


def fmt_bytes(name, data: bytes, doc: str):
    body = ''.join('\\x%02x' % b for b in data)
    return f'/// {doc}\nconst {name}: [u8; {len(data)}] = b"{body}"\n'


def fmt_array(name, kind, vals, doc: str):
    body = ','.join(str(v) for v in vals)
    return f'/// {doc}\nconst {name}: [{kind}; {len(vals)}] = [{body}]\n'


def fmt_str_array(name, vals, doc: str):
    body = ','.join(f'"{v}"' for v in vals)
    return f'/// {doc}\nconst {name}: [str; {len(vals)}] = [{body}]\n'


def main():
    ducet = build_ducet()
    loc = build_locales()
    cjk = build_cjk()

    parts = [
        '/// UCA 13.0.0 DUCET, Unicode::Collate::Locale 1.31 tailorings, and CJK weight tables.\n',
        '/// Written by tools/collate.py: do not edit.\n',
        'namespace collate\n\n',
        f'const DUCET_VERSION: str = "{ducet["version"]}"\n',
        fmt_array('L2_TABLE', 'u16', ducet['l2'], 'Distinct secondary weights in DUCET.'),
        fmt_array('L3_TABLE', 'u16', ducet['l3'], 'Distinct tertiary weights in DUCET.'),
        fmt_array('DUCET_LATIN', 'u32', ducet['latin'], 'Direct packed DUCET entries for U+0000..U+01FF.'),
        fmt_array('DUCET_RUN_HEAD', 'u32', ducet['run_head'], 'Sorted runs for U+0200..U+E01EF: cp<<12 | step<<10 | (len-1).'),
        fmt_array('DUCET_RUN_VAL', 'u32', ducet['run_val'], 'Base packed entry for each DUCET run.'),
        fmt_array('DUCET_EXP', 'u32', ducet['exp_pool'], 'Expansion collation elements for DUCET.'),
        fmt_array('DUCET_CONTR_KEY', 'u64', ducet['contr_key'], 'Sorted DUCET contraction keys: cp0<<42 | cp1<<21 | cp2.'),
        fmt_array('DUCET_CONTR_VAL', 'u32', ducet['contr_val'], 'Packed values for DUCET contractions.'),
        fmt_array('DUCET_MAXLEN_CP', 'u32', ducet['maxlen_cp'], 'Sorted starter codepoints with DUCET contractions.'),
        fmt_array('DUCET_MAXLEN_V', 'u8', ducet['maxlen_v'], 'Max contraction length per starter in DUCET.'),
        fmt_array('DUCET_PREFIX', 'u64', ducet['prefix_list'], 'Sorted 2-codepoint prefixes of 3-codepoint DUCET contractions.'),
        '\n',
        fmt_str_array('LOCALE_KEYS', loc['loc_keys'], 'Sorted canonical locale names accepted by Unicode::Collate::Locale.'),
        fmt_array('LOCALE_KEY_FILE', 'u8', loc['loc_key_file'], 'Locale data file index for each canonical locale name.'),
        fmt_array('LOCALE_FLAGS', 'u8', loc['loc_flags'], 'Locale option flags and CJK override ID per locale file.'),
        fmt_array('LOCALE_OFF', 'u32', loc['loc_off'], 'Byte offsets into LOCALE_DATA per locale file.'),
        fmt_array('LOCALE_RAW_LEN', 'u32', loc['loc_raw_len'], 'Uncompressed byte length per locale file.'),
        fmt_bytes('LOCALE_DATA', loc['loc_data'], 'Individually raw-deflated binary tailoring entries for all 87 locale files.'),
        '\n',
        fmt_array('KOREAN_JAMO_PRIM', 'u16', cjk['korean_jamo_prim'], 'DUCET 13.0.0 primary weights for Korean CJK jamo.'),
        fmt_array('CJK_OFF', 'u32', cjk['cjk_off'], 'Byte offsets into CJK_DATA for Big5, GB2312, JISX0208, Korean, Pinyin, Stroke, Zhuyin.'),
        fmt_array('CJK_RAW_LEN', 'u32', cjk['cjk_raw_len'], 'Uncompressed byte length for each CJK table.'),
        fmt_array('CJK_COUNT', 'u32', cjk['cjk_count'], 'Entry count for each CJK table.'),
        fmt_bytes('CJK_DATA', cjk['cjk_data'], 'Individually raw-deflated CJK weight tables.'),
    ]

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(''.join(parts))

    ducet_bytes = (
        len(ducet['l2']) * 2 + len(ducet['l3']) * 2 + len(ducet['latin']) * 4 +
        len(ducet['run_head']) * 4 + len(ducet['run_val']) * 4 +
        len(ducet['exp_pool']) * 4 + len(ducet['contr_key']) * 8 +
        len(ducet['contr_val']) * 4 + len(ducet['maxlen_cp']) * 4 +
        len(ducet['maxlen_v']) + len(ducet['prefix_list']) * 8
    )
    loc_bytes = len(loc['loc_data']) + len(loc['loc_off']) * 4 + len(loc['loc_raw_len']) * 4 + len(loc['loc_flags']) + len(loc['loc_key_file'])
    cjk_bytes = len(cjk['cjk_data']) + len(cjk['cjk_off']) * 4 + len(cjk['cjk_raw_len']) * 4 + len(cjk['cjk_count']) * 4 + len(cjk['korean_jamo_prim']) * 2
    print(f'wrote {os.path.relpath(OUT, ROOT)}: DUCET={ducet_bytes} B, Locales={loc_bytes} B, CJK={cjk_bytes} B, total={ducet_bytes+loc_bytes+cjk_bytes} B ({(ducet_bytes+loc_bytes+cjk_bytes)/1024:.1f} KB)')


if __name__ == '__main__':
    main()
