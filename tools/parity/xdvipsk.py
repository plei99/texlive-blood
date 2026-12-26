"""xdvipsk: extended dvips parity suite covering CLI options, DSC 3.0 / HiResBoundingBox /
DocumentSuppliedResources, Type 1 /GlyphNames2Unicode and built-in font_glyph_maps, glyph renaming
(in .enc, /Encoding, and encrypted /CharStrings), mapline/mapfile/g2umapline/g2umapfile/.g2u,
VTeX private specials (-Q), turbo EPS inclusion (-H), .xdvips.log (-g / -g0), all 7 Lua callbacks
(-L / xdvipsk.lua), OpenType/CID/TrueType/TTC fonts (-J1 / -J0 / -noToUnicode / LuaMap / enc=gid /
slant / extend / embolden / vertical pTeX), extended em:graph bitmap images (BMP, PCX, PNG, JPEG,
TIFF with color spaces, alpha, -W search, -I resize filters, damaged files), upstream dvipsk
testdata, specials, fonts, and damaged inputs."""
import os, re, struct, zlib
from dvips import Dvi, EPOCH, SP, SRC, UP, sample, specials
from fonts import DIST, damaged, read
from run import ROOT

PLAY = os.path.join(SRC, 'seetexk/tests/play.dvi')
CIDPRO_DIR = os.path.join(ROOT, 'vendor/build-ref/texk/xdvipsk')

MARVO_TTF = os.path.join(DIST, 'truetype/public/marvosym/marvosym.ttf')
CHESS_TTF = os.path.join(DIST, 'truetype/public/mpchess/mpchessfont.ttf')
TLWG_OTF = os.path.join(DIST, 'opentype/public/fonts-tlwg/TlwgMono.otf')
PAGELLA_OTF = os.path.join(DIST, 'opentype/public/tex-gyre/texgyrepagella-regular.otf')
HEROS_OTF = os.path.join(DIST, 'opentype/public/tex-gyre/texgyreheros-bolditalic.otf')
FA5_OTF = os.path.join(DIST, 'opentype/public/fontawesome5/FontAwesome5Brands-Regular-400.otf')
TEST_TTC = os.path.join(SRC, 'dvipdfm-x/tests/test.ttc')

IMG_BMP = os.path.join(SRC, 'dvipdfm-x/tests/image.bmp')
IMG_PNG = os.path.join(SRC, 'dvipdfm-x/tests/image.png')
IMG_PNG_G04 = os.path.join(ROOT, 'vendor/texlive-20260301-source/libs/libpng/libpng-src/contrib/pngsuite/basn0g04.png')
IMG_PNG_G16 = os.path.join(ROOT, 'vendor/texlive-20260301-source/libs/libpng/libpng-src/contrib/pngsuite/basn0g16.png')
IMG_PNG_C16 = os.path.join(ROOT, 'vendor/texlive-20260301-source/libs/libpng/libpng-src/contrib/pngsuite/basn2c16.png')
IMG_PNG_BROKEN_WIN = os.path.join(SRC, 'web2c/tests/lily-ledger-broken.png')
IMG_JPG_BASE = os.path.join(SRC, 'xdvipsk/thirdparty/libjpeg/libjpeg-src/testimg.jpg')
IMG_JPG_PROG = os.path.join(SRC, 'xdvipsk/thirdparty/libjpeg/libjpeg-src/testprog.jpg')
IMG_JPG_REAL = os.path.join(SRC, 'web2c/tests/1-4.jpg')

EPS_SIMPLE = (
    '%!PS-Adobe-2.0 EPSF-2.0\n'
    '%%BoundingBox: 0 0 100 50\n'
    '%%EndComments\n'
    '0 0 moveto 100 50 lineto stroke\n'
    '%%EOF\n'
)

EPS_DOS = (
    '%!PS-Adobe-2.0 EPSF-2.0\r\n'
    '%%BoundingBox: 10 20 110 70\r\n'
    '%%EndComments\r\n'
    '10 20 moveto 110 70 lineto stroke\r\n'
    '%%EOF\r\n'
)

CUSTOM_G2U = (
    '/GlyphNames2Unicode <<\n'
    '  /A <0042>\n'
    '  /B <0043 0044>\n'
    '>> def\n'
)

CUSTOM_LUA_MAP = (
    'return {\n'
    "  ['A'] = { 0x005A },\n"
    "  ['B'] = { 0x0058, 0x0059 },\n"
    '}\n'
)

OWN_MAP = 'mycmr CMR10 <cmr10.pfb\n'


def mask(b):
    """Mask elapsed wall-clock time line where faster Blood output may print 0.0s vs 0.1s."""
    return re.sub(rb'Processing time: [0-9]+\.[0-9]s', b'Processing time: X.Xs', b)


def math_dvi():
    """DVI using cmr10, cmmi10, cmsy10, cmex10, cmr7, cmmi7 (exercises font_glyph_maps)."""
    d = Dvi().page().down(30 * SP)
    d.font('cmr10').text('Hello+1').right(10 * SP)
    d.font('cmmi10').text('Ax').raw(b'\x0b').right(10 * SP)  # A, x, alpha
    d.font('cmsy10').raw(b'\x0f').right(10 * SP)            # bullet
    d.font('cmex10').raw(b'\x50').right(10 * SP)            # summationtext -> <2211FE01>
    d.font('cmr7').text('1=').right(5 * SP)
    d.font('cmmi7').text('in')
    return d.done()


def eufm_dvi():
    """DVI using eufm10 (Euler Fraktur, in font_glyph_maps with Unicode overrides & renaming)."""
    d = Dvi().page().down(30 * SP).font('eufm10').text('ABCabc')
    return d.done()


def otf_dvi(font_name, chars, specials_before=(), vert=False, kind=2):
    """Hand-built DVI setting Unicode/GID codes in an OpenType/TrueType font."""
    d = Dvi(kind=kind).page().down(30 * SP)
    if vert:
        d.raw(b'\xff\x01')  # pTeX dir=1 (vertical / tate)
    for sp in specials_before:
        d.special(sp)
    b = font_name.encode('latin-1')
    d.raw(bytes([243, 0]) + struct.pack('>IIIBB', 0, 10 * SP, 10 * SP, 0, len(b)) + b)
    d.raw(b'\xab')  # fnt_num_0
    for c in chars:
        if c < 128:
            d.raw(bytes([c]))
        elif c < 256:
            d.raw(bytes([128, c]))
        elif c < 65536:
            d.raw(bytes([129]) + struct.pack('>H', c))
        else:
            d.raw(bytes([131]) + struct.pack('>I', c))
    return d.done()


# ---- Minimal pure-Python bitmap image builders (BMP, PCX, PNG, TIFF) ----

