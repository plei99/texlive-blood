"""MakeIndex parity suite: upstream tests, distribution styles, options, errors, and large inputs."""
import glob, os
from run import ROOT

DIST = os.path.join(ROOT, 'texlive-release/texmf-dist')
TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/makeindexk/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


BASIC_IDX = (
    '\\indexentry{alpha}{1}\n'
    '\\indexentry{Beta}{2}\n'
    '\\indexentry{beta}{3}\n'
    '\\indexentry{123}{4}\n'
    '\\indexentry{9}{5}\n'
    '\\indexentry{!sym}{6}\n'
    '\\indexentry{alpha!sub}{7}\n'
    '\\indexentry{alpha!sub!subsub}{8}\n'
    '\\indexentry{alpha|textbf}{1}\n'
    '\\indexentry{alpha|textbf}{2}\n'
    '\\indexentry{alpha|textbf}{3}\n'
    '\\indexentry{alpha}{1}\n'
    '\\indexentry{gamma@(gamma)}{i}\n'
    '\\indexentry{gamma@(gamma)}{ii}\n'
    '\\indexentry{gamma@(gamma)}{iii}\n'
    '\\indexentry{gamma@(gamma)}{iv}\n'
)


def cases():
    # Upstream tests: sample, tort, tortW, head1
    sample = read(os.path.join(TESTS, 'sample.idx'))
    tort = read(os.path.join(TESTS, 'tort.idx'))
    tortW = read(os.path.join(TESTS, 'tortW.idx'))
    head1 = read(os.path.join(TESTS, 'head1.ist'))

    yield 'upstream-sample', {'sample.idx': sample}, ['sample.idx', '-o', 'sample.ind', '-t', 'sample.ilg'], {}
    yield 'upstream-sample-base', {'sample.idx': sample}, ['sample'], {}
    yield 'upstream-tort', {'tort.idx': tort}, ['tort.idx'], {}
    yield 'upstream-tortW', {'tortW.idx': tortW}, ['tortW.idx'], {}
    yield 'upstream-tort-head1', {'tort.idx': tort, 'head1.ist': head1}, ['tort.idx', '-s', 'head1.ist'], {}
    yield 'upstream-tortW-head1', {'tortW.idx': tortW, 'head1.ist': head1}, ['tortW.idx', '-s', 'head1.ist'], {}

    # Upstream pprec & range & romalp tests
    range_idx = read(os.path.join(TESTS, 'range.idx'))
    for n in (1, 2, 3, 4):
        ist = read(os.path.join(TESTS, 'range%d.ist' % n))
        yield 'upstream-range%d' % n, {'range.idx': range_idx, 's.ist': ist}, ['-s', 's.ist', 'range.idx'], {}

    for sfx, nums in (('A', (0, 1, 2)), ('B', (0, 3, 4))):
        idx = read(os.path.join(TESTS, 'pprec%s.idx' % sfx))
        for n in nums:
            ist = read(os.path.join(TESTS, 'pprec%d.ist' % n))
            yield 'upstream-pprec%s-%d' % (sfx, n), {'p.idx': idx, 's.ist': ist}, ['-s', 's.ist', 'p.idx'], {}

    for sfx, nums in (('A', (5, 6)), ('B', (5, 6, 7)), ('C', (5,)), ('D', (5, 6, 7))):
        idx = read(os.path.join(TESTS, 'romalp%s.idx' % sfx))
        for n in nums:
            ist = read(os.path.join(TESTS, 'pprec%d.ist' % n))
            yield 'upstream-romalp%s-%d' % (sfx, n), {'r.idx': idx, 's.ist': ist}, ['-s', 's.ist', 'r.idx'], {}

    # Upstream nest & nested-range tests
    yield 'upstream-nested3', {
        'nested3.idx': read(os.path.join(TESTS, 'nested3.idx')),
        'nested3.ist': read(os.path.join(TESTS, 'nested3.ist')),
    }, ['-s', 'nested3.ist', 'nested3.idx'], {}
    yield 'upstream-toodeep', {'toodeep.idx': read(os.path.join(TESTS, 'toodeep.idx'))}, ['toodeep.idx'], {}
    yield 'upstream-nested-range', {'nr.idx': read(os.path.join(TESTS, 'nested-range.idx'))}, ['nr.idx'], {}
    yield 'upstream-nested-range-bb', {'nr.idx': read(os.path.join(TESTS, 'nested-range-bb.idx'))}, ['nr.idx'], {}

    # Real distribution .ist style files
    ists = sorted(glob.glob(DIST + '/makeindex/**/*.ist', recursive=True))
    for p in ists[:40]:
        name = os.path.basename(p)[:-4]
        yield 'dist-ist-' + name, {'a.idx': BASIC_IDX}, ['-s', name + '.ist', 'a.idx'], {}

    # Options: -l, -r, -q, -c, -g, -L, -T, -p, multiple files, implicit .mst
    ws_idx = (
        '\\indexentry{  foo   bar  }{1}\n'
        '\\indexentry{foobar}{2}\n'
        '\\indexentry{foo\t\tbar}{3}\n'
        '\\indexentry{foo bar}{4}\n'
        '\\indexentry{foo bar}{5}\n'
        '\\indexentry{foo bar}{6}\n'
    )
    yield 'opt-letter', {'a.idx': ws_idx}, ['-l', 'a.idx'], {}
    yield 'opt-compress', {'a.idx': ws_idx}, ['-c', 'a.idx'], {}
    yield 'opt-letter-compress', {'a.idx': ws_idx}, ['-lc', 'a.idx'], {}
    yield 'opt-no-merge', {'a.idx': ws_idx}, ['-r', 'a.idx'], {}
    yield 'opt-quiet', {'a.idx': BASIC_IDX}, ['-q', 'a.idx'], {}

    # German sort (-g requires quote != '"')
    g_ist = "quote '+'\nheadings_flag 1\n"
    g_idx = (
        '\\indexentry{"a}{1}\n'
        '\\indexentry{"A}{2}\n'
        '\\indexentry{"o}{3}\n'
        '\\indexentry{"O}{4}\n'
        '\\indexentry{"u}{5}\n'
        '\\indexentry{"U}{6}\n'
        '\\indexentry{"s}{7}\n'
        '\\indexentry{"x}{8}\n'
        '\\indexentry{ae}{9}\n'
        '\\indexentry{Ae}{10}\n'
        '\\indexentry{12}{11}\n'
        '\\indexentry{!sym}{12}\n'
    )
    yield 'opt-german', {'a.idx': g_idx, 'g.ist': g_ist}, ['-g', '-s', 'g.ist', 'a.idx'], {}
    yield 'opt-german-badquote', {'a.idx': g_idx}, ['-g', 'a.idx'], {}
    yield 'opt-german-stdin-badquote', {}, ['-g'], {}

    # Locale and Thai sort
    loc_idx = '\\indexentry{b}{1}\n\\indexentry{A}{2}\n\\indexentry{a}{3}\n\\indexentry{B}{4}\n\\indexentry{!a}{5}\n\\indexentry{1a}{6}\n'
    yield 'opt-locale-c', {'a.idx': loc_idx}, ['-L', 'a.idx'], {'LC_ALL': 'C'}
    yield 'opt-locale-utf8', {'a.idx': loc_idx}, ['-L', 'a.idx'], {'LC_ALL': 'en_US.UTF-8'}
    thai_idx = b'\\indexentry{\xe0a}{1}\n\\indexentry{\xe1b}{2}\n\\indexentry{c}{3}\n'
    yield 'opt-thai', {'a.idx': thai_idx}, ['-T', 'a.idx'], {'LC_ALL': 'C'}

    # Initial page (-p)
    tex_log = 'This is TeX\n[1] [2] [3\n] [14] (foo.aux)\n'
    yield 'opt-p-num', {'a.idx': BASIC_IDX}, ['-p', '42', 'a.idx'], {}
    yield 'opt-p-any', {'a.idx': BASIC_IDX, 'a.log': tex_log}, ['-p', 'any', 'a.idx'], {}
    yield 'opt-p-odd', {'a.idx': BASIC_IDX, 'a.log': tex_log}, ['-p', 'odd', 'a.idx'], {}
    yield 'opt-p-even', {'a.idx': BASIC_IDX, 'a.log': tex_log}, ['-p', 'even', 'a.idx'], {}
    yield 'opt-p-odd-from-odd', {'a.idx': BASIC_IDX, 'a.log': '[13]'}, ['-p', 'odd', 'a.idx'], {}
    yield 'opt-p-even-from-even', {'a.idx': BASIC_IDX, 'a.log': '[14]'}, ['-p', 'even', 'a.idx'], {}
    yield 'opt-p-nolog', {'a.idx': BASIC_IDX}, ['-p', 'any', 'a.idx'], {}
    yield 'opt-p-emptylog', {'a.idx': BASIC_IDX, 'a.log': 'no pages here\n'}, ['-p', 'any', 'a.idx'], {}

    # Implicit .mst style file
    yield 'implicit-mst', {'a.idx': BASIC_IDX, 'a.mst': 'headings_flag -1\n'}, ['a.idx'], {}

    # Multiple input files
    yield 'multi-files', {
        'f1.idx': '\\indexentry{zeta}{1}\n\\indexentry{alpha}{2}\n',
        'f2.idx': '\\indexentry{alpha}{3}\n\\indexentry{alpha}{4}\n\\indexentry{bad}\n',
    }, ['f1.idx', 'f2.idx'], {}

    # Empty stdin / -i with -o -t
    yield 'stdin-empty', {}, [], {}
    yield 'stdin-ot', {}, ['-o', 'out.ind', '-t', 'out.ilg'], {}
    yield 'file-and-stdin', {'a.idx': BASIC_IDX}, ['-i', 'a.idx'], {}

    # CLI error cases
    for i, a in enumerate((
        ['-z'], ['-s'], ['-o'], ['-t'], ['-p'], ['-p', '9' * 100],
        ['nosuch.idx'], ['nosuch'], ['-s', 'nosuch.ist', 'a.idx'],
        ['-'], ['a.idx', '-', 'nosuch.idx'],
    )):
        yield 'cli-err-%02d' % i, {'a.idx': BASIC_IDX}, a, {}

    # Security checks
    yield 'openout', {'a.idx': BASIC_IDX}, ['a.idx', '-o', '../bad.ind'], {}

    # Style file edge cases and errors
    sty_cases = {
        'neg-head': 'headings_flag -1\nheading_prefix "[["\nheading_suffix "]]\\n"\nsymhead_negative "syms"\nnumhead_negative "nums"\n',
        'escapes': 'preamble "PRE\\t\\n\\"\\\\\\x"\npostamble "\\nPOST\\n"\nindent_space "  "\nindent_length 2\nline_max 25\n',
        'custom-chars': "keyword \"\\\\idx\"\narg_open '['\narg_close ']'\nlevel '/'\nactual '#'\nencap '$'\nquote '~'\nescape '^'\nrange_open '<'\nrange_close '>'\n",
        'err-unknown': 'bogus_attr "abc"\nheadings_flag 1\n',
        'err-bad-ints': 'line_max 0\nline_max -5\nindent_length -1\n',
        'err-same-qe': "quote 'x'\nescape 'x'\n",
        'err-prec-dup': 'page_precedence "rrna"\n',
        'err-prec-dup-a': 'page_precedence "ana"\n',
        'err-prec-bad': 'page_precedence "rnq"\n',
        'err-prec-long': 'page_precedence "rnaRAn"\n',
        'err-prec-short': 'page_precedence "nr"\n',
        'err-unclosed-str': 'preamble "unclosed',
        'err-no-open': 'preamble bareword\n',
        'err-char-empty': "level ''\n",
        'err-char-long': "level 'ab'\n",
        'err-char-eof': "level '\n",
        'err-eof-spec': 'preamble',
        'comment-after-spec': 'preamble % comment\nheadings_flag 1\n',
    }
    for name, sty in sty_cases.items():
        idx = BASIC_IDX
        if name == 'custom-chars':
            idx = '\\idx[foo/bar#BAR$textbf][1]\n\\idx[foo<][2]\n\\idx[foo>][5]\n'
        yield 'sty-' + name, {'a.idx': idx, 's.ist': sty}, ['-s', 's.ist', 'a.idx'], {}

    # Index file errors & warnings
    err_idx = (
        '\\wrongkw{a}{1}\n'
        '\\indexentry{a}2\n'
        '\\indexentry{a}{1}extra\n'
        '\\indexentry{a}{1 2}\n'
        '\\indexentry{}{1}\n'
        '\\indexentry{a!!b}{1}\n'
        '\\indexentry{a!@b}{1}\n'
        '\\indexentry{a!b!c!d}{1}\n'
        '\\indexentry{a@b@c}{1}\n'
        '\\indexentry{a|b|c}{1}\n'
        '\\indexentry{a}{1x}\n'
        '\\indexentry{a}{ixq}\n'
        '\\indexentry{a}{?}\n'
        '\\indexentry{a}{1' + '0' * 100 + '}\n'
        '\\indexentry{ok}{1}\n'
    )
    yield 'idx-errors', {'a.idx': err_idx}, ['a.idx'], {}
    yield 'idx-err-toomany-fields', {
        'a.idx': '\\indexentry{a}{1-2-3-4-5-6-7-8-9-10-11}\n\\indexentry{ok}{1}\n'
    }, ['a.idx'], {}

    warn_idx = (
        '\\indexentry{r1|(}{1}\n'
        '\\indexentry{r2|)}{2}\n'
        '\\indexentry{r3|(bf}{1}\n'
        '\\indexentry{r3|it}{2}\n'
        '\\indexentry{r3|)it}{3}\n'
        '\\indexentry{r4|(}{1}\n'
        '\\indexentry{r4|(}{2}\n'
        '\\indexentry{r4|)}{4}\n'
        '\\indexentry{r5|bf}{5}\n'
        '\\indexentry{r5|it}{5}\n'
        '\\indexentry{r6|(}{i}\n'
        '\\indexentry{r6|)}{2}\n'
        '\\indexentry{r7|(}{1-1}\n'
        '\\indexentry{r7|)}{2-1}\n'
        '\\indexentry{same|(}{2}\n'
        '\\indexentry{same|)}{6}\n'
        '\\indexentry{same|(}{6}\n'
        '\\indexentry{same|)}{10}\n'
        '\\indexentry{wrap}{' + '}\n\\indexentry{wrap}{'.join(str(k * 2) for k in range(1, 35)) + '}\n'
    )
    yield 'idx-warnings', {'a.idx': warn_idx}, ['a.idx'], {}

    # Quotes, escapes, braces, CRLF
    qe_idx = (
        '\\indexentry{a"!b}{1}\n'
        '\\indexentry{a\\"!b}{2}\n'
        '\\indexentry{a\\\\"!b}{3}\n'
        '\\indexentry{a{b{c}d}e}{4}\n'
        '\\indexentry{a"@b@\\textbf{a}}{5}\n'
    )
    yield 'idx-quotes-escapes', {'a.idx': qe_idx}, ['a.idx'], {}
    yield 'idx-crlf', {'a.idx': qe_idx.replace('\n', '\r\n')}, ['a.idx'], {}

    # Large input (> 1500 entries, triggers multiple progress dots in scan, sort, gen)
    big = ''.join('\\indexentry{word%04d!sub%d}{%d}\n' % ((i * 73) % 800, i % 5, (i % 50) + 1) for i in range(2500))
    yield 'big-2500', {'big.idx': big}, ['big.idx'], {}

    # Damaged-input parity cases: raw non-UTF-8 bytes in .ilg, sign-without-digit int, NUL truncation, log starting with '['
    yield 'raw-bytes-ilg', {
        'a.idx': b'\\index\xe6entry{a}{1}\n\\indexentry{a}{\xff}\n\\indexentry{ok}{1}\n',
        's.ist': b'unknown_\xff "x"\npage_precedence "rn\xff"\n',
    }, ['-s', 's.ist', 'a.idx'], {}
    yield 'sty-sign-nondigit', {
        'a.idx': BASIC_IDX,
        'a.mst': b'headings_flag -d1\n',
    }, ['a.idx'], {}
    yield 'nul-in-inputs', {
        'a.idx': b'\\indexentr\x00y{a}{1}\n\\indexentry{alph\x00a}{1}\n\\indexentry{b}{\x001}\n',
        's.ist': b'indent_length\x00 2\n',
    }, ['-s', 's.ist', 'a.idx'], {}
    yield 'log-leading-bracket', {
        'a.idx': BASIC_IDX,
        'a.log': b'[\xab',
    }, ['-p', 'even', 'a.idx'], {}
