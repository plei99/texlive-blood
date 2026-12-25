"""Mendex parity suite: upstream tests (mendex, pprec, nest, encode), options, Japanese encodings, errors, and big inputs."""
import os
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/mendexk/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


JP_IDX = (
    '\\indexentry{あいう}{1}\n'
    '\\indexentry{アイウ}{2}\n'
    '\\indexentry{かきく}{3}\n'
    '\\indexentry{カー}{4}\n'
    '\\indexentry{がぎぐ}{5}\n'
    '\\indexentry{さしす}{6}\n'
    '\\indexentry{漢字@かんじ}{7}\n'
    '\\indexentry{漢字@かんじ!項目@こうもく}{8}\n'
    '\\indexentry{漢字@かんじ!項目@こうもく!詳細@しょうさい}{9}\n'
    '\\indexentry{ＡＢＣ}{10}\n'
    '\\indexentry{abc}{11}\n'
    '\\indexentry{１２３}{12}\n'
    '\\indexentry{!sym}{13}\n'
)


def cases():
    # Help & version
    yield 'opt-help', {}, ['--help'], {}
    yield 'opt-version', {}, ['--version'], {}
    yield 'opt-version-euc', {}, ['-E', '-I', 'euc', '--version'], {}
    yield 'opt-version-sjis', {}, ['-S', '--version'], {}
    yield 'opt-version-jis', {}, ['-J', '--version'], {}
    yield 'opt-unknown', {}, ['-Z'], {}

    # Upstream mendex.test
    yield 'upstream-sample', {'sample.idx': read(os.path.join(TESTS, 'sample.idx'))}, ['sample.idx', '-o', 'sample.ind', '-t', 'sample.ilg'], {}
    yield 'upstream-foo', {'foo.idx': read(os.path.join(TESTS, 'foo.idx'))}, ['foo.idx', '-o', 'foo.ind', '-t', 'foo.ilg'], {}
    uni_files = {
        'uni.idx': read(os.path.join(TESTS, 'uni.idx')),
        'uni.dict': read(os.path.join(TESTS, 'uni.dict')),
        'uni.ist': read(os.path.join(TESTS, 'uni.ist')),
        'uni1.ist': read(os.path.join(TESTS, 'uni1.ist')),
        'uni2.ist': read(os.path.join(TESTS, 'uni2.ist')),
    }
    yield 'upstream-uni', uni_files, ['-U', '-d', 'uni.dict', '-s', 'uni.ist', 'uni.idx', '-o', 'uni.ind', '-t', 'uni.ilg'], {}
    yield 'upstream-uni-2sty', uni_files, ['-U', '-d', 'uni.dict', '-s', 'uni1.ist', '-s', 'uni2.ist', 'uni.idx', '-o', 'uni.ind', '-t', 'uni.ilg'], {}
    yield 'upstream-uni-env', uni_files, ['-U', '-d', 'uni.dict', '-s', 'uni.ist', 'uni.idx'], {'INDEXSTYLE': '.', 'INDEXDICTIONARY': '.'}
    yield 'upstream-tort', {'tort.idx': read(os.path.join(TESTS, 'tort.idx'))}, ['tort.idx'], {}
    yield 'upstream-tortW', {'tortW.idx': read(os.path.join(TESTS, 'tortW.idx'))}, ['tortW.idx'], {}
    head1 = read(os.path.join(TESTS, 'head1.ist'))
    yield 'upstream-tort-head1', {'tort.idx': read(os.path.join(TESTS, 'tort.idx')), 'head1.ist': head1}, ['tort.idx', '-s', 'head1.ist'], {}
    yield 'upstream-tortW-head1', {'tortW.idx': read(os.path.join(TESTS, 'tortW.idx')), 'head1.ist': head1}, ['tortW.idx', '-s', 'head1.ist'], {}

    # Upstream pprec.test
    range_idx = read(os.path.join(TESTS, 'range.idx'))
    for n in (1, 2, 3, 4):
        yield 'upstream-range%d' % n, {'range.idx': range_idx, 's.ist': read(os.path.join(TESTS, 'range%d.ist' % n))}, ['-s', 's.ist', 'range.idx'], {}
    for sfx, nums in (('A', (0, 1, 2)), ('B', (0, 3, 4))):
        idx = read(os.path.join(TESTS, 'pprec%s.idx' % sfx))
        for n in nums:
            yield 'upstream-pprec%s-%d' % (sfx, n), {'p.idx': idx, 's.ist': read(os.path.join(TESTS, 'pprec%d.ist' % n))}, ['-s', 's.ist', 'p.idx'], {}
    for sfx, nums in (('A', (5, 6)), ('B', (5, 6, 7)), ('C', (5,)), ('D', (5, 6, 7))):
        idx = read(os.path.join(TESTS, 'romalp%s.idx' % sfx))
        for n in nums:
            yield 'upstream-romalp%s-%d' % (sfx, n), {'r.idx': idx, 's.ist': read(os.path.join(TESTS, 'pprec%d.ist' % n))}, ['-s', 's.ist', 'r.idx'], {}

    # Upstream nest.test
    yield 'upstream-nested3', {
        'nested3.idx': read(os.path.join(TESTS, 'nested3.idx')),
        'nested3.ist': read(os.path.join(TESTS, 'nested3.ist')),
    }, ['-s', 'nested3.ist', 'nested3.idx'], {}
    yield 'upstream-toodeep', {'toodeep.idx': read(os.path.join(TESTS, 'toodeep.idx'))}, ['toodeep.idx'], {}

    # Upstream encode.test
    enc_dic = read(os.path.join(TESTS, 'enc.dic'))
    jis_ist = read(os.path.join(TESTS, 'jis.ist'))
    euc_ist = read(os.path.join(TESTS, 'euc.ist'))
    sjis_ist = read(os.path.join(TESTS, 'sjis.ist'))
    uni_ist = read(os.path.join(TESTS, 'uni.ist'))
    for enc in ('j', 'e', 's', 'u'):
        ef = read(os.path.join(TESTS, 'enc-%s.idx' % enc))
        yield 'upstream-enc-guess-' + enc, {'jis.ist': jis_ist, 'enc.dic': enc_dic, 'e.idx': ef}, ['--guess-input-enc', '-s', 'jis.ist', '-d', 'enc.dic', 'e.idx'], {}
    for enc in ('j', 'u'):
        ef = read(os.path.join(TESTS, 'enc-%s.idx' % enc))
        yield 'upstream-enc-noguess-' + enc, {'uni.ist': uni_ist, 'enc.dic': enc_dic, 'e.idx': ef}, ['--no-guess-input-enc', '-s', 'uni.ist', '-d', 'enc.dic', 'e.idx'], {}

    # Encoding modes (-E, -J, -S, -U, -I euc, -I utf8)
    yield 'enc-out-euc', {'a.idx': JP_IDX, 'e.ist': euc_ist}, ['-E', '-s', 'e.ist', 'a.idx'], {}
    yield 'enc-out-sjis', {'a.idx': JP_IDX, 's.ist': sjis_ist}, ['-S', '-s', 's.ist', 'a.idx'], {}
    yield 'enc-out-jis', {'a.idx': JP_IDX, 'j.ist': jis_ist}, ['-J', '-s', 'j.ist', 'a.idx'], {}
    yield 'enc-internal-euc', {'a.idx': JP_IDX, 'e.ist': euc_ist}, ['-E', '-I', 'euc', '-s', 'e.ist', 'a.idx'], {}
    yield 'enc-env-bad', {'a.idx': JP_IDX}, ['a.idx'], {'PTEX_KANJI_ENC': 'bogus'}

    # Options: -g, -f, -l, -c, -r, -q, -p (num/any/odd/even), --, multiple idx files
    yield 'opt-g-kana', {'a.idx': JP_IDX, 's.ist': 'lethead_flag 1\n'}, ['-g', '-s', 's.ist', 'a.idx'], {}
    yield 'opt-g-hira', {'a.idx': JP_IDX, 's.ist': 'lethead_flag 1\nletter_head 2\n'}, ['-g', '-s', 's.ist', 'a.idx'], {}
    yield 'opt-aiueo-hira', {'a.idx': JP_IDX, 's.ist': 'lethead_flag 1\nletter_head 2\n'}, ['-s', 's.ist', 'a.idx'], {}
    yield 'opt-neg-head', {'a.idx': JP_IDX, 's.ist': 'lethead_flag -1\nsymbol_flag 2\n'}, ['-s', 's.ist', 'a.idx'], {}
    yield 'opt-force-kanji', {'a.idx': '\\indexentry{東京}{1}\n\\indexentry{大阪}{2}\n'}, ['-f', 'a.idx'], {}
    yield 'opt-noforce-kanji', {'a.idx': '\\indexentry{東京}{1}\n'}, ['a.idx'], {}
    yield 'opt-l-c-r-q', {'a.idx': '\\indexentry{  foo  bar }{1}\n\\indexentry{foobar}{2}\n\\indexentry{foo bar}{2}\n\\indexentry{foo bar}{3}\n'}, ['-l', '-c', '-r', '-q', 'a.idx'], {}
    yield 'opt-p-num', {'a.idx': JP_IDX}, ['-p', '20', 'a.idx'], {}
    yield 'opt-p-any', {'a.idx': JP_IDX, 'a.log': '[1] [2] [14]'}, ['-p', 'any', 'a.idx'], {}
    yield 'opt-p-odd', {'a.idx': JP_IDX, 'a.log': '[14]'}, ['-p', 'odd', 'a.idx'], {}
    yield 'opt-p-even', {'a.idx': JP_IDX, 'a.log': '[14]'}, ['-p', 'even', 'a.idx'], {}
    yield 'opt-p-nolog', {'a.idx': JP_IDX}, ['-p', 'any', 'a.idx'], {}
    yield 'opt-attached', {'a.idx': JP_IDX, 's.ist': 'lethead_flag 1\n'}, ['-ss.ist', '-oout.ind', '-tout.ilg', '-p5', 'a.idx'], {}
    yield 'opt-dashdash', {'-a.idx': JP_IDX}, ['--', '-a.idx'], {}

    # Character order & priority & symbol_flag
    for co in ('JENS', 'NESJ', 'SJ', 'SNXE'):
        yield 'char-order-' + co, {'a.idx': JP_IDX, 's.ist': 'character_order "%s"\nlethead_flag 1\nsymbol_flag 2\n' % co}, ['-s', 's.ist', 'a.idx'], {}
    yield 'priority-1', {
        'a.idx': '\\indexentry{あa}{1}\n\\indexentry{ああ}{2}\n\\indexentry{aあ}{3}\n\\indexentry{aa}{4}\n',
        's.ist': 'priority 1\n',
    }, ['-s', 's.ist', 'a.idx'], {}

    # Sort key mismatch warning & duplicate merging
    yield 'sortkey-mismatch', {
        'a.idx': '\\indexentry{alpha@item}{1}\n\\indexentry{beta@item}{2}\n\\indexentry{alpha@item}{3}\n\\indexentry{alpha@item}{3}\n',
    }, ['a.idx'], {}

    # Error & warning edge cases
    yield 'err-missing-idx', {}, ['nosuch.idx'], {}
    yield 'err-missing-sty', {'a.idx': JP_IDX}, ['-s', 'nosuch.ist', 'a.idx'], {}
    yield 'err-missing-dic', {'a.idx': JP_IDX}, ['-d', 'nosuch.dict', 'a.idx'], {}
    yield 'err-empty-stdin', {}, [], {}
    yield 'err-unknown-sty-spec', {'a.idx': JP_IDX, 's.ist': 'bogus_spec "abc"\nlethead_flag 1\n'}, ['-s', 's.ist', 'a.idx'], {}
    yield 'err-onbiki-start', {'a.idx': '\\indexentry{ーあ}{1}\n'}, ['a.idx'], {}
    yield 'err-bad-encap', {'a.idx': '\\indexentry{a|b|c}{1}\n'}, ['a.idx'], {}
    yield 'err-extra-actual', {'a.idx': '\\indexentry{a@b@c}{1}\n'}, ['a.idx'], {}
    yield 'err-null-field', {'a.idx': '\\indexentry{}{1}\n\\indexentry{a}{2}\n'}, ['a.idx'], {}
    yield 'warn-ranges', {
        'a.idx': (
            '\\indexentry{a|(}{1}\n\\indexentry{a|)}{4}\n'
            '\\indexentry{b|(}{1}\n'
            '\\indexentry{c|)}{2}\n'
            '\\indexentry{d|(bf}{1}\n\\indexentry{d|it}{2}\n\\indexentry{d|)bf}{5}\n'
            '\\indexentry{e|(}{1}\n\\indexentry{e|(}{2}\n\\indexentry{e|)}{4}\n'
        ),
    }, ['a.idx'], {}

    # Larger input to test hash dedup + sorting parity
    big = ''.join('\\indexentry{word%04d!sub%d}{%d}\n' % ((i * 73) % 500, i % 4, (i % 40) + 1) for i in range(1500))
    yield 'big-1500', {'big.idx': big}, ['--no-guess-input-enc', 'big.idx'], {}

    # Damaged-input parity cases
    yield 'no-trailing-nl-sty-dic', {
        'a.idx': '\\indexentry{alpha}{1}\n',
        's.ist': b'line_max 299',
        'd.dic': b'\xe6\xbc\xa2 \xe3\x81\x8b\xe3\x82\x93',
    }, ['--guess-input-enc', '-s', 's.ist', '-d', 'd.dic', 'a.idx'], {}
    yield 'dup-incomplete-arg2-lnum', {
        'a.idx': '\\indexentry{alpha}{1}\n\\indexentry{alpha}{2\n',
    }, ['a.idx'], {}
    yield 'euc-non-lead-high-byte', {
        'a.idx': b'\\indexentry{\xe3\x81\x82\xe3\x81\x84}{1}\n\\indexentry{ok}{2}\n',
    }, ['-E', '-I', 'euc', 'a.idx'], {}
    yield 'broken-utf8-putc2-and-kana', {
        'a.idx': b'\\indexentry{\xe3\x81\x82\xe3\x8b\xe3\x82\x93\xe3\x81\x98}{1}\n\\indexentry{\xe3\x82\xa2\xe3\x82\xe3\xa4\xe3\x82\xa6}{2}\n',
    }, ['a.idx'], {}
    yield 'sty-leading-space-unknown-and-nul', {
        'a.idx': '\\indexentry{alpha}{1}\n',
        's.ist': b' 1\nlet\x00head_prefix "X"\n',
    }, ['-s', 's.ist', 'a.idx'], {}
    yield 'sublevel-sortkey-warn', {
        'a.idx': (
            '\\indexentry{M!a@X!p@P}{1}\n'
            '\\indexentry{M!b@X!q@Q}{2}\n'
        ),
    }, ['a.idx'], {}