def make_bmp(w, h, bpp, rows_top_down, palette=None, dpm=2835):
    pal = b''
    if palette is not None:
        pal = b''.join(bytes([b, g, r, 0]) for r, g, b in palette)
    stride = ((w * bpp + 31) // 32) * 4
    body = bytearray()
    for row in reversed(rows_top_down):
        body += row + b'\x00' * (stride - len(row))
    off = 14 + 40 + len(pal)
    fh = struct.pack('<2sIHHI', b'BM', off + len(body), 0, 0, off)
    ih = struct.pack('<IiiHHIIiiII', 40, w, h, 1, bpp, 0, len(body), dpm, dpm, len(palette) if palette else 0, 0)
    return fh + ih + pal + bytes(body)


def make_pcx(w, h, bpp, planes, scanlines, palette256=None):
    bpl = (w * bpp + 7) // 8
    if bpl % 2 == 1:
        bpl += 1
    hdr = bytearray(128)
    hdr[0], hdr[1], hdr[2], hdr[3] = 10, 5, 1, bpp
    struct.pack_into('<HHHH', hdr, 4, 0, 0, w - 1, h - 1)
    struct.pack_into('<HH', hdr, 12, 72, 72)
    hdr[65] = planes
    struct.pack_into('<H', hdr, 66, bpl)
    hdr[68] = 1
    body = bytearray()
    for row in scanlines:
        row_p = row + b'\x00' * (bpl * planes - len(row))
        for b in row_p:
            if b >= 0xC0:
                body.extend((0xC1, b))
            else:
                body.append(b)
    if palette256 is not None:
        body.append(0x0C)
        for r, g, b in palette256:
            body.extend((r, g, b))
    return bytes(hdr) + bytes(body)


def _png_chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)


def make_png(w, h, bit_depth, color_type, raw_rows, plte=None, trns=None, phys=None):
    out = bytearray(b'\x89PNG\r\n\x1a\n')
    out += _png_chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, bit_depth, color_type, 0, 0, 0))
    if phys is not None:
        out += _png_chunk(b'pHYs', struct.pack('>IIB', phys[0], phys[1], phys[2]))
    if plte is not None:
        out += _png_chunk(b'PLTE', b''.join(bytes(c) for c in plte))
    if trns is not None:
        out += _png_chunk(b'tRNS', trns)
    raw = b''.join(b'\x00' + r for r in raw_rows)
    out += _png_chunk(b'IDAT', zlib.compress(raw))
    out += _png_chunk(b'IEND', b'')
    return bytes(out)


def _packbits(data):
    out = bytearray()
    i = 0
    while i < len(data):
        n = min(128, len(data) - i)
        out.append(n - 1)
        out += data[i:i + n]
        i += n
    return bytes(out)


def _lzw_tiff(data):
    """Minimal MSB-first TIFF LZW encoder (clear code 256, EOI 257, 9-bit codes)."""
    bits, nbits, out = 0, 0, bytearray()

    def emit(code, width):
        nonlocal bits, nbits
        bits = (bits << width) | code
        nbits += width
        while nbits >= 8:
            nbits -= 8
            out.append((bits >> nbits) & 0xFF)

    emit(256, 9)
    for b in data:
        emit(b, 9)
    emit(257, 9)
    if nbits > 0:
        out.append((bits << (8 - nbits)) & 0xFF)
    return bytes(out)


def make_tiff(w, h, samples_per_pixel, bps_list, photo, raw_pixels, compression=1, extra_samples=None):
    if compression == 8:
        strip = zlib.compress(raw_pixels)
    elif compression == 32773:
        strip = _packbits(raw_pixels)
    elif compression == 5:
        strip = _lzw_tiff(raw_pixels)
    else:
        strip = raw_pixels

    entries = [
        (256, 4, 1, w),
        (257, 4, 1, h),
        (258, 3, len(bps_list), bps_list),
        (259, 3, 1, compression),
        (262, 3, 1, photo),
        (273, 4, 1, None),  # StripOffsets placeholder
        (277, 3, 1, samples_per_pixel),
        (278, 4, 1, h),
        (279, 4, 1, len(strip)),
    ]
    if extra_samples is not None:
        entries.append((338, 3, 1, extra_samples))
    entries.sort(key=lambda e: e[0])

    ifd_off = 8
    extra_off = ifd_off + 2 + len(entries) * 12 + 4
    extra = bytearray()
    ifd = bytearray(struct.pack('<H', len(entries)))
    strip_off_pos = None

    for tag, typ, cnt, val in entries:
        if tag == 273:
            strip_off_pos = len(ifd) + 8
            ifd += struct.pack('<HHII', tag, typ, cnt, 0)
        elif isinstance(val, (list, tuple)):
            if typ == 3 and len(val) == 1:
                ifd += struct.pack('<HHIHH', tag, typ, 1, val[0], 0)
            elif typ == 3 and len(val) == 2:
                ifd += struct.pack('<HHIHH', tag, typ, 2, val[0], val[1])
            else:
                off = extra_off + len(extra)
                for v in val:
                    extra += struct.pack('<H', v)
                ifd += struct.pack('<HHII', tag, typ, cnt, off)
        elif typ == 3:
            ifd += struct.pack('<HHIHH', tag, typ, cnt, val, 0)
        else:
            ifd += struct.pack('<HHII', tag, typ, cnt, val)
    ifd += struct.pack('<I', 0)
    strip_off = extra_off + len(extra)
    struct.pack_into('<I', ifd, strip_off_pos, strip_off)
    return b'II\x2a\x00' + struct.pack('<I', ifd_off) + bytes(ifd) + bytes(extra) + strip


# ---- Synthetic CID-keyed CFF & .dfont builders ----


def _cff_int(v):
    if -107 <= v <= 107:
        return bytes([v + 139])
    if 108 <= v <= 1131:
        v -= 108
        return bytes([(v >> 8) + 247, v & 255])
    if -1131 <= v <= -108:
        v = -v - 108
        return bytes([(v >> 8) + 251, v & 255])
    if -32768 <= v <= 32767:
        return b'\x1c' + struct.pack('>h', v)
    return b'\x1d' + struct.pack('>i', v)


def _cff_index(items):
    if not items:
        return struct.pack('>H', 0)
    off = 1
    offs = [1]
    for it in items:
        off += len(it)
        offs.append(off)
    if off < 256:
        osize, fmt = 1, 'B'
    elif off < 65536:
        osize, fmt = 2, '>H'
    else:
        osize, fmt = 4, '>I'
    out = bytearray(struct.pack('>HB', len(items), osize))
    for o in offs:
        out += struct.pack(fmt, o)
    for it in items:
        out += it
    return bytes(out)


