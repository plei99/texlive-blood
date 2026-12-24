"""PKtype: real PK fonts, synthetic packet variants, damaged files, and CLI options."""
import os, struct
from fonts import read, WEB
from run import ROOT

INPUTS = os.path.join(ROOT, 'build/agents/raster/inputs')


def make_pk(comment=b'test pk', ds=10 << 20, cs=0x12345678, hppp=545582, vppp=545582, body=b'', trail=b'\xf6\xf6'):
    return bytes([247, 89, len(comment)]) + comment + struct.pack('>iiii', ds, cs, hppp, vppp) + body + bytes([245]) + trail


def synthetic_pks():
    # Extended header (kind 4), bitmap dyn_f=14, specials xxx1/xxx2/yyy/nop, non-1:1 aspect
    sp = bytes([240, 3]) + b'abc' + bytes([241, 0, 2]) + b'XY' + bytes([244]) + struct.pack('>i', -42) + bytes([246])
    # Bitmap 4x3 (12 bits -> 2 bytes): 0b1010_0101, 0b1111_0000
    bm_short = bytes([14 * 16 + 0, 8 + 2, 65, 0, 0x10, 0x00, 5, 4, 3, 254, 2, 0xA5, 0xF0])
    # Extended char (kind 4, dyn_f 14)
    bm_ext = bytes([14 * 16 + 4]) + struct.pack('>HB', 13 + 2, 66) + bytes([0, 0x20, 0x00]) + struct.pack('>HHHhh', 8, 4, 3, -10, 12) + bytes([0xFF, 0x00])
    # Long char (kind 7, dyn_f 14, code 300, non-zero dy)
    bm_long = bytes([14 * 16 + 7]) + struct.pack('>iiiiiiiii', 28 + 2, 300, 0x12345, 655360, 131072, 4, 3, -3, 7) + bytes([0xAA, 0x50])
    # Empty char (0x0)
    empty_ch = bytes([14 * 16 + 0, 8, 32, 0, 0x10, 0x00, 4, 0, 0, 0, 0])
    # Packed char with repeat count (14 and 15) and large count (nybble 0)
    # 2x4 all-black: turn_on=1, dyn_f=7, count=8 -> (0*16+0)+7+1=8 -> nybbles 8,0 -> byte 0x80
    packed_ch = bytes([7 * 16 + 8, 8 + 1, 67, 0, 0x10, 0x00, 3, 2, 4, 0, 3, 0x80])
    yield 'syn-rich', make_pk(b'hi\x01\x7f!', hppp=545582, vppp=500000, body=sp + bm_short + bm_ext + bm_long + empty_ch + packed_ch)
    yield 'syn-bad-pre', b'\x00\x59\x00'
    yield 'syn-bad-id', b'\xf7\x58\x00'
    yield 'syn-bad-op', make_pk(body=bytes([250]))
    yield 'syn-bad-trail', make_pk(trail=bytes([246, 1]))
    yield 'syn-bad-len', make_pk(body=bytes([14 * 16 + 0, 8 + 5, 65, 0, 0x10, 0, 5, 4, 3, 0, 2, 0xA5, 0xF0]))
    yield 'syn-more-bits', make_pk(body=bytes([7 * 16 + 8, 8 + 1, 65, 0, 0x10, 0, 3, 2, 2, 0, 1, 0x50]))
    yield 'syn-dup-repeat', make_pk(body=bytes([7 * 16 + 8, 8 + 2, 65, 0, 0x10, 0, 3, 2, 4, 0, 3, 0xFF, 0x20]))


def cases():
    yield 'upstream-cmr10', {'cmr10.pk': read(os.path.join(WEB, 'tests/cmr10.pk'))}, ['cmr10.pk'], {}
    if os.path.isdir(INPUTS):
        for fn in sorted(os.listdir(INPUTS)):
            if fn.endswith('pk') and not fn.endswith('8000pk'):
                yield 'real-' + fn, {fn: read(os.path.join(INPUTS, fn))}, [fn], {}
    for name, data in synthetic_pks():
        yield name, {'t.pk': data}, ['t.pk'], {}
    for a in ([], ['a', 'b'], ['--help'], ['--version'], ['-bogus', 'x'], ['nosuch.pk']):
        yield 'args-' + '_'.join(a), {}, a, {}
