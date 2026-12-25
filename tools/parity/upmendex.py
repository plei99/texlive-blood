"""Upmendex parity suite: upstream tests (upmendex, icu, pprec, nest), multi-script collation, options, and errors."""
import os
import re
from run import ROOT

TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/upmendex/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


MULTI_IDX = (
    '\\indexentry{alpha}{1}\n'
    '\\indexentry{Äpfel}{2}\n'
    '\\indexentry{Ångström}{3}\n'
    '\\indexentry{βήτα}{4}\n'
    '\\indexentry{Кириллица}{5}\n'
    '\\indexentry{あいう}{6}\n'
    '\\indexentry{かきく}{7}\n'
    '\\indexentry{漢字}{8}\n'
    '\\indexentry{한국어}{9}\n'
    '\\indexentry{العربية}{10}\n'
    '\\indexentry{עברית}{11}\n'
    '\\indexentry{देवनागरी}{12}\n'
    '\\indexentry{ภาษาไทย}{13}\n'
    '\\indexentry{123}{14}\n'
    '\\indexentry{!sym}{15}\n'
)


def cases():
    # Help & version
    yield 'opt-help', {}, ['--help'], {}
    yield 'opt-version', {}, ['--version'], {}
    yield 'opt-unknown', {}, ['-Z'], {}

    # Upstream upmendex.test
    yield 'upstream-sample', {'sample.idx': read(os.path.join(TESTS, 'sample.idx'))}, ['sample.idx', '-o', 'sample.ind', '-t', 'sample.ilg'], {}
    yield 'upstream-foo', {'foo.idx': read(os.path.join(TESTS, 'foo.idx'))}, ['foo.idx', '-o', 'foo.ind', '-t', 'foo.ilg'], {}
    uni_files = {
        'uni.idx': read(os.path.join(TESTS, 'uni.idx')),
        'uni.dict': read(os.path.join(TESTS, 'uni.dict')),
        'uni.ist': read(os.path.join(TESTS, 'uni.ist')),
        'uni1.ist': read(os.path.join(TESTS, 'uni1.ist')),
        'uni2.ist': read(os.path.join(TESTS, 'uni2.ist')),
    }
    yield 'upstream-uni', uni_files, ['-d', 'uni.dict', '-s', 'uni.ist', 'uni.idx', '-o', 'uni.ind', '-t', 'uni.ilg'], {}
    yield 'upstream-uni-2sty', uni_files, ['-d', 'uni.dict', '-s', 'uni1.ist', '-s', 'uni2.ist', 'uni.idx', '-o', 'uni.ind', '-t', 'uni.ilg'], {}
    yield 'upstream-uni-env', uni_files, ['-d', 'uni.dict', '-s', 'uni.ist', 'uni.idx'], {'INDEXSTYLE': '.', 'INDEXDICTIONARY': '.'}
    yield 'upstream-tort', {'tort.idx': read(os.path.join(TESTS, 'tort.idx'))}, ['tort.idx'], {}
    yield 'upstream-tortW', {'tortW.idx': read(os.path.join(TESTS, 'tortW.idx'))}, ['tortW.idx'], {}
    head1 = read(os.path.join(TESTS, 'head1.ist'))
    yield 'upstream-tort-head1', {'tort.idx': read(os.path.join(TESTS, 'tort.idx')), 'head1.ist': head1}, ['tort.idx', '-s', 'head1.ist'], {}
    yield 'upstream-tortW-head1', {'tortW.idx': read(os.path.join(TESTS, 'tortW.idx')), 'head1.ist': head1}, ['tortW.idx', '-s', 'head1.ist'], {}

    # Upstream icu.test
    uni_ist = read(os.path.join(TESTS, 'uni.ist'))
    rule_idx = read(os.path.join(TESTS, 'rule.idx'))
    for nm, ists in (
        ('locale1', ['locale1.ist']),
        ('attr1', ['attr1.ist']),
        ('rule1', ['rule1.ist']),
        ('rule2', ['rule2.ist']),
        ('rule3-err', ['rule3.ist']),
        ('rule4-err', ['rule4.ist']),
        ('locale2-rule1', ['locale2.ist', 'rule1.ist']),
        ('locale3-rule1', ['locale3.ist', 'rule1.ist']),
    ):
        fs = {'uni.ist': uni_ist, 'rule.idx': rule_idx}
        argv = ['-s', 'uni.ist']
        for ist in ists:
            fs[ist] = read(os.path.join(TESTS, ist))
            argv += ['-s', ist]
        argv += ['rule.idx', '-o', 'out.ind', '-t', 'out.ilg']
        yield 'upstream-icu-' + nm, fs, argv, {}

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
    yield 'upstream-nested5', {
        'nested.idx': read(os.path.join(TESTS, 'nested.idx')),
        'nested.ist': read(os.path.join(TESTS, 'nested.ist')),
    }, ['-s', 'nested.ist', 'nested.idx'], {}
    yield 'upstream-toodeep', {'toodeep.idx': read(os.path.join(TESTS, 'toodeep.idx'))}, ['toodeep.idx'], {}

    # Multi-script, locales, Hanzi modes, options, errors
    yield 'multi-root', {'m.idx': MULTI_IDX, 's.ist': 'lethead_flag 1\nsymbol_flag 2\n'}, ['-s', 's.ist', 'm.idx'], {}
    yield 'multi-ja', {'m.idx': MULTI_IDX, 's.ist': 'lethead_flag 1\nicu_locale "ja"\n'}, ['-g', '-s', 's.ist', 'm.idx'], {}
    yield 'multi-zh-pinyin', {'m.idx': '\\indexentry{北京}{1}\n\\indexentry{上海}{2}\n\\indexentry{东京}{3}\n\\indexentry{重庆}{4}\n', 's.ist': 'lethead_flag 1\nicu_locale "zh"\n'}, ['-s', 's.ist', 'm.idx'], {}
    yield 'multi-zh-stroke', {'m.idx': '\\indexentry{一}{1}\n\\indexentry{二}{2}\n\\indexentry{十}{3}\n\\indexentry{木}{4}\n', 's.ist': 'lethead_flag 1\nicu_locale "zh@collation=stroke"\n'}, ['-s', 's.ist', 'm.idx'], {}
    yield 'multi-tr', {'m.idx': '\\indexentry{İstanbul}{1}\n\\indexentry{Irak}{2}\n\\indexentry{izmir}{3}\n\\indexentry{ışık}{4}\n', 's.ist': 'lethead_flag -1\nicu_locale "tr"\n'}, ['-s', 's.ist', 'm.idx'], {}
    yield 'multi-sv', {'m.idx': '\\indexentry{Äpple}{1}\n\\indexentry{År}{2}\n\\indexentry{Öl}{3}\n\\indexentry{Øre}{4}\n\\indexentry{Ape}{5}\n', 's.ist': 'lethead_flag 1\nicu_locale "sv"\n'}, ['-s', 's.ist', 'm.idx'], {}
    yield 'opt-l-c-r-q', {'a.idx': '\\indexentry{  foo  bar }{1}\n\\indexentry{foobar}{2}\n\\indexentry{foo bar}{2}\n\\indexentry{foo bar}{3}\n'}, ['-l', '-c', '-r', '-q', 'a.idx'], {}
    yield 'opt-p-odd', {'a.idx': MULTI_IDX, 'a.log': '[1] [14]'}, ['-p', 'odd', 'a.idx'], {}
    yield 'err-missing-idx', {}, ['nonexistent.idx'], {}
    yield 'err-missing-sty', {'a.idx': MULTI_IDX}, ['-s', 'nonexistent.ist', 'a.idx'], {}

    # Overlay edge cases: duplicate resets, contractions, canonical closure, and syntax errors
    yield 'icu-rules-resets-contractions', {
        'm.idx': (
            '\\indexentry{a}{1}\n\\indexentry{x}{2}\n\\indexentry{X}{3}\n\\indexentry{y}{4}\n'
            '\\indexentry{z}{5}\n\\indexentry{c}{6}\n\\indexentry{ch}{7}\n\\indexentry{Ch}{8}\n'
            '\\indexentry{CH}{9}\n\\indexentry{cz}{10}\n\\indexentry{C\u0327}{11}\n\\indexentry{Ç}{12}\n'
            '\\indexentry{ú}{13}\n\\indexentry{ć}{14}\n'
        ),
        's.ist': 'lethead_flag 1\nicu_locale "es@collation=traditional"\nicu_rules "&a < x < z &a < y &x << X &c < cz &u << ü"\n',
    }, ['-s', 's.ist', 'm.idx'], {}
    yield 'icu-rules-empty-reset-err', {
        'm.idx': '\\indexentry{a}{1}\n',
        's.ist': 'icu_rules "&a &b < c"\n',
    }, ['-s', 's.ist', 'm.idx'], {}

    # Entries sorting before the first heading letter (kana_head / hangul_head j == 0)
    yield 'head-before-first-kana', {
        'm.idx': '\\indexentry{ー}{1}\n\\indexentry{あ}{2}\n\\indexentry{か}{3}\n',
        's.ist': 'lethead_flag 1\n',
    }, ['-s', 's.ist', 'm.idx'], {}
    yield 'head-before-first-kana-after-latin', {
        'm.idx': '\\indexentry{alpha}{1}\n\\indexentry{ー}{2}\n\\indexentry{あ}{3}\n',
        's.ist': 'lethead_flag 1\n',
    }, ['-s', 's.ist', 'm.idx'], {}
    yield 'head-before-first-hangul', {
        'm.idx': '\\indexentry{alpha}{1}\n\\indexentry{가}{2}\n\\indexentry{나}{3}\n',
        's.ist': 'lethead_flag 1\nhangul_head "나다라"\n',
    }, ['-s', 's.ist', 'm.idx'], {}


def mask(b):
    """The version of ICU: the system's here, TeX Live's in the reference."""
    return re.sub(rb"ICU( version)? [0-9.]+", b"ICU", b)