def make_cid_cff_otf():
    """Minimal valid multi-FD CID-keyed CFF OpenType (.otf) with ROS, FDArray, FDSelect, and Charset."""
    strings = [b'TestReg', b'TestOrd', b'TestCID-FD0', b'TestCID-FD1']
    name_idx = _cff_index([b'TestCIDFont'])
    str_idx = _cff_index(strings)
    gsubr_idx = _cff_index([])
    cs0 = _cff_int(500) + bytes([14])
    cs1 = _cff_int(600) + _cff_int(50) + _cff_int(0) + bytes([21]) + _cff_int(500) + bytes([6]) + _cff_int(700) + bytes([7]) + _cff_int(-500) + bytes([6, 14])
    cs2 = _cff_int(650) + _cff_int(100) + _cff_int(0) + bytes([21]) + _cff_int(450) + bytes([6]) + _cff_int(650) + bytes([7]) + _cff_int(-450) + bytes([6, 14])
    cs_idx = _cff_index([cs0, cs1, cs2])
    charset = struct.pack('>BHH', 0, 1, 2)
    fdselect = bytes([0, 0, 0, 1])
    priv0 = _cff_int(500) + bytes([20]) + _cff_int(0) + bytes([21])
    priv1 = _cff_int(600) + bytes([20]) + _cff_int(0) + bytes([21])
    hdr = bytes([1, 0, 4, 4])
    cs_off = fd_arr_off = fd_sel_off = ch_off = p0_off = p1_off = 0
    for _ in range(5):
        fd0 = _cff_int(393) + bytes([12, 38]) + _cff_int(len(priv0)) + _cff_int(p0_off) + bytes([18])
        fd1 = _cff_int(394) + bytes([12, 38]) + _cff_int(len(priv1)) + _cff_int(p1_off) + bytes([18])
        fd_arr = _cff_index([fd0, fd1])
        top_dict = (
            _cff_int(391) + _cff_int(392) + _cff_int(0) + bytes([12, 30]) +
            _cff_int(3) + bytes([12, 34]) +
            _cff_int(0) + _cff_int(0) + _cff_int(650) + _cff_int(700) + bytes([5]) +
            _cff_int(ch_off) + bytes([15]) +
            _cff_int(cs_off) + bytes([17]) +
            _cff_int(fd_arr_off) + bytes([12, 36]) +
            _cff_int(fd_sel_off) + bytes([12, 37])
        )
        top_idx = _cff_index([top_dict])
        cur = len(hdr) + len(name_idx) + len(top_idx) + len(str_idx) + len(gsubr_idx)
        ch_off = cur; cur += len(charset)
        fd_sel_off = cur; cur += len(fdselect)
        cs_off = cur; cur += len(cs_idx)
        fd_arr_off = cur; cur += len(fd_arr)
        p0_off = cur; cur += len(priv0)
        p1_off = cur; cur += len(priv1)
    cff = hdr + name_idx + top_idx + str_idx + gsubr_idx + charset + fdselect + cs_idx + fd_arr + priv0 + priv1
    head = struct.pack('>IIiiHHQQhhhhHHhhh', 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0, 1000, 0, 0, 0, 0, 650, 700, 0, 8, 2, 0, 0)
    hhea = struct.pack('>IhhhHhhhhhhhhhhhH', 0x00010000, 800, -200, 0, 650, 0, 0, 650, 1, 0, 0, 0, 0, 0, 0, 0, 3)
    maxp = struct.pack('>IH', 0x00005000, 3)
    hmtx = struct.pack('>HhHhHh', 500, 0, 600, 50, 650, 100)
    sub4 = struct.pack('>HHHHHHH', 4, 32, 0, 4, 4, 1, 0) + struct.pack('>HH', 0x0042, 0xFFFF) + b'\x00\x00' + struct.pack('>HH', 0x0041, 0xFFFF) + struct.pack('>hh', 1 - 0x0041, 1) + struct.pack('>HH', 0, 0)
    cmap = struct.pack('>HH', 0, 1) + struct.pack('>HHI', 3, 1, 12) + sub4
    ps_b = b'TestCIDFont'
    name_tbl = struct.pack('>HHH', 0, 1, 18) + struct.pack('>HHHHHH', 1, 0, 0, 6, len(ps_b), 0) + ps_b
    post = struct.pack('>IiiI', 0x00030000, 0, -100, 50) + struct.pack('>IIIII', 0, 0, 0, 0, 0)
    tables = sorted([(b'CFF ', cff), (b'cmap', cmap), (b'head', head), (b'hhea', hhea), (b'hmtx', hmtx), (b'maxp', maxp), (b'name', name_tbl), (b'post', post)])
    n = len(tables)
    sfnt = bytearray(struct.pack('>4sHHHH', b'OTTO', n, 128, 3, max(0, n * 16 - 128)))
    off = 12 + n * 16
    body = bytearray()
    for tag, data in tables:
        padded = data + bytes((-len(data)) & 3)
        csum = 0
        for i in range(0, len(padded), 4):
            csum = (csum + struct.unpack('>I', padded[i:i + 4])[0]) & 0xFFFFFFFF
        sfnt += struct.pack('>4sIII', tag, csum, off, len(data))
        body += padded
        off += len(padded)
    return bytes(sfnt + body)


def make_dfont(sfnt_blobs):
    """Wraps one or more SFNT blobs in an Apple resource-fork .dfont container."""
    data_off = 256
    data = bytearray()
    res_offsets = []
    for blob in sfnt_blobs:
        res_offsets.append(len(data))
        data += struct.pack('>I', len(blob)) + blob
    data_len = len(data)
    map_off = data_off + data_len
    n = len(sfnt_blobs)
    type_list_off = 28
    ref_list_off = 10
    name_list_off = type_list_off + 2 + 8 + 12 * n
    rmap = bytearray(24) + struct.pack('>HH', type_list_off, name_list_off) + struct.pack('>H4sHH', 0, b'sfnt', n - 1, ref_list_off)
    for idx, roff in enumerate(res_offsets):
        rmap += struct.pack('>hhB', 128 + idx, -1, 0) + bytes([(roff >> 16) & 255, (roff >> 8) & 255, roff & 255]) + struct.pack('>I', 0)
    hdr = struct.pack('>IIII', data_off, map_off, data_len, len(rmap)) + bytes(240)
    return bytes(hdr + data + rmap)


# ---- Lua callback test scripts ----

LUA_CB_ALL = """
local log = {}
function after_prescan_callback(pages)
  table.insert(log, "prescan=" .. tostring(pages))
end
function process_stack_callback(page, cmd, x, y, dir)
  table.insert(log, string.format("stack:%d:%s:%d:%d:%d", page, cmd, x, y, dir))
end
function after_drawchar_callback(cid, cid_str, x, y, font, ch, ctype, ftype, bold)
  if ch == 72 or ch == 65 then
    return string.format("%% dc cid=%d font=%s ch=%d ctype=%d ftype=%d bold=%s", cid, font, ch, ctype, ftype, tostring(bold))
  end
end
function after_drawrule_callback(x, y, w, h, bpos, epos)
  return string.format("%% rule x=%d y=%d w=%d h=%d b=%d e=%d", x, y, w, h, bpos, epos)
end
function dvips_exit_callback(code)
  io.stderr:write("EXIT_CB:" .. tostring(code) .. ":" .. table.concat(log, ",") .. "\\n")
end
"""

