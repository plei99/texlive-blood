import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk')


def read_bin(path):
    with open(path, 'rb') as f:
        return f.read()


def cases():
    yield ('no_args', {}, [], {})
    yield ('help_long', {}, ['--help'], {})
    yield ('help_short', {}, ['-h'], {})
    yield ('version_long', {}, ['--version'], {})
    yield ('version_short', {}, ['-v'], {})
    yield ('env_euc_v', {}, ['-v'], {'PTEX_KANJI_ENC': 'euc'})
    yield ('env_sjis_noargs', {}, [], {'PTEX_KANJI_ENC': 'sjis'})
    yield ('env_bogus_v', {}, ['-v'], {'PTEX_KANJI_ENC': 'bogus'})
    yield ('conflict_ienc', {}, ['-E', '-U', 'a'], {})
    yield ('conflict_oenc', {}, ['-e', '-u', 'a'], {})
    yield ('conflict_gG', {}, ['-g', '-G', 'a'], {})
    yield ('missing_file', {}, ['-g', 'nonexistent.txt'], {})
    yield ('unknown_short', {}, ['-z'], {})
    yield ('unknown_long', {}, ['--bogus'], {})

    # Upstream ptekf-conv.test inputs
    for sfx in ['amb0', 'amb1', 'amb2', 'asc', 'euc', 'jis', 'sjis', 'utf8', 'utf8a', 'utf8b']:
        p = os.path.join(SRC, f'web2c/tests/enc-{sfx}.bib')
        if not os.path.exists(p):
            continue
        data = read_bin(p)
        fname = f'enc-{sfx}.bib'
        yield (f'guess_{sfx}', {fname: data}, ['--guess', fname], {})
        yield (f'guess_u_{sfx}', {fname: data}, ['--guess', '-u', fname], {})
        yield (f'guess_b_{sfx}', {fname: data}, ['--guess', '--buffer', fname], {})
        yield (f'G_stdout_{sfx}', {fname: data}, ['-G', fname], {'LANG': 'en_US.UTF-8'})
        yield (f'G_e_{sfx}', {fname: data}, ['-Ge', fname], {})
        yield (f'G_j_{sfx}', {fname: data}, ['-Gj', fname], {})
        yield (f'G_s_{sfx}', {fname: data}, ['-Gs', fname], {})
        yield (f'G_u_{sfx}', {fname: data}, ['-Gu', fname], {})

    for sfx in ['amb0', 'amb1', 'utf8', 'utf8a', 'utf8b']:
        p = os.path.join(SRC, f'web2c/tests/enc-{sfx}.bib')
        if not os.path.exists(p):
            continue
        data = read_bin(p)
        fname = f'enc-{sfx}.bib'
        for flag in ['-b', '-e', '-j', '-s', '-u']:
            yield (f'U_{flag[1]}_{sfx}', {fname: data}, ['-U', flag, fname], {})

    for sfx in ['euc', 'amb0', 'amb2']:
        p = os.path.join(SRC, f'web2c/tests/enc-{sfx}.bib')
        if os.path.exists(p):
            data = read_bin(p)
            fname = f'enc-{sfx}.bib'
            yield (f'E_u_{sfx}', {fname: data}, ['-E', '-u', fname], {})
            yield (f'E_b_{sfx}', {fname: data}, ['-E', '-b', fname], {})

    for sfx in ['sjis', 'amb1', 'amb2']:
        p = os.path.join(SRC, f'web2c/tests/enc-{sfx}.bib')
        if os.path.exists(p):
            data = read_bin(p)
            fname = f'enc-{sfx}.bib'
            yield (f'S_u_{sfx}', {fname: data}, ['-S', '-u', fname], {})
            yield (f'S_b_{sfx}', {fname: data}, ['-S', '-b', fname], {})

    p = os.path.join(SRC, 'web2c/tests/enc-jis.bib')
    if os.path.exists(p):
        data = read_bin(p)
        yield ('J_u_jis', {'enc-jis.bib': data}, ['-J', '-u', 'enc-jis.bib'], {})

    # Upstream ptekf-eol.test cases (CR, LF, CRLF, MIXED, with and without trailing NL)
    jstr = 'さざ波'.encode('utf-8')
    astr = b'Ripples'
    eols = {
        'cr0': astr + b'\r' + jstr + b'\r' + astr + b' ' + jstr + b'\r' + jstr,
        'lf0': astr + b'\n' + jstr + b'\n' + astr + b' ' + jstr + b'\n' + jstr,
        'crlf0': astr + b'\r\n' + jstr + b'\r\n' + astr + b' ' + jstr + b'\r\n' + jstr,
        'mix': astr + b'\r' + jstr + b'\n' + astr + b' ' + jstr + b'\r\n' + jstr,
        'cr1': astr + b'\r' + jstr + b'\r' + astr + b' ' + jstr + b'\r' + jstr + b'\r',
        'lf1': astr + b'\n' + jstr + b'\n' + astr + b' ' + jstr + b'\n' + jstr + b'\n',
        'crlf1': astr + b'\r\n' + jstr + b'\r\n' + astr + b' ' + jstr + b'\r\n' + jstr + b'\r\n',
    }
    for name, data in eols.items():
        fn = f'saza-{name}.txt'
        yield (f'eol_guess_{name}', {fn: data}, ['--guess', fn], {})
        yield (f'eol_Gj_{name}', {fn: data}, ['-Gj', fn], {})
        yield (f'eol_Ge_{name}', {fn: data}, ['-Ge', fn], {})
        yield (f'eol_Gs_{name}', {fn: data}, ['-Gs', fn], {})

    # Empty, binary, ISO-8859, pure ASCII, multiple files
    yield ('empty_guess', {'e.txt': b''}, ['-g', 'e.txt'], {})
    yield ('empty_conv', {'e.txt': b''}, ['-U', '-u', 'e.txt'], {})
    yield ('binary_nul', {'b.bin': b'abc\x00def\n'}, ['-g', 'b.bin'], {})
    yield ('nul_line_trunc', {'b.txt': b'abc\x00def\nghi\n'}, ['-S', '-b', 'b.txt'], {})
    yield ('bom_keep_Gu', {'bom.txt': b'\xef\xbb\xbf% UTF-8 BOM\n'}, ['-Gu', 'bom.txt'], {})
    yield ('iso8859', {'iso.txt': b'caf\xe9 na\xefve\n'}, ['-g', 'iso.txt'], {})
    yield ('multi_files', {'a.txt': b'hello\n', 'b.txt': jstr + b'\n'}, ['-g', 'a.txt', 'b.txt'], {})

    # Upstream ptekf-guess.test: all bib files from bibtex-x/tests
    bibs = sorted(glob.glob(os.path.join(SRC, 'bibtex-x/tests/*.bib')))
    if bibs:
        yield ('bibtex_x_guess', {}, ['--guess'] + bibs, {})
