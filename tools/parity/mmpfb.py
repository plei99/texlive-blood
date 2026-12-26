import os


def enc_t1_num(v):
    if -107 <= v <= 107:
        return bytes([v + 139])
    if 108 <= v <= 1131:
        v -= 108
        return bytes([247 + (v >> 8), v & 0xFF])
    if -1131 <= v <= -108:
        v = -v - 108
        return bytes([251 + (v >> 8), v & 0xFF])
    return bytes([255]) + int(v).to_bytes(4, 'big', signed=True)


def eexec_encrypt(plain):
    r = 55665
    out = bytearray()
    for b in b'1234' + plain:
        c = b ^ (r >> 8)
        r = ((c + r) * 52845 + 22719) & 0xFFFF
        out.append(c)
    hex_s = out.hex().upper()
    lines = [hex_s[i:i + 64] for i in range(0, len(hex_s), 64)]
    return ('\n'.join(lines) + '\n').encode('ascii')


def make_mm_pfa(with_ndv_cdv=False, more_subrs=(), more_glyphs=(), change=()):
    # 1-axis 2-master Type 1 MM font (lenIV 0 for clean unencrypted charstrings inside eexec)
    def cs_enc(raw):
        r = 4330
        out = bytearray()
        for b in raw:
            c = b ^ (r >> 8)
            r = ((c + r) * 52845 + 22719) & 0xFFFF
            out.append(c)
        return bytes(out)

    # Subr 0..3 standard, Subr 4 = MM helper (1-arg MM blend: 2 args -> 14 callothersubr pop return)
    subrs = {
        0: bytes([142, 139, 12, 16, 12, 17, 12, 17, 12, 33, 11]),
        1: bytes([139, 140, 12, 16, 11]),
        2: bytes([139, 141, 12, 16, 11]),
        3: bytes([11]),
        4: enc_t1_num(2) + enc_t1_num(14) + bytes([12, 16, 12, 17, 11]),
        # Subr 5: stem + line segment with MM width delta
        5: enc_t1_num(0) + enc_t1_num(100) + enc_t1_num(200) + enc_t1_num(4) + bytes([10]) + bytes([6, 11]),
    }
    extra_priv = b""
    if with_ndv_cdv:
        # NDV (subr 6): load design[0], sub 200, div 600, put 0, store norm[0]
        ndv = (
            enc_t1_num(2) + enc_t1_num(0) + enc_t1_num(1) + bytes([12, 13])  # 2 0 1 load
            + enc_t1_num(0) + bytes([12, 21])  # 0 get
            + enc_t1_num(200) + bytes([12, 11])  # 200 sub
            + enc_t1_num(600) + bytes([12, 12])  # 600 div
            + enc_t1_num(0) + bytes([12, 20])  # 0 put
            + enc_t1_num(1) + enc_t1_num(0) + enc_t1_num(0) + enc_t1_num(1) + bytes([12, 8])  # 1 0 0 1 store
            + bytes([11])
        )
        # CDV (subr 7): load norm[0], dup, neg, add 1 -> put 0, exch put 1, store weight[0..1]
        cdv = (
            enc_t1_num(1) + enc_t1_num(0) + enc_t1_num(1) + bytes([12, 13])  # 1 0 1 load
            + enc_t1_num(0) + bytes([12, 21])  # 0 get -> nd
            + enc_t1_num(1) + bytes([12, 20])  # 1 put (w1 = nd)
            + enc_t1_num(1) + enc_t1_num(0) + bytes([12, 21]) + bytes([12, 11])  # 1 - nd
            + enc_t1_num(0) + bytes([12, 20])  # 0 put (w0 = 1 - nd)
            + enc_t1_num(0) + enc_t1_num(0) + enc_t1_num(0) + enc_t1_num(2) + bytes([12, 8])  # 0 0 0 2 store
            + bytes([11])
        )
        subrs[6] = ndv
        subrs[7] = cdv
        extra_priv = b"/NDV 6 def\n/CDV 7 def\n"

    subrs.update(more_subrs)

    # Glyphs: .notdef, space, A (uses MM hsbw + rlineto + subr 5)
    g_notdef = enc_t1_num(0) + enc_t1_num(250) + bytes([13, 14])
    g_space = enc_t1_num(0) + enc_t1_num(250) + enc_t1_num(50) + enc_t1_num(4) + bytes([10, 13, 14])
    g_A = (
        enc_t1_num(20)
        + enc_t1_num(500) + enc_t1_num(160) + enc_t1_num(2) + enc_t1_num(14) + bytes([12, 16, 12, 17])  # width 500 + 160*w1
        + bytes([13])  # hsbw
        + enc_t1_num(0) + enc_t1_num(0) + bytes([21])  # rmoveto
        + enc_t1_num(5) + bytes([10])  # callsubr 5
        + enc_t1_num(700) + bytes([7])  # vlineto
        + enc_t1_num(-100) + enc_t1_num(-200) + enc_t1_num(4) + bytes([10]) + bytes([6])  # hlineto
        + bytes([9, 14])  # closepath endchar
    )
    glyphs = [('.notdef', g_notdef), ('space', g_space), ('A', g_A), *more_glyphs]

    header = (
        b"%!PS-AdobeFont-1.0: SynthMM 001.000\n"
        b"14 dict begin\n"
        b"/FontType 1 def\n"
        b"/FontName /SynthMM def\n"
        b"/PaintType 0 def\n"
        b"/FontMatrix [0.001 0 0 0.001 0 0] readonly def\n"
        b"/FontBBox {0 0 600 700} readonly def\n"
        b"/UniqueID 12345 def\n"
        b"/DesignVector [200] def\n"
        b"/WeightVector [1 0] def\n"
        b"/FontInfo 10 dict dup begin\n"
        b"/version (001.000) readonly def\n"
        b"/FullName (Synth MM) readonly def\n"
        b"/FamilyName (Synth MM) readonly def\n"
        b"/Weight (All) readonly def\n"
        b"/ItalicAngle 0 def\n"
        b"/isFixedPitch false def\n"
        b"/UnderlinePosition -100 def\n"
        b"/UnderlineThickness 50 def\n"
        b"/BlendDesignPositions [[0] [1]] readonly def\n"
        b"/BlendDesignMap [[[200 0] [800 1]]] readonly def\n"
        b"/BlendAxisTypes [/Weight] readonly def\n"
        b"end readonly def\n"
        b"/Blend 4 dict dup begin\n"
        b"/FontBBox [[0 0] [0 0] [600 760] [700 720]] def\n"
        b"/FontInfo 3 dict dup begin\n"
        b"/UnderlineThickness [50 90] def\n"
        b"end def\n"
        b"end def\n"
        b"/Encoding StandardEncoding def\n"
        b"currentdict end\n"
        b"currentfile eexec\n"
    )

    priv = bytearray()
    priv += b"dup /Private 14 dict dup begin\n"
    priv += b"/-|{string currentfile exch readstring pop}executeonly def\n"
    priv += b"/|-{noaccess def}executeonly def\n"
    priv += b"/|{noaccess put}executeonly def\n"
    priv += b"/BlueValues [-10 0 700 710] def\n"
    priv += b"/BlueScale 0.039625 def\n"
    priv += b"/BlueShift 7 def\n"
    priv += b"/BlueFuzz 1 def\n"
    priv += b"/StdHW [40] def\n"
    priv += b"/StdVW [60] def\n"
    priv += b"/ForceBold false def\n"
    priv += b"/ForceBoldThreshold 0.5 def\n"
    priv += b"/UniqueID 12345 def\n"
    priv += b"/lenIV 0 def\n"
    priv += extra_priv
    priv += b"/Blend 1 dict dup begin\n"
    priv += b"/Private 5 dict dup begin\n"
    priv += b"/BlueValues [[-10 -12] [0 0] [700 720] [710 732]] def\n"
    priv += b"/StdHW [[40 80]] def\n"
    priv += b"/StdVW [[60 140]] def\n"
    priv += b"/ForceBold [false true] def\n"
    priv += b"end def\n"
    priv += b"end def\n"
    priv += f"/Subrs {len(subrs)} array\n".encode('ascii')
    for idx in sorted(subrs):
        enc = cs_enc(subrs[idx])
        priv += f"dup {idx} {len(enc)} -| ".encode('ascii') + enc + b" |\n"
    priv += b"|-\n"
    priv += f"2 index /CharStrings {len(glyphs)} dict dup begin\n".encode('ascii')
    for gname, gcs in glyphs:
        enc = cs_enc(gcs)
        priv += f"/{gname} {len(enc)} -| ".encode('ascii') + enc + b" |-\n"
    priv += b"end\nend\nreadonly put\nnoaccess put\ndup /FontName get exch definefont pop\nmark currentfile closefile\n"

    for old, new in change:
        assert old in header + priv
        header, priv = header.replace(old, new), priv.replace(old, new)
    trailer = (b"0" * 64 + b"\n") * 8 + b"cleartomark\n"
    return header + eexec_encrypt(bytes(priv)) + trailer