LUA_CB_SPECIALS = """
function prescan_specials_callback(page, sp)
  if sp == "vtex:rewrite_pre" then
    return "ps:: % rewritten_pre"
  elseif sp == "vtex:drop_pre" then
    return ""
  end
  return sp
end
function scan_specials_callback(page, sp, x, y)
  if sp == "vtex:rewrite_scan" then
    return "ps:: % rewritten_scan_p" .. tostring(page)
  elseif sp == "vtex:drop_scan" then
    return ""
  end
  return sp
end
function after_drawrule_callback(x, y, w, h, bpos, epos)
  return string.format("%% rule %d,%d %dx%d %d..%d", x, y, w, h, bpos, epos)
end
function process_stack_callback(page, cmd, x, y, dir)
  -- exercise push/pop callback with no PS return
end
function after_prescan_callback(pages)
  io.stderr:write("PRESCAN_PAGES=" .. tostring(pages) .. "\\n")
end
function dvips_exit_callback(code)
  io.stderr:write("EXIT_CODE=" .. tostring(code) .. "\\n")
end
"""

LUA_CB_OTF = """
function after_drawchar_callback(cid, cid_str, x, y, font, ch, ctype, ftype, bold)
  return string.format("%% otf_cb cid=%d str=%s font=%s ch=%d ctype=%d ftype=%d bold=%s", cid, cid_str, font, ch, ctype, ftype, tostring(bold))
end
"""

LUA_CB_AUTOLOAD = """
function after_prescan_callback(pages)
  io.stderr:write("AUTOLOAD_OK:" .. tostring(#pages) .. "\\n")
end
"""


