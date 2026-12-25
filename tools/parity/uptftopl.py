"""upTFtoPL: what TFtoPL does, and Japanese metric files."""
import tftopl
from fonts import *


def cases():
    yield from tftopl.cases(True)
    for p in pick('tfm/p*tex*/**/*.tfm', 60) + pick('tfm/uptex*/**/*.tfm', 60):
        yield 'jfm-' + os.path.basename(p), {'f.tfm': read(p)}, ['f'], {}
        yield 'jfm-octal-' + os.path.basename(p), {'f.tfm': read(p)}, ['-charcode-format=octal', 'f'], {}
    for k in ('euc', 'jis', 'sjis', 'utf8', 'uptex', 'default', 'odd'):
        for f in ('min10', 'upjisr-h'):
            yield 'kanji-%s-%s' % (k, f), {}, ['-kanji=' + k, '-verbose', f, 'o'], {}
            yield 'env-%s-%s' % (k, f), {}, ['-verbose', f, 'o'], {'PTEX_KANJI_ENC': k}
    # JFM with a combining sequence whose base codepoint is < 32 (0x240003 -> U+0003 + U+309A), testing xchr '?'.
    import struct
    jfm_ctrl = struct.pack('>14H', 11, 2, 17, 2, 0, 1, 1, 1, 1, 1, 0, 0, 0, 0) + struct.pack('>2I', 0, 10 << 20) + struct.pack('>4B4B', 0, 0, 0, 0, 0, 3, 0x24, 1) + bytes(24)
    yield 'jfm-control-combining', {'f.tfm': jfm_ctrl}, ['f'], {}
