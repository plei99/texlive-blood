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