def cases():
    # ---- CLI / help / version / error paths ----
    yield 'cli-help', {}, ['--help'], EPOCH
    yield 'cli-version', {}, ['--version'], EPOCH
    yield 'cli-v', {}, ['-v'], EPOCH
    yield 'cli-question', {}, ['-?'], EPOCH
    yield 'cli-no-args', {}, [], EPOCH
    yield 'cli-missing', {}, ['nosuch.dvi'], EPOCH
    yield 'cli-missing-g0', {}, ['-g0', 'nosuch.dvi'], EPOCH
    yield 'cli-bad-opt', {}, ['-!'], EPOCH
    yield 'cli-same-output', {'doc.dvi': sample()}, ['-o', 'doc.dvi', 'doc.dvi'], EPOCH
    yield 'cli-second-input', {'a.dvi': sample(), 'b.dvi': sample()}, ['a.dvi', 'b.dvi'], EPOCH

    # ---- Core documents & options ----
    play_bytes = read(PLAY)
    yield 'play-default', {'play.dvi': play_bytes}, ['play.dvi'], EPOCH
    yield 'play-quiet-g0', {'play.dvi': play_bytes}, ['-q', '-g0', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-reverse-pp', {'play.dvi': play_bytes}, ['-r', '-pp', '11-15,28-30', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-landscape', {'play.dvi': play_bytes}, ['-t', 'landscape', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-papersize-T', {'play.dvi': play_bytes}, ['-T', '5in,7in', '-O', '0.5in,-0.25in', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-dpi-300', {'play.dvi': play_bytes}, ['-D', '300', '-Z', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-nocomments', {'play.dvi': play_bytes}, ['-N', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-enclose-ctrlD', {'play.dvi': play_bytes}, ['-s', '-F', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-title', {'play.dvi': play_bytes}, ['-title', 'My Title', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-separate', {'play.dvi': play_bytes}, ['-i', '-S', '5', '-o', 'sec.ps', 'play.dvi'], EPOCH
    yield 'play-stdout', {'play.dvi': play_bytes}, ['-q', '-o', '-', 'play.dvi'], EPOCH
    yield 'play-no-partial-j0', {'play.dvi': play_bytes}, ['-j0', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-Ppdf', {'play.dvi': play_bytes}, ['-Ppdf', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-odd-even', {'play.dvi': play_bytes}, ['-A', '-n', '3', '-o', 'out.ps', 'play.dvi'], EPOCH

    # ---- Math / font_glyph_maps / glyph renaming ----
    yield 'math-cm-suite', {'math.dvi': math_dvi()}, ['math.dvi'], EPOCH
    yield 'math-epsf', {'math.dvi': math_dvi()}, ['-E', '-o', 'math.eps', 'math.dvi'], EPOCH
    yield 'math-crop', {'math.dvi': math_dvi()}, ['-k', '-T', '6in,8in', '-o', 'out.ps', 'math.dvi'], EPOCH
    yield 'font-eufm10', {'eufm.dvi': eufm_dvi()}, ['eufm.dvi'], EPOCH

    # ---- xdvipsk-specific options ----
    yield 'opt-turbo-H', {'doc.dvi': specials('psfile=fig.eps'), 'fig.eps': EPS_SIMPLE}, ['-H', 'doc.dvi'], EPOCH
    yield 'opt-turbo-H-quiet', {'doc.dvi': specials('psfile=fig.eps'), 'fig.eps': EPS_SIMPLE}, ['-H', '-q', 'doc.dvi'], EPOCH
    yield 'opt-turbo-H0', {'doc.dvi': specials('psfile=fig.eps'), 'fig.eps': EPS_SIMPLE}, ['-H0', 'doc.dvi'], EPOCH
    yield 'opt-vtex-Q-on', {
        'doc.dvi': specials('mt:foo', 'vtex:bar', 'MC:baz', 'BMC:q', 'EMC:r')
    }, ['-Q', 'doc.dvi'], EPOCH
    yield 'opt-vtex-Q-off', {
        'doc.dvi': specials('mt:foo', 'vtex:bar', 'MC:baz', 'BMC:q', 'EMC:r')
    }, ['-Q0', 'doc.dvi'], EPOCH
    yield 'opt-resize-I-inline', {'doc.dvi': sample()}, ['-IRGB:t,CMYK:b', 'doc.dvi'], EPOCH
    yield 'opt-resize-I-sep', {'doc.dvi': sample()}, ['-I', 'RGB:t,CMYK:b', 'doc.dvi'], EPOCH
    yield 'opt-emsearch-W', {'doc.dvi': sample()}, ['-W', 'doc.dvi'], EPOCH
    yield 'opt-noToUnicode', {'doc.dvi': sample()}, ['-noToUnicode', '-J0', 'doc.dvi'], EPOCH

    # ---- xdvipsk-specific specials (mapline, mapfile, g2umapline, g2umapfile, .g2u) ----
    yield 'spec-g2umapline', {
        'doc.dvi': Dvi().page().down(30 * SP).special('g2umapline=A,0042').special('g2umapline=B,0043 0044').font('cmr10').text('ABC').done()
    }, ['doc.dvi'], EPOCH
    yield 'spec-g2umapfile-global', {
        'doc.dvi': Dvi().page().down(30 * SP).special('g2umapfile=my.lua').font('cmr10').text('ABC').done(),
        'my.lua': CUSTOM_LUA_MAP,
    }, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'spec-g2umapfile-pfb', {
        'doc.dvi': Dvi().page().down(30 * SP).special('g2umapfile=pfb:cmr10/my.lua').font('cmr10').text('ABC').done(),
        'my.lua': CUSTOM_LUA_MAP,
    }, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'spec-dot-g2u-file', {
        'doc.dvi': Dvi().page().down(30 * SP).font('cmr10').text('ABC').done(),
        'cmr10.g2u': CUSTOM_G2U,
    }, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'spec-mapline', {
        'doc.dvi': Dvi().page().down(30 * SP).special('mapline=mycmr CMR10 <cmr10.pfb').font('mycmr').text('Hello').done(),
        'mycmr.tfm': read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm')),
    }, ['doc.dvi'], {**EPOCH, 'TEXFONTS': '.:'}
    yield 'spec-mapfile', {
        'doc.dvi': Dvi().page().down(30 * SP).special('mapfile=own.map').font('mycmr').text('Hello').done(),
        'own.map': OWN_MAP,
        'mycmr.tfm': read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm')),
    }, ['doc.dvi'], {**EPOCH, 'TEXFONTS': '.:', 'TEXFONTMAPS': '.:'}

    # ---- Specials: color, EPS, tpic, emTeX, hyper ----
    yield 'spec-color-eps', {
        'doc.dvi': specials('background rgb 1 1 0.9', 'color push rgb 1 0 0', 'psfile=fig.eps hscale=50 vscale=50', 'color pop', 'psfile=dos.eps clip'),
        'fig.eps': EPS_SIMPLE,
        'dos.eps': EPS_DOS,
    }, ['doc.dvi'], EPOCH
    yield 'spec-tpic', {
        'doc.dvi': specials('pn 8', 'pa 0 0', 'pa 1000 500', 'pa 500 1000', 'sh 0.5', 'fp', 'ar 500 500 200 200 0 6.283'),
    }, ['doc.dvi'], EPOCH
    yield 'spec-emtex', {
        'doc.dvi': specials('em:linewidth 1pt', 'em:point 1', 'em:moveto', 'em:point 2', 'em:line 1,2,2pt', 'em:lineto'),
    }, ['doc.dvi'], EPOCH
    yield 'spec-hyper-z', {
        'doc.dvi': specials('html:<a name="top">', 'html:</a>', 'html:<a href="#top">', 'html:</a>'),
    }, ['-z', 'doc.dvi'], EPOCH
    yield 'spec-missing-fig', {
        'doc.dvi': specials('psfile=missing_fig.eps'),
    }, ['doc.dvi'], EPOCH

    # ---- All 7 Lua callbacks (-L, default xdvipsk.lua, errors) ----
    lua_doc = (
        Dvi().page().down(30 * SP)
        .push().font('cmr10').text('Hello').right(5 * SP).rule(4 * SP, 20 * SP).pop()
        .down(20 * SP).font('cmmi10').text('Ax')
        .done()
    )
    yield 'lua-all-callbacks', {'doc.dvi': lua_doc, 'cb.lua': LUA_CB_ALL}, ['-Lcb.lua', 'doc.dvi'], EPOCH
    lua_spec_doc = (
        Dvi().page().down(30 * SP)
        .push()
        .special('vtex:rewrite_pre').special('vtex:drop_pre')
        .special('vtex:rewrite_scan').special('vtex:drop_scan')
        .font('cmr10').text('Hi').rule(3 * SP, 12 * SP)
        .pop()
        .done()
    )
    yield 'lua-specials-rewrite-skip', {'doc.dvi': lua_spec_doc, 'spec.lua': LUA_CB_SPECIALS}, ['-Lspec.lua', 'doc.dvi'], EPOCH
    yield 'lua-autoload-default', {'doc.dvi': sample(), 'xdvipsk.lua': LUA_CB_AUTOLOAD}, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'lua-missing-script', {'doc.dvi': sample()}, ['-Lnosuch.lua', 'doc.dvi'], EPOCH
    yield 'lua-syntax-error', {'doc.dvi': sample(), 'bad.lua': 'function broken(\n'}, ['-Lbad.lua', 'doc.dvi'], EPOCH
    yield 'lua-runtime-error', {
        'doc.dvi': sample(),
        'err.lua': 'function after_prescan_callback(p) error("boom") end\n',
    }, ['-Lerr.lua', 'doc.dvi'], EPOCH

    # ---- OpenType & CID fonts (TrueType, CFF, TTC, subset/full, ToUnicode, LuaMap, enc=gid, vertical, transforms) ----
    otf_env = {**EPOCH, 'TEXPSHEADERS': '.:' + CIDPRO_DIR + ':'}

    ttf_map = 'marvosym\tMarVoSym\t>' + MARVO_TTF + '\n'
    ttf_doc = otf_dvi('marvosym', [0x41, 0x42, 0x43, 0x44])
    yield 'otf-ttf-j1', {'doc.dvi': ttf_doc, '.xdvipsk/doc.opentype.map': ttf_map}, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-ttf-j0', {'doc.dvi': ttf_doc, '.xdvipsk/doc.opentype.map': ttf_map}, ['-J0', 'doc.dvi'], otf_env

    chess_map = 'mpchess\tMPChessFont\t>' + CHESS_TTF + '\n'
    yield 'otf-ttf-chess-unicode', {
        'doc.dvi': otf_dvi('mpchess', [0x2654, 0x2655, 0x2656]),
        '.xdvipsk/doc.opentype.map': chess_map,
    }, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-ttf-missing-char', {
        'doc.dvi': otf_dvi('mpchess', [0x41, 0x42]),
        '.xdvipsk/doc.opentype.map': chess_map,
    }, ['-J1', 'doc.dvi'], otf_env

    tlwg_map = 'tlwgmono\tTlwgMono\t>' + TLWG_OTF + '\n'
    tlwg_doc = otf_dvi('tlwgmono', [0x41, 0x42, 0x43, 0x44, 0x61, 0x62])
    yield 'otf-cff-tlwg-j1', {'doc.dvi': tlwg_doc, '.xdvipsk/doc.opentype.map': tlwg_map}, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-cff-tlwg-j0', {'doc.dvi': tlwg_doc, '.xdvipsk/doc.opentype.map': tlwg_map}, ['-J0', 'doc.dvi'], otf_env
    yield 'otf-cff-noToUnicode', {'doc.dvi': tlwg_doc, '.xdvipsk/doc.opentype.map': tlwg_map}, ['-noToUnicode', 'doc.dvi'], otf_env

    pag_map = 'pagella\tTeXGyrePagella-Regular\t>' + PAGELLA_OTF + '\n'
    pag_chars = [ord(c) for c in 'Hello, World! 0123456789'] + [0x00E9, 0x03B1, 0x2014]
    pag_doc = otf_dvi('pagella', pag_chars)
    yield 'otf-cff-pagella-j1', {'doc.dvi': pag_doc, '.xdvipsk/doc.opentype.map': pag_map}, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-cff-pagella-j0', {'doc.dvi': pag_doc, '.xdvipsk/doc.opentype.map': pag_map}, ['-J0', 'doc.dvi'], otf_env

    her_map = 'herosbi\tTeXGyreHeros-BoldItalic\t>' + HEROS_OTF + '\n'
    yield 'otf-cff-herosbi-j1', {
        'doc.dvi': otf_dvi('herosbi', pag_chars),
        '.xdvipsk/doc.opentype.map': her_map,
    }, ['-J1', 'doc.dvi'], otf_env

    emb_name = 'tlwgmono;slant=0.2;extend=1.2;embolden=3'
    emb_map = emb_name + '\tTlwgMono\t>' + TLWG_OTF + '\n'
    emb_doc = otf_dvi(emb_name, [0x41, 0x42])
    yield 'otf-embolden-slant-extend', {'doc.dvi': emb_doc, '.xdvipsk/doc.opentype.map': emb_map}, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-lua-drawchar-cb', {
        'doc.dvi': emb_doc, '.xdvipsk/doc.opentype.map': emb_map, 'cb.lua': LUA_CB_OTF
    }, ['-Lcb.lua', '-J1', 'doc.dvi'], otf_env

    lm_map = 'tlwg_lm\tTlwgMono\ttlwg_enc\t>' + TLWG_OTF + '\n'
    enc_map = '10,34,0041\n11,35,00420043\n12,36,0043\n'
    yield 'otf-luamap-enc', {
        'doc.dvi': otf_dvi('tlwg_lm', [10, 11, 12]),
        '.xdvipsk/doc.opentype.map': lm_map,
        '.xdvipsk/tlwg_enc.encodings.map': enc_map,
    }, ['-J1', 'doc.dvi'], otf_env

    gid_map = 'tlwg_gv\tTlwgMono\ttlwg_gv\t>' + TLWG_OTF + '\n'
    yield 'otf-enc-gid', {
        'doc.dvi': otf_dvi('tlwg_gv', [34, 35, 36], specials_before=['vtex:settings.xdvipsk.opentype={enc=gid}']),
        '.xdvipsk/doc.opentype.map': gid_map,
    }, ['-Q', '-J1', 'doc.dvi'], otf_env

    ttc_map = 'myttc0\tTestTTC0\t>' + TEST_TTC + '(0)\nmyttc1\tTestTTC1\t>' + TEST_TTC + '(1)\n'
    yield 'otf-ttc-idx0', {'doc.dvi': otf_dvi('myttc0', [0x41, 0x42]), '.xdvipsk/doc.opentype.map': ttc_map}, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-ttc-idx1', {'doc.dvi': otf_dvi('myttc1', [0x41, 0x42]), '.xdvipsk/doc.opentype.map': ttc_map}, ['-J1', 'doc.dvi'], otf_env

    yield 'otf-vertical-ptex', {
        'doc.dvi': otf_dvi('tlwgmono', [0x41, 0x42], vert=True, kind=3),
        '.xdvipsk/doc.opentype.map': tlwg_map,
    }, ['-J1', 'doc.dvi'], otf_env

    # ---- Extended em:graph bitmap image formats (BMP, PCX, PNG, JPEG, TIFF, alpha, -I, -W, damaged) ----
    pal4 = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)] + [(i * 16, i * 16, i * 16) for i in range(12)]
    pal256_color = [(i, (i * 3) & 255, (255 - i)) for i in range(256)]
    pal256_gray = [(i, i, i) for i in range(256)]

    bmp_bw = make_bmp(8, 4, 1, [b'\xaa', b'\x55', b'\xf0', b'\x0f'], [(0, 0, 0), (255, 255, 255)])
    bmp_pal4 = make_bmp(4, 4, 4, [bytes([0x01, 0x23]), bytes([0x12, 0x30]), bytes([0x23, 0x01]), bytes([0x30, 0x12])], pal4)
    bmp_pal8 = make_bmp(4, 4, 8, [bytes([10, 40, 80, 120])] * 4, pal256_color)
    bmp_gray8 = make_bmp(4, 4, 8, [bytes([0, 64, 128, 255])] * 4, pal256_gray)
    bmp_rgb24 = make_bmp(4, 4, 24, [bytes([10, 20, 200, 40, 180, 30, 220, 50, 60, 100, 110, 120])] * 4)
    bmp_rgba32 = make_bmp(2, 2, 32, [bytes([0, 0, 255, 128, 0, 255, 0, 255]), bytes([255, 0, 0, 0, 100, 150, 200, 200])])

    yield 'img-bmp-1bit-bw', {'doc.dvi': specials('em:graph bw.bmp'), 'bw.bmp': bmp_bw}, ['doc.dvi'], EPOCH
    yield 'img-bmp-4bit-pal', {'doc.dvi': specials('em:graph pal4.bmp'), 'pal4.bmp': bmp_pal4}, ['doc.dvi'], EPOCH
    yield 'img-bmp-8bit-pal', {'doc.dvi': specials('em:graph pal8.bmp'), 'pal8.bmp': bmp_pal8}, ['doc.dvi'], EPOCH
    yield 'img-bmp-8bit-gray', {'doc.dvi': specials('em:graph gray8.bmp'), 'gray8.bmp': bmp_gray8}, ['doc.dvi'], EPOCH
    yield 'img-bmp-24bit-rgb', {'doc.dvi': specials('em:graph rgb24.bmp'), 'rgb24.bmp': bmp_rgb24}, ['doc.dvi'], EPOCH
    yield 'img-bmp-32bit-rgba', {'doc.dvi': specials('em:graph rgba32.bmp'), 'rgba32.bmp': bmp_rgba32}, ['doc.dvi'], EPOCH
    yield 'img-bmp-real', {'doc.dvi': specials('em:graph image.bmp'), 'image.bmp': read(IMG_BMP)}, ['doc.dvi'], EPOCH

    pcx_pal8 = make_pcx(4, 4, 8, 1, [bytes([10, 40, 80, 120])] * 4, pal256_color)
    pcx_rgb24 = make_pcx(4, 4, 8, 3, [bytes([200, 30, 60, 120, 20, 180, 50, 110, 10, 40, 220, 100])] * 4)
    yield 'img-pcx-8bit-pal', {'doc.dvi': specials('em:graph pal8.pcx'), 'pal8.pcx': pcx_pal8}, ['doc.dvi'], EPOCH
    yield 'img-pcx-24bit-rgb', {'doc.dvi': specials('em:graph rgb24.pcx'), 'rgb24.pcx': pcx_rgb24}, ['doc.dvi'], EPOCH

    png_gray1 = make_png(8, 4, 1, 0, [b'\xaa', b'\x55', b'\xf0', b'\x0f'])
    png_gray8_phys = make_png(4, 4, 8, 0, [bytes([0, 85, 170, 255])] * 4, phys=(11811, 11811, 1))
    png_pal8 = make_png(4, 4, 8, 3, [bytes([0, 1, 2, 3])] * 4, plte=[(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)])
    png_rgb = make_png(4, 4, 8, 2, [bytes([200, 20, 10, 30, 180, 40, 60, 50, 220, 120, 110, 100])] * 4)
    png_rgba = make_png(2, 2, 8, 6, [bytes([255, 0, 0, 128, 0, 255, 0, 255]), bytes([0, 0, 255, 0, 200, 150, 100, 200])])
    png_ga = make_png(2, 2, 8, 4, [bytes([0, 128, 128, 255]), bytes([64, 0, 200, 200])])
    png_rgb_trns = make_png(2, 2, 8, 2, [bytes([10, 20, 30, 40, 50, 60]), bytes([70, 80, 90, 10, 20, 30])], trns=struct.pack('>HHH', 10, 20, 30))

    yield 'img-png-1bit-gray', {'doc.dvi': specials('em:graph gray1.png'), 'gray1.png': png_gray1}, ['doc.dvi'], EPOCH
    yield 'img-png-8bit-gray-phys', {'doc.dvi': specials('em:graph gray8.png'), 'gray8.png': png_gray8_phys}, ['doc.dvi'], EPOCH
    yield 'img-png-8bit-pal', {'doc.dvi': specials('em:graph pal8.png'), 'pal8.png': png_pal8}, ['doc.dvi'], EPOCH
    yield 'img-png-rgb', {'doc.dvi': specials('em:graph rgb.png'), 'rgb.png': png_rgb}, ['doc.dvi'], EPOCH
    yield 'img-png-rgba-alpha', {'doc.dvi': specials('em:graph rgba.png'), 'rgba.png': png_rgba}, ['doc.dvi'], EPOCH
    yield 'img-png-ga-alpha', {'doc.dvi': specials('em:graph ga.png'), 'ga.png': png_ga}, ['doc.dvi'], EPOCH
    yield 'img-png-rgb-trns', {'doc.dvi': specials('em:graph trns.png'), 'trns.png': png_rgb_trns}, ['doc.dvi'], EPOCH
    yield 'img-png-real', {'doc.dvi': specials('em:graph image.png'), 'image.png': read(IMG_PNG)}, ['doc.dvi'], EPOCH
    yield 'img-png-4bit-gamma', {'doc.dvi': specials('em:graph basn0g04.png'), 'basn0g04.png': read(IMG_PNG_G04)}, ['doc.dvi'], EPOCH
    yield 'img-png-16bit-gray', {'doc.dvi': specials('em:graph basn0g16.png'), 'basn0g16.png': read(IMG_PNG_G16)}, ['doc.dvi'], EPOCH
    yield 'img-png-16bit-rgb', {'doc.dvi': specials('em:graph basn2c16.png'), 'basn2c16.png': read(IMG_PNG_C16)}, ['doc.dvi'], EPOCH
    yield 'img-png-broken-zlib-win', {'doc.dvi': specials('em:graph broken.png'), 'broken.png': read(IMG_PNG_BROKEN_WIN)}, ['doc.dvi'], EPOCH

    yield 'img-jpg-baseline-420', {'doc.dvi': specials('em:graph testimg.jpg'), 'testimg.jpg': read(IMG_JPG_BASE)}, ['doc.dvi'], EPOCH
    yield 'img-jpg-progressive-420', {'doc.dvi': specials('em:graph testprog.jpg'), 'testprog.jpg': read(IMG_JPG_PROG)}, ['doc.dvi'], EPOCH
    yield 'img-jpg-real', {'doc.dvi': specials('em:graph photo.jpg'), 'photo.jpg': read(IMG_JPG_REAL)}, ['doc.dvi'], EPOCH

    tif_rgb_px = bytes([200, 20, 10, 30, 180, 40, 60, 50, 220, 120, 110, 100]) * 4
    tif_rgb = make_tiff(4, 4, 3, [8, 8, 8], 2, tif_rgb_px, compression=1)
    tif_gray_deflate = make_tiff(4, 4, 1, [8], 1, bytes([0, 64, 128, 255]) * 4, compression=8)
    tif_rgb_packbits = make_tiff(4, 4, 3, [8, 8, 8], 2, tif_rgb_px, compression=32773)
    tif_rgb_lzw = make_tiff(4, 4, 3, [8, 8, 8], 2, tif_rgb_px, compression=5)
    tif_rgba = make_tiff(2, 2, 4, [8, 8, 8, 8], 2, bytes([255, 0, 0, 128, 0, 255, 0, 255, 0, 0, 255, 0, 200, 150, 100, 200]), compression=1, extra_samples=2)
    tif_cmyk = make_tiff(2, 2, 4, [8, 8, 8, 8], 5, bytes([0, 255, 255, 0, 255, 0, 255, 0, 255, 255, 0, 0, 10, 20, 30, 40]), compression=1)
    tif_bw_minwhite = make_tiff(8, 4, 1, [1], 0, b'\xaa\x55\xf0\x0f', compression=1)

    yield 'img-tif-rgb', {'doc.dvi': specials('em:graph rgb.tif'), 'rgb.tif': tif_rgb}, ['doc.dvi'], EPOCH
    yield 'img-tif-gray-deflate', {'doc.dvi': specials('em:graph gray.tif'), 'gray.tif': tif_gray_deflate}, ['doc.dvi'], EPOCH
    yield 'img-tif-rgb-packbits', {'doc.dvi': specials('em:graph pb.tif'), 'pb.tif': tif_rgb_packbits}, ['doc.dvi'], EPOCH
    yield 'img-tif-rgb-lzw', {'doc.dvi': specials('em:graph lzw.tif'), 'lzw.tif': tif_rgb_lzw}, ['doc.dvi'], EPOCH
    yield 'img-tif-rgba-alpha', {'doc.dvi': specials('em:graph rgba.tif'), 'rgba.tif': tif_rgba}, ['doc.dvi'], EPOCH
    yield 'img-tif-cmyk', {'doc.dvi': specials('em:graph cmyk.tif'), 'cmyk.tif': tif_cmyk}, ['doc.dvi'], EPOCH
    yield 'img-tif-1bit-minwhite', {'doc.dvi': specials('em:graph bw.tif'), 'bw.tif': tif_bw_minwhite}, ['doc.dvi'], EPOCH

    # Resize filters (-I) for all 7 filters: r (resample), b (box), t (bicubic), B (bilinear), m (bspline), l (lanczos3), c (catmullrom)
    resize_bmp = read(IMG_BMP)
    for flt in ('r', 'b', 't', 'B', 'm', 'l', 'c'):
        yield 'img-resize-' + flt, {
            'doc.dvi': specials('em:graph box.bmp,0.3in,0.2in'),
            'box.bmp': resize_bmp,
        }, ['-IRGB:' + flt, 'doc.dvi'], EPOCH

    # Synthetic linear-gradient 8x8 RGB BMP exercising exact .5 FMA contraction in -I (B, m, l)
    lin_rows = [bytes(v for x in range(8) for v in (y * 30, x * 30, (x + y) * 15)) for y in range(8)]
    lin_bmp = make_bmp(8, 8, 24, lin_rows)
    for flt in ('B', 'm', 'l'):
        yield 'img-resize-fma-' + flt, {
            'doc.dvi': specials('em:graph lin.bmp,7pt,7pt', 'em:graph lin.bmp,9pt,8pt'),
            'lin.bmp': lin_bmp,
        }, ['-I' + flt, 'doc.dvi'], EPOCH

    # PUA duplicate handling in .tounicode, CID-keyed CFF, .dfont (index 0, index 1, unmapped->?), and .enc aliasing
    fa5_map = 'fa5\tFontAwesome5Brands-Regular\t>' + FA5_OTF + '\n'
    yield 'otf-pua-tounicode', {
        'doc.dvi': otf_dvi('fa5', [0xF099, 0xF09A, 0xF09B, 0xF179]),
        '.xdvipsk/doc.opentype.map': fa5_map,
    }, ['-J1', 'doc.dvi'], otf_env

    cid_cff_bytes = make_cid_cff_otf()
    cid_cff_map = 'testcid\tTestCIDFont\t>./testcid.otf\n'
    cid_cff_doc = otf_dvi('testcid', [0x41, 0x42])
    yield 'otf-cid-cff-j1', {'doc.dvi': cid_cff_doc, 'testcid.otf': cid_cff_bytes, '.xdvipsk/doc.opentype.map': cid_cff_map}, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-cid-cff-j0', {'doc.dvi': cid_cff_doc, 'testcid.otf': cid_cff_bytes, '.xdvipsk/doc.opentype.map': cid_cff_map}, ['-J0', 'doc.dvi'], otf_env

    dfont_bytes = make_dfont([read(MARVO_TTF), read(CHESS_TTF)])
    yield 'otf-dfont-idx0', {
        'doc.dvi': otf_dvi('df0', [0x41, 0x42]),
        'test.dfont': dfont_bytes,
        '.xdvipsk/doc.opentype.map': 'df0\tDF0\t>./test.dfont\n',
    }, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-dfont-idx1', {
        'doc.dvi': otf_dvi('df1', [0x2654, 0x2655]),
        'test.dfont': dfont_bytes,
        '.xdvipsk/doc.opentype.map': 'df1\tDF1\t>./test.dfont(1)\n',
    }, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-dfont-unmapped-fallback', {
        'doc.dvi': otf_dvi('df0', [0x2654, 0x2655]),
        'test.dfont': dfont_bytes,
        '.xdvipsk/doc.opentype.map': 'df0\tDF0\t>./test.dfont\n',
    }, ['-J1', 'doc.dvi'], otf_env

    enc_alias_doc = Dvi().page().down(30 * SP).font('ec-lmr10').text('Hello').down(20 * SP).font('ec-lmtk10').text('World').done()
    yield 'enc-alias-lm', {'doc.dvi': enc_alias_doc}, ['doc.dvi'], EPOCH

    # Extended em:graph search (-W: replaces missing/unknown extension with .png/.bmp/etc.)
    yield 'img-ext-search-W', {
        'doc.dvi': specials('em:graph subpic.missing'),
        'subpic.png': png_rgb,
    }, ['-W', 'doc.dvi'], EPOCH

    # Damaged, unknown, and missing images
    yield 'img-damaged-png', {'doc.dvi': specials('em:graph bad.png'), 'bad.png': b'\x89PNG\r\n\x1a\nBADDATA'}, ['doc.dvi'], EPOCH
    yield 'img-damaged-jpg', {'doc.dvi': specials('em:graph bad.jpg'), 'bad.jpg': b'\xff\xd8\xff\xe0BAD'}, ['doc.dvi'], EPOCH
    yield 'img-damaged-tif', {'doc.dvi': specials('em:graph bad.tif'), 'bad.tif': make_tiff(4, 4, 3, [12, 12, 12], 2, b'\x00' * 72)}, ['doc.dvi'], EPOCH
    yield 'img-damaged-bmp', {'doc.dvi': specials('em:graph bad.bmp'), 'bad.bmp': b'BM\x10\x00\x00\x00SHORT'}, ['doc.dvi'], EPOCH
    yield 'img-unknown-fmt', {'doc.dvi': specials('em:graph unk.dat'), 'unk.dat': b'NOT_AN_IMAGE_FILE'}, ['doc.dvi'], EPOCH
    yield 'img-missing-file', {'doc.dvi': specials('em:graph no_such_img.png')}, ['doc.dvi'], EPOCH

    # ---- Upstream dvipsk testdata (all .dvi files, copied into test dir) ----
    up_data = {n: read(os.path.join(UP, n)) for n in os.listdir(UP) if os.path.isfile(os.path.join(UP, n))}
    here = {**EPOCH, 'TEXFONTS': '.:', 'VFFONTS': '.:', 'TEXPSHEADERS': '.:', 'TEXPICTS': '.', 'ENCFONTS': '.:', 'TEXFONTMAPS': '.:'}
    for n in sorted(up_data):
        if not n.endswith('.dvi'):
            continue
        aux = {k: v for k, v in up_data.items() if not k.endswith(('.tex', '.xps', '.ps')) or k in ('config.ps',)}
        yield 'upstream-' + n, aux, ['-o', 'out.ps', n], here
        if not n.startswith('overflow') and n != 'intoverflow.dvi':
            yield 'upstream-sys-' + n, {n: up_data[n]}, ['-o', 'out.ps', n], EPOCH

    # ---- Damaged / truncated DVI inputs ----
    small = math_dvi()
    for cut in (0, 1, 14, 30, len(small) // 2):
        yield 'cut-%d' % cut, {'doc.dvi': small[:cut]}, ['doc.dvi'], EPOCH
    for i, b in enumerate(damaged(small, 7, 15)):
        yield 'damaged-%d' % i, {'doc.dvi': b}, ['doc.dvi'], EPOCH
    # Regression: bad bop on parse_maps pass fails before printing `'comment' -> out.ps`
    yield 'bad-bop-before-comment', {'doc.dvi': small[:22] + b'\x00' + small[23:]}, ['doc.dvi'], EPOCH
    # Regressions: damaged opentype.map (high byte, missing file, >32-bit TTC index), Lua g2u errors, truncated BMPs
    yield 'otf-map-no-file', {
        'doc.dvi': otf_dvi('df0', [0x41]),
        '.xdvipsk/doc.opentype.map': 'df0\tDF0\t>./missing.badext\n',
    }, ['-J1', 'doc.dvi'], otf_env
    yield 'otf-map-highbyte-and-idxwrap', {
        'doc.dvi': otf_dvi('df1', [0x2654]),
        'test.dfont': dfont_bytes,
        '.xdvipsk/doc.opentype.map': b'df1\tDF1\t>./test.dfont(21474836481)\xf4junk\n',
    }, ['-J1', 'doc.dvi'], otf_env
    yield 'g2umapline-bad-lua', {
        'doc.dvi': specials('g2umapline=A,0041BAD'),
    }, ['doc.dvi'], EPOCH
    yield 'g2umapfile-bad-lua', {
        'doc.dvi': specials('g2umapfile=bad.lua'),
        'bad.lua': b'return { [ broken\n',
    }, ['doc.dvi'], EPOCH
    yield 'img-bmp-4bit-trunc', {
        'doc.dvi': specials('em:graph pal4.bmp'),
        'pal4.bmp': make_bmp(4, 4, 4, [b'\x01\x23'] * 4, palette=[(255, 0, 0)] * 16)[:-2],
    }, ['doc.dvi'], EPOCH
    yield 'img-bmp-24bit-trunc', {
        'doc.dvi': specials('em:graph rgb.bmp'),
        'rgb.bmp': lin_bmp[:-4],
    }, ['doc.dvi'], EPOCH
