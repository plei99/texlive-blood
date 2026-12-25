import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TDIR = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/pdftexdir/tests')
TTFS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/truetype/public')
ENCS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/enc/dvips')


def rd(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    yield ('version', {}, ['-v'], {})
    yield ('no_args', {}, [], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_font', {}, ['nonexistent.ttf'], {})
    yield ('missing_enc', {}, ['-e', 'no_such.enc', 'x.ttf'], {})

    postv3 = rd(os.path.join(TDIR, 'postV3.ttf'))
    postv7 = rd(os.path.join(TDIR, 'postV7.ttf'))
    marvosym = os.path.join(TTFS, 'marvosym/marvosym.ttf')
    mpchess = os.path.join(TTFS, 'mpchess/mpchessfont.ttf')
    yinshui = os.path.join(TTFS, 'yinshui/YinshuiSong-Regular.ttf')

    yield ('postV3_default', {'postV3.ttf': postv3}, ['postV3.ttf'], {})
    yield ('postV3_i', {'postV3.ttf': postv3}, ['-i', 'postV3.ttf'], {})
    yield ('postV3_u', {'postV3.ttf': postv3}, ['-u', 'postV3.ttf'], {})
    yield ('postV3_c', {'postV3.ttf': postv3}, ['-c', 'postV3.ttf'], {})
    yield ('postV3_o', {'postV3.ttf': postv3}, ['-o', 'out.afm', 'postV3.ttf'], {})
    yield ('postV3_m_oob', {'postV3.ttf': postv3}, ['-m', '9', 'postV3.ttf'], {})
    yield ('postV7_default', {'postV7.ttf': postv7}, ['postV7.ttf'], {})
    yield ('postV7_u_c', {'postV7.ttf': postv7}, ['-u', '-c', 'postV7.ttf'], {})

    if os.path.exists(marvosym):
        yield ('marvosym_default', {}, [marvosym], {})
        yield ('marvosym_u', {}, ['-u', marvosym], {})
        yield ('marvosym_i_c', {}, ['-i', '-c', marvosym], {})
        yield ('marvosym_kpse', {}, ['marvosym.ttf'], {})
    if os.path.exists(mpchess):
        yield ('mpchess_default', {}, [mpchess], {})
        yield ('mpchess_c', {}, ['-c', mpchess], {})

    # External encoding vector
    enc_path = os.path.join(ENCS, 'cm-super/cm-super-t1.enc')
    if os.path.exists(enc_path) and os.path.exists(marvosym):
        yield ('marvosym_enc', {}, ['-e', enc_path, marvosym], {})
    custom_enc = b'/TestEnc [\n/uni0041 /index1 /.notdef /space /doesnotexist\n] def\n'
    yield ('postV3_custom_enc', {'postV3.ttf': postv3, 't.enc': custom_enc}, ['-e', 't.enc', 'postV3.ttf'], {})

    # System TTF with kern + post 2.0 + OS/2
    for sysfont, label in [
        ('/System/Library/Fonts/Supplemental/Times New Roman.ttf', 'sys_tnr'),
        ('/System/Library/Fonts/Supplemental/Courier New.ttf', 'sys_courier'),
    ]:
        if os.path.exists(sysfont):
            yield (f'{label}_default', {}, [sysfont], {})
            yield (f'{label}_u', {}, ['-u', sysfont], {})
            yield (f'{label}_c', {}, ['-c', sysfont], {})

    # Broken/truncated TTF
    yield ('truncated', {'bad.ttf': b'\x00\x01\x00\x00\x00\x01'}, ['bad.ttf'], {})
    yield ('truncated_table_seek', {'postV3.ttf': postv3[:500]}, ['postV3.ttf'], {})
    yield ('enc_raw_bytes', {'postV3.ttf': postv3, 't.enc': b'\r/TestEnc [\t\x8a\nbad\n'}, ['-e', 't.enc', 'postV3.ttf'], {})
