import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T2P = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/ttf2pk2')
TESTS = os.path.join(T2P, 'tests')
DATA = os.path.join(T2P, 'data')
TTF2TFM = os.path.join(ROOT, 'texlive-release/bin/universal-darwin/ttf2tfm')

BASE_ENV = {
    'TEXMFCNF': os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/kpathsea'),
    'TEXFONTS': '.:' + TESTS,
    'TTFONTS': '.:' + TESTS,
    'ENCFONTS': '.:' + TESTS,
    'SFDFONTS': DATA + ':' + TESTS,
    'TEXFONTMAPS': '.:' + TESTS,
    'TTF2PKINPUTS': '.:' + TESTS + ':' + DATA,
}


def _gen_tfms():
    """Generate the TFM inputs needed for ttf2pk test cases into a temp dir once."""
    td = tempfile.mkdtemp(prefix='ttf2pk_parity_tfm_')
    env = dict(os.environ)
    env.update(BASE_ENV)
    subprocess.run(
        [TTF2TFM, 'GenR102', '-u', '-q', '-N', '-T', 'gentium-ec', 'GenR102-ec'],
        cwd=td, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [TTF2TFM, 'ipaexg', '-q', 'ipaexg-h@Test@'],
        cwd=td, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [TTF2TFM, 'ipaexg', '-q', '-x', 'ipaexg-v@Test@'],
        cwd=td, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    out = {}
    for fn in ('GenR102-ec.tfm', 'ipaexg-h03.tfm', 'ipaexg-v03.tfm'):
        with open(os.path.join(td, fn), 'rb') as f:
            out[fn] = f.read()
    for fn in os.listdir(td):
        os.unlink(os.path.join(td, fn))
    os.rmdir(td)
    return out


def cases():
    tfms = _gen_tfms()

    yield ('version', {}, ['--version'], BASE_ENV)
    yield ('help', {}, ['--help'], BASE_ENV)
    yield ('err_no_args', {}, [], BASE_ENV)
    yield ('err_unknown_opt', {}, ['-Z', 'foo', '300'], BASE_ENV)
    yield ('err_bad_dpi', {}, ['-q', 'GenR102-ec', '40'], BASE_ENV)
    yield ('err_test_arity', {}, ['-t', 'a', 'b'], BASE_ENV)
    yield ('err_missing_font', {}, ['-q', 'no_such_font_xyz', '300'], BASE_ENV)

    # Test mode (-t) matching upstream map + subfont map + not found
    yield ('test_found_ec', {}, ['-t', 'GenR102-ec'], BASE_ENV)
    yield ('test_found_quiet', {}, ['-t', '-q', 'GenR102-ec'], BASE_ENV)
    yield ('test_found_subfont', {}, ['-t', 'ipaexg-h03'], BASE_ENV)
    yield ('test_found_subfont_rot', {}, ['-t', 'ipaexg-v03'], BASE_ENV)
    yield ('test_not_found', {}, ['-t', 'nonexistent_font'], BASE_ENV)

    # Error: missing TFM
    yield ('err_missing_tfm', {}, ['-q', 'GenR102-ec', '300'], BASE_ENV)

    # Map option validation errors
    bad_cfg = {
        'ttf2pk.cfg': b'map custom.map\n',
        'custom.map': b'bad1 GenR102.ttf Hinting=maybe\n',
    }
    yield ('err_bad_hinting', bad_cfg, ['-q', 'bad1', '300'], BASE_ENV)

    # Bytecode hinting mode (Hinting=Off) + -n extension + subfont + rotate
    off_map = (
        b'GenR102-ec GenR102.ttf Encoding=gentium-ec.enc Hinting=Off\n'
        b'ipaexg-h@Test@ ipaexg.ttf Hinting=Off\n'
        b'ipaexg-v@Test@ ipaexg.ttf Rotate=Yes Hinting=Off\n'
    )
    off_files = dict(tfms)
    off_files['ttf2pk.cfg'] = b'map custom.map\n'
    off_files['custom.map'] = off_map
    yield ('render_GenR102_off_100', off_files, ['GenR102-ec', '100'], BASE_ENV)
    yield ('render_GenR102_off_300_n', off_files, ['-n', '-q', 'GenR102-ec', '300'], BASE_ENV)
    yield ('render_ipaexg_h03_off_100', off_files, ['ipaexg-h03', '100'], BASE_ENV)
    yield ('render_ipaexg_v03_off_300', off_files, ['ipaexg-v03', '300'], BASE_ENV)

    # Default mode (Hinting=On -> upstream FreeType FT_LOAD_FORCE_AUTOHINT)
    yield ('render_GenR102_on_100', tfms, ['-q', 'GenR102-ec', '100'], BASE_ENV)
    yield ('render_ipaexg_h03_on_100', tfms, ['-q', 'ipaexg-h03', '100'], BASE_ENV)
