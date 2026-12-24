import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def make_synth_font(w=16, h=16, nchars=64, transposed=False, inverted=False):
    row_bytes = (w + 7) // 8
    bm_size = row_bytes * h
    bm = bytearray()
    for c in range(nchars):
        for y in range(h):
            for bx in range(row_bytes):
                bm.append(((c * 37 + y * 13 + bx * 7) ^ 0x5A) & 0xFF)
    kw = ''
    if transposed:
        kw += ' sideways'
    if inverted:
        kw += ' inverted'
    hbf = f"""HBF_START_FONT 1.0
HBF_CODE_SCHEME Big5
FONT -test-song-medium-r-normal--{h}-{h*10}-75-75-c-{w*10}-big5-0
SIZE {h} 75 75
HBF_BITMAP_BOUNDING_BOX {w} {h} 0 -2
FONTBOUNDINGBOX {w} {h} 0 -2
STARTPROPERTIES 1
FONT_ASCENT 14
ENDPROPERTIES
CHARS {nchars}
HBF_START_BYTE_2_RANGES 1
HBF_BYTE_2_RANGE 0x40-0x7E
HBF_END_BYTE_2_RANGES
HBF_START_CODE_RANGES 1
HBF_CODE_RANGE 0xA140-0xA1{0x40 + nchars - 1:02X} test.bm 0{kw}
HBF_END_CODE_RANGES
HBF_END_FONT
""".encode()
    return hbf, bytes(bm)

def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('no_args', {}, [], {})
    yield ('t_no_arg', {}, ['-t'], {})
    yield ('t_short', {}, ['-t', 'ab'], {})
    yield ('missing_cfg', {}, ['nosuch.cfg'], {})

    hbf, bm = make_synth_font(16, 16, 40)
    cfg_basic = b"""hbf_header test.hbf
output_name tfont
nmb_files 1
dpi_x 300
mag_x 1.0
design_size 10.0
comment Test comment
coding CJK coding
checksum 0x12345678
job_extension .cmd
"""
    files = {'test.hbf': hbf, 'test.bm': bm, 'tfont.cfg': cfg_basic}
    yield ('basic_cfg', files, ['tfont.cfg'], {})
    yield ('basic_quiet', files, ['-q', 'tfont'], {})
    yield ('basic_no_pl', files, ['-p', 'tfont.cfg'], {})
    yield ('basic_no_gf', files, ['-g', 'tfont.cfg'], {})
    yield ('test_mode', files, ['-t', 'tfont01'], {})
    yield ('test_mode_q', files, ['-t', '-q', 'tfont01'], {})
    yield ('mf_like_300', files, ['tfont01', '300'], {})
    yield ('mf_like_scale', files, ['tfont01', '600', '1.2'], {})
    yield ('mf_like_yres', files, ['tfont01', '600', '300'], {})
    yield ('mf_like_noext', files, ['-n', 'tfont01', '300'], {})
    yield ('mf_like_bad_res', files, ['tfont01', '10'], {})
    yield ('mf_like_bad_sub', files, ['tfont99', '300'], {})

    cfg_slant = cfg_basic + b"slant 0.25\nmag_x 1.5\nmag_y 1.25\nofm_file yes\nthreshold 100\n"
    yield ('slant_scale_ofm', {'test.hbf': hbf, 'test.bm': bm, 'ts.cfg': cfg_slant}, ['ts.cfg'], {})

    cfg_rot = cfg_basic + b"rotation yes\nmag_x 1.2\n"
    yield ('rotation', {'test.hbf': hbf, 'test.bm': bm, 'tr.cfg': cfg_rot}, ['tr.cfg'], {})

    hbf_inv, bm_inv = make_synth_font(16, 16, 20, transposed=True, inverted=True)
    yield ('transposed_inverted', {'test.hbf': hbf_inv, 'test.bm': bm_inv, 'tfont.cfg': cfg_basic}, ['tfont.cfg'], {})

    cfg_uni = b"""hbf_header test.hbf
output_name ufont
unicode yes
nmb_files 1
min_char 0xA140
"""
    yield ('unicode_mode', {'test.hbf': hbf, 'test.bm': bm, 'ufont.cfg': cfg_uni}, ['ufont.cfg'], {})
    yield ('unicode_mf', {'test.hbf': hbf, 'test.bm': bm, 'ufont.cfg': cfg_uni}, ['ufonta1', '300'], {})

    cfg_env = b"""hbf_header ${MYHBF}
output_name $MYOUT
"""
    yield ('env_expand', {'test.hbf': hbf, 'test.bm': bm, 'e.cfg': cfg_env}, ['e.cfg'], {'MYHBF': 'test.hbf', 'MYOUT': 'efont'})
