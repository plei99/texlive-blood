"""upBibTeX/pBibTeX parity suite: upstream tests, Japanese styles, encodings, multibyte built-ins, and options."""
import glob, os
from run import ROOT

DIST = os.path.join(ROOT, 'texlive-release/texmf-dist')
TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/tests')
UPTESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/uptexdir/tests')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def aux(style, bib, *keys):
    return '\\relax\n\\citation{%s}\n\\bibstyle{%s}\n\\bibdata{%s}\n' % (','.join(keys) or '*', style, bib)


TINY_BST = '''ENTRY{author title key}{n}{label}
INTEGERS{i j} STRINGS{s t}
FUNCTION{article}{ label write$ newline$ author empty$ {"none"}{author} if$ write$ newline$ title missing$ {"-"}{title} if$ write$ newline$}
FUNCTION{default.type}{"default " cite$ * write$ newline$}
FUNCTION{presort}{cite$ 'sort.key$ := cite$ 'label := #3 'n :=}
%s
READ
%s
ITERATE{presort} SORT ITERATE{call.type$}
'''


def tiny(before='', after='', db='', keys=('one',)):
    return {'t.aux': aux('t', 'd', *keys), 't.bst': TINY_BST % (before, after), 'd.bib': db}


def cases():
    # CLI options
    for i, a in enumerate((
        ['-help'], ['-version'], ['--version'],
        ['-kanji=euc', '-version'], ['-kanji=sjis', '-version'], ['-kanji=jis', '-version'],
        ['-kanji=utf8', '-version'], ['-kanji=uptex', '-version'], ['-kanji=bogus', '-version'],
        ['-kanji-internal=euc', '-version'], ['-kanji-internal=uptex', '-version'], ['-kanji-internal=bogus', '-version'],
        [], ['a', 'b'], ['-bogus', 't'],
    )):
        yield 'cli-%02d' % i, {}, a, {}

    # Upstream upbibtex.test
    env_t = {'BSTINPUTS': TESTS, 'BIBINPUTS': TESTS}
    yield 'upstream-exampl', {'xexampl.aux': read(os.path.join(TESTS, 'exampl.aux'))}, ['xexampl'], env_t
    yield 'upstream-enc-u', {'xenc.aux': read(os.path.join(TESTS, 'enc.aux'))}, ['xenc'], dict(env_t, guess_input_kanji_encoding='1')
    yield 'upstream-enc-eu', {'xenc-e.aux': read(os.path.join(TESTS, 'enc-e.aux'))}, ['-kanji=euc', 'xenc-e'], dict(env_t, guess_input_kanji_encoding='1')
    yield 'upstream-enc-su', {'xenc-s.aux': read(os.path.join(TESTS, 'enc-s.aux'))}, ['-guess-input-enc', '-kanji=sjis', 'xenc-s'], env_t
    yield 'upstream-enc-uu-no', {'xenc-u.aux': read(os.path.join(TESTS, 'enc-u.aux'))}, ['-no-guess-input-enc', 'xenc-u'], env_t
    yield 'upstream-enc-uu-yes', {'xenc-u.aux': read(os.path.join(TESTS, 'enc-u.aux'))}, ['-guess-input-enc', 'xenc-u'], env_t

    # Upstream upbibtex.test with -kanji-internal=euc (pbibtex mode)
    yield 'upstream-enc-p', {'xenc.aux': read(os.path.join(TESTS, 'enc.aux'))}, ['-kanji-internal=euc', 'xenc'], dict(env_t, guess_input_kanji_encoding='1')
    yield 'upstream-enc-ep', {'xenc-e.aux': read(os.path.join(TESTS, 'enc-e.aux'))}, ['-kanji=euc', '-kanji-internal=euc', 'xenc-e'], dict(env_t, guess_input_kanji_encoding='1')
    yield 'upstream-enc-sp', {'xenc-s.aux': read(os.path.join(TESTS, 'enc-s.aux'))}, ['-guess-input-enc', '-kanji=sjis', '-kanji-internal=euc', 'xenc-s'], env_t
    yield 'upstream-enc-up-no', {'xenc-u.aux': read(os.path.join(TESTS, 'enc-u.aux'))}, ['-no-guess-input-enc', '-kanji-internal=euc', 'xenc-u'], env_t
    yield 'upstream-enc-up-yes', {'xenc-u.aux': read(os.path.join(TESTS, 'enc-u.aux'))}, ['-guess-input-enc', '-kanji-internal=euc', 'xenc-u'], env_t

    # Upstream unibib.test & nissya_bib
    env_up = {'BSTINPUTS': UPTESTS, 'BIBINPUTS': UPTESTS}
    yield 'upstream-unibib', {'unibib.aux': read(os.path.join(UPTESTS, 'unibib.aux'))}, ['unibib'], env_up
    yield 'upstream-nissya', {'nissya_bib.aux': read(os.path.join(UPTESTS, 'nissya_bib.aux'))}, ['nissya_bib'], env_up

    # Real Japanese styles from TeX Live dist
    jbib = (
        '@article{jp1, author = {山田 太郎 and 佐藤 花子}, title = {日本語のタイトル。}, journal = {情報処理}, year = 2025, yomi = {やまだ}}\n'
        '@book{jp2, author = {田中　一郎、鈴木　二郎}, title = {テスト！}, publisher = {出版社}, year = 2024, yomi = {たなか}}\n'
        '@article{en1, author = {John von Neumann and Carl Friedrich Gau{\\ss}}, title = {A {T}itle: {\\"O}verview}, journal = {J. Math.}, year = 2023}\n'
    )
    jstyles = sorted(glob.glob(DIST + '/bibtex/bst/pbibtex-base/*.bst')) + sorted(glob.glob(DIST + '/bibtex/bst/upbibtex/*.bst'))
    for p in jstyles:
        n = os.path.basename(p)[:-4]
        yield 'dist-jstyle-' + n, {'x.aux': aux(n, 'j'), 'j.bib': jbib}, ['x'], {}

    # Standard bibtex styles run under upbibtex
    for s in ('plain', 'alpha', 'abbrv', 'unsrt'):
        yield 'std-xampl-' + s, {'x.aux': aux(s, 'xampl')}, ['x'], {}
        yield 'std-xampl-euc-' + s, {'x.aux': aux(s, 'xampl')}, ['-kanji-internal=euc', 'x'], {}

    # Built-in: is.kanji.str$
    kanji_db = (
        '@article{k1, title = {abc}}\n'
        '@article{k2, title = {あいう}}\n'
        '@article{k3, title = {カタカナ}}\n'
        '@article{k4, title = {漢字}}\n'
        '@article{k5, title = {한글}}\n'
        '@article{k6, title = {ＡＢＣ}}\n'
        '@article{k7, title = {ｱｲｳ}}\n'
        '@article{k8, title = {ÉéΩωЯяß}}\n'
        '@article{k9, title = {𠀋}}\n'
        '@article{k10, title = {aあb}}\n'
    )
    yield 'builtin-is-kanji-uptex', tiny(
        'FUNCTION{go}{title is.kanji.str$ int.to.str$ write$ newline$}', 'ITERATE{go}',
        db=kanji_db, keys=['k%d' % i for i in range(1, 11)],
    ), ['t'], {}
    yield 'builtin-is-kanji-euc', tiny(
        'FUNCTION{go}{title is.kanji.str$ int.to.str$ write$ newline$}', 'ITERATE{go}',
        db=kanji_db, keys=['k1', 'k2', 'k3', 'k4', 'k6', 'k10'],
    ), ['-kanji-internal=euc', 't'], {}

    # Built-in: add.period$ with Japanese punctuation
    ap_db = '\n'.join('@article{p%d, title = {%s}}' % (i, t) for i, t in enumerate((
        '日本語。', '日本語．', '日本語？', '日本語！', '日本語⁇', '日本語‼', '日本語‽', '日本語⁈', '日本語⁉',
        '日本語', '日本語。}}', 'English.', 'English',
    ), 1))
    yield 'builtin-add-period-uptex', tiny(
        'FUNCTION{go}{title add.period$ write$ newline$}', 'ITERATE{go}',
        db=ap_db, keys=['p%d' % i for i in range(1, 14)],
    ), ['t'], {}
    yield 'builtin-add-period-euc', tiny(
        'FUNCTION{go}{title add.period$ write$ newline$}', 'ITERATE{go}',
        db=ap_db, keys=['p1', 'p2', 'p3', 'p4', 'p10', 'p11', 'p12', 'p13'],
    ), ['-kanji-internal=euc', 't'], {}

    # Built-in: chr.to.int$ and int.to.chr$
    ci_code = (
        '"A" chr.to.int$ int.to.str$ write$ newline$ '
        '"あ" chr.to.int$ int.to.str$ write$ newline$ '
        '"漢" chr.to.int$ int.to.str$ write$ newline$ '
        '"あい" chr.to.int$ int.to.str$ write$ newline$ '
        '#65 int.to.chr$ write$ newline$ '
        '#12354 int.to.chr$ write$ newline$ '
        '#-1 int.to.chr$ write$ newline$ '
    )
    yield 'builtin-chr-int-uptex', tiny('FUNCTION{go}{%s}' % ci_code, 'ITERATE{go}', db='@article{one, title={x}}'), ['t'], {}
    ci_euc = (
        '"A" chr.to.int$ int.to.str$ write$ newline$ '
        '"あ" chr.to.int$ int.to.str$ write$ newline$ '
        '#9250 int.to.chr$ write$ newline$ '
        '#200 int.to.chr$ write$ newline$ '
    )
    yield 'builtin-chr-int-euc', tiny('FUNCTION{go}{%s}' % ci_euc, 'ITERATE{go}', db='@article{one, title={x}}'), ['-kanji-internal=euc', 't'], {}

    # Built-in: substring$, text.prefix$, text.length$, width$
    sub_db = '@article{one, title = {あいうえおABC漢}}'
    sub_code = ' '.join([
        'title #1 #1 substring$ write$ newline$',
        'title #1 #2 substring$ write$ newline$',
        'title #1 #3 substring$ write$ newline$',
        'title #2 #3 substring$ write$ newline$',
        'title #4 #3 substring$ write$ newline$',
        'title #-1 #3 substring$ write$ newline$',
        'title #-2 #3 substring$ write$ newline$',
        'title #1 #4 text.prefix$ write$ newline$',
        'title #1 #5 text.prefix$ write$ newline$',
        'title text.length$ int.to.str$ write$ newline$',
        'title width$ int.to.str$ write$ newline$',
        '"a" title * #1 #4 substring$ write$ newline$',
    ])
    yield 'builtin-sub-uptex', tiny('FUNCTION{go}{%s}' % sub_code, 'ITERATE{go}', db=sub_db), ['t'], {}
    yield 'builtin-sub-euc', tiny('FUNCTION{go}{%s}' % sub_code, 'ITERATE{go}', db=sub_db), ['-kanji-internal=euc', 't'], {}

    # Built-in: change.case$ on Unicode 2-byte Latin/Greek/Cyrillic & sharp-s
    uc_db = '@article{one, title = {ÉCOLE: Über die Straße, Ωμέγα, Привет Мир, ĀāŁłŸÿ}}'
    uc_code = ' '.join('title "%s" change.case$ write$ newline$' % m for m in ('l', 'u', 't'))
    yield 'builtin-case-unicode', tiny('FUNCTION{go}{%s}' % uc_code, 'ITERATE{go}', db=uc_db), ['t'], {}

    # Built-in: format.name$ & num.names$ with Zenkaku comma and space + Japanese initials
    nm_db = '@article{one, author = {山田　太郎、佐藤　花子，John Smith and 鈴木　一郎}}'
    nm_code = (
        'author num.names$ int.to.str$ write$ newline$ '
        'author #1 "{ff }{ll}" format.name$ write$ newline$ '
        'author #1 "{f. }{ll}" format.name$ write$ newline$ '
        'author #2 "{ff }{ll}" format.name$ write$ newline$ '
        'author #3 "{f. }{ll}" format.name$ write$ newline$ '
        'author #4 "{ff }{ll}" format.name$ write$ newline$ '
    )
    yield 'builtin-names-uptex', tiny('FUNCTION{go}{%s}' % nm_code, 'ITERATE{go}', db=nm_db), ['t'], {}
    yield 'builtin-names-euc', tiny('FUNCTION{go}{%s}' % nm_code, 'ITERATE{go}', db=nm_db), ['-kanji-internal=euc', 't'], {}

    # Line wrapping after Japanese char + space
    wrap_db = '@article{one, title = {' + ('日本語の文字列 ' * 15) + '}}'
    yield 'line-wrap-jp', tiny('FUNCTION{go}{title write$ newline$}', 'ITERATE{go}', db=wrap_db), ['t'], {}

    # Large database for stress testing
    many = '\n'.join('@article{k%d, author = {山田 %d and 佐藤 %d}, title = {日本語論文タイトル第%d報}, journal = {学会誌}, year = %d}' % (i, i, i, i, 2000 + i % 25) for i in range(1000))
    yield 'big-1000', {'x.aux': aux('jplain', 'big'), 'big.bib': many}, ['x'], {}

    # Damaged-input parity cases: DEL/NUL/control xchr, empty aux guess, non-UTF-8 style, EUC non-lead byte
    yield 'ctrl-xchr-and-raw-style', {
        't.aux': b'\\bibstyle{t\x7f\xff}\n\\citation{one}\n',
    }, ['-kanji=euc', '-kanji-internal=euc', 't'], {}
    yield 'empty-aux-noguess', {'t.aux': b''}, ['-guess-input-enc', 't'], {}
    yield 'euc-non-lead-names', tiny('FUNCTION{go}{%s}' % nm_code, 'ITERATE{go}', db=b'@article{one, author = {\xe5\xb1\xb1\xe7\x94\xb0\xe3\x80\x80\xe5\xa4\xaa\xe9\x83\x8e\xe3\x80\x81\xe4\xbd\x90\xe8\x97\xa4\xe3\x80"\x80\xe8\x8a\xb1\xe5\xad\x90\xef\xbc\x8cJohn Smith and \xe9\x88\xb4\xe6\x9c\xa8\xe3\x80\x80\xe4\xb8\x80\xe9\x83\x8e}}'), ['-kanji-internal=euc', 't'], {}
    yield 'ctrl-in-bbl-and-bst', tiny('FUNCTION{go}{title write$ newline$}\nFUNCTION{x}{a\x07b}', 'ITERATE{go}', db=b'@article{one, title = {ab\x00cd}}'), ['t'], {}