MM_PFA = make_mm_pfa(False)
MM_PFA_CONV = make_mm_pfa(True)


def othersubr(number, *args):
    return b''.join(map(enc_t1_num, args)) + enc_t1_num(len(args)) + enc_t1_num(number) + bytes([12, 16])


POP, RMOVETO, RLINETO, CALLSUBR, RETURN = b'\x0c\x11', b'\x15', b'\x05', b'\x0a', b'\x0b'
HSBW_ENDCHAR = enc_t1_num(10) + enc_t1_num(300) + b'\x0d', b'\x0e'


def glyph(name, body):
    return name, HSBW_ENDCHAR[0] + body + HSBW_ENDCHAR[1]


# The othersubrs of ITC fonts: the scratch vector, arithmetic, and a load of the weights.
ITC = b''.join([
    othersubr(19, 3), othersubr(20, 5, 7) + POP, othersubr(21, 90, 8) + POP, RMOVETO,
    othersubr(24, 60, 9), othersubr(25, 9) + POP, othersubr(25, 4) + POP, RLINETO,
    othersubr(22, 6, 7) + POP, othersubr(23, 90, 4) + POP, RLINETO,
    othersubr(27, 1, 2, 3, 4) + POP, enc_t1_num(5), RLINETO,
])
BLENDS = b''.join([
    othersubr(15, 10, 20, 1, 2) + POP + POP, RMOVETO,
    othersubr(14, 100, 33) + POP, enc_t1_num(7), RLINETO,
    othersubr(18, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12) + POP * 6, b'\x08',
])
# Subrs 8 to 39 are called as often as each other, so that --subrs has to choose between equals.
MANY = {i: enc_t1_num(i) + enc_t1_num(i % 7) + RLINETO + RETURN for i in range(8, 40)}
CALLS = b''.join(enc_t1_num(i) + CALLSUBR for i in list(range(8, 40)) * 2)


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_arg', {}, [], {})
    yield ('missing_file', {}, ['no_such.pfb'], {})
    yield ('empty_file', {'e.pfb': b''}, ['e.pfb'], {})

    yield ('pfa_mid', {'mm.pfa': MM_PFA}, ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('pfb_mid', {'mm.pfa': MM_PFA}, ['-b', '-w', '500', 'mm.pfa', '-o', 'out.pfb'], {})
    yield ('pfa_bold', {'mm.pfa': MM_PFA}, ['-a', '-w', '800', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('pfa_default_warn', {'mm.pfa': MM_PFA}, ['-a', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('pfa_no_minimize', {'mm.pfa': MM_PFA}, ['-a', '--no-minimize', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('pfa_prec_1', {'mm.pfa': MM_PFA}, ['-a', '-p', '1', '-w', '333', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('pfa_subrs_4', {'mm.pfa': MM_PFA}, ['-a', '--subrs=4', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('amcp_none', {'mm.pfa': MM_PFA}, ['--amcp-info', 'mm.pfa'], {})
    yield ('amcp_conv', {'mm.pfa': MM_PFA_CONV}, ['--amcp-info', 'mm.pfa'], {})
    yield ('conv_mid', {'mm.pfa': MM_PFA_CONV}, ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('clamp_warn', {'mm.pfa': MM_PFA}, ['-a', '-w', '100', 'mm.pfa', '-o', 'out.pfa'], {})
    itc = make_mm_pfa(more_glyphs=[glyph('B', ITC), glyph('C', BLENDS)])
    yield ('itc', {'mm.pfa': itc}, ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    yield ('itc_no_minimize', {'mm.pfa': itc}, ['-a', '--no-minimize', '-w', '650', 'mm.pfa', '-o', 'out.pfa'], {})
    many = make_mm_pfa(more_subrs=MANY, more_glyphs=[glyph('B', CALLS)])
    for n in ('4', '17', '33'):
        yield ('many_subrs_' + n, {'mm.pfa': many}, ['-a', '--subrs=' + n, '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    bad_calls = make_mm_pfa(more_subrs={8: POP + othersubr(14, 1) + RETURN},
                            more_glyphs=[glyph('B', enc_t1_num(8) + CALLSUBR)])
    yield ('bad_calls', {'mm.pfa': bad_calls}, ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    for name, program in (('draws', enc_t1_num(1) * 2 + RMOVETO + enc_t1_num(1) * 2 + RLINETO + RETURN),
                          ('empty', RETURN), ('cut', enc_t1_num(1)), ('underflow', bytes([12, 13]) + RETURN)):
        yield ('cdv_' + name, {'mm.pfa': make_mm_pfa(True, more_subrs={7: program})},
               ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
        yield ('ndv_' + name, {'mm.pfa': make_mm_pfa(True, more_subrs={6: program})},
               ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    for name, change in (
            ('left_in_blend', [(b'/UnderlineThickness [50 90] def', b'/Odd [(a) 90] def /ItalicAngle [1 2 3] def')]),
            ('left_in_private', [(b'/StdHW [[40 80]] def', b'/StdHW [[40]] def'), (b'/ForceBold [false true] def', b'/ForceBold [0 1] def')]),
            ('no_blend_map', [(b'/BlendDesignMap [[[200 0] [800 1]]] readonly def\n', b'')]),
            ('bad_positions', [(b'[[0] [1]]', b'[[0] [1] [2]]')]),
            ('not_mm', [(b'/WeightVector [1 0] def\n', b'')]),
            ('twice', [(b'/BlueShift 7 def', b'/BlueShift 7 def\n/BlueValues [-15 0 500 510] def')]),
            ('no_name', [(b'/FontName /SynthMM def\n', b'')])):
        yield (name, {'mm.pfa': make_mm_pfa(change=change)}, ['-a', '-w', '500', 'mm.pfa', '-o', 'out.pfa'], {})
    resources = {'d/mm.pfa': MM_PFA, 'd/x.upr': 'PS-Resources-1.0\nFontOutline\n.\nFontOutline\nSynthMM=mm.pfa\nGone=gone.pfa\n.\n'}
    for name, args in (('font', ['-w', '300', 'SynthMM']), ('instance', ['SynthMM_640']), ('gone', ['Gone']), ('unknown', ['Synth_3'])):
        yield ('psres_' + name, resources, ['-a', '-o', 'out.pfa'] + args, {'PSRESOURCEPATH': 'd'})
