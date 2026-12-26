import os
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T2P = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/ttf2pk2')
TESTS = os.path.join(T2P, 'tests')
DATA = os.path.join(T2P, 'data')
LCDF = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
FON = os.path.join(LCDF, 'FonetikaDaniaIwonaeBold.ttf')
SYSTEM = '/System/Library/Fonts/Supplemental/'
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


def codes(first, count=60):
    """An encoding with the characters from `first` on."""
    return ('/E [\n' + '\n'.join('/.c0x%x' % c for c in range(first, first + count)) + '\n' + '/.notdef\n' * (256 - count) + '] def\n').encode()


def renamed(font, name=b'DFHei'):
    """The font with another family name, one of those whose glyphs are useless without their instructions."""
    d = bytearray(font)
    u16, u32 = (lambda o: struct.unpack('>H', d[o:o + 2])[0]), (lambda o: struct.unpack('>I', d[o:o + 4])[0])
    table = next(u32(20 + 16 * i) for i in range(u16(4)) if d[12 + 16 * i:16 + 16 * i] == b'name')
    for i in range(u16(table + 2)):
        p = table + 6 + 12 * i
        if u16(p + 6) in (1, 16, 21):
            at = table + u16(table + 4) + u16(p + 10)
            new = name if u16(p) == 1 else name.decode().encode('utf-16-be')
            d[at:at + len(new)] = new
    return bytes(d)


def drawn(name, font, enc, options, *dpi):
    """Cases that draw a font with the characters of an encoding."""
    env = dict(BASE_ENV, ENCFONTS='.')
    with tempfile.TemporaryDirectory() as d:
        for f, data in (('x.ttf', font), ('e.enc', enc)):
            with open(os.path.join(d, f), 'wb') as g:
                g.write(data)
        platform = [a for o in options.split() for k, v in [o.split('=')] if k in ('Pid', 'Eid') for a in ('-' + k[0], v)]
        subprocess.run([TTF2TFM, 'x', '-q', '-T', 'e', *platform, 'x.tfm'], cwd=d, env=dict(os.environ, **env), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(os.path.join(d, 'x.tfm'), 'rb') as g:
            tfm = g.read()
    files = {'x.tfm': tfm, 'e.enc': enc, 'f.ttf': font, 'ttf2pk.cfg': b'map x.map\n', 'x.map': ('x f.ttf Encoding=e.enc %s\n' % options).encode()}
    for r in dpi:
        yield ('%s_%s' % (name, r), files, ['-q', 'x', str(r)], env)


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

    # scripts that are hinted in their own ways, and instructions of all kinds
    def font(name, where=SYSTEM):
        with open(os.path.join(where, name), 'rb') as f:
            return f.read()
    arial = font('Arial.ttf')
    for script, first in (('latin', 0xc0), ('greek', 0x370), ('cyrillic', 0x410), ('hebrew', 0x5d0), ('arabic', 0x621), ('forms', 0xfe80)):
        yield from drawn('arial_' + script, arial, codes(first), 'Hinting=On', 60, 300)
        yield from drawn('arial_%s_instructions' % script, arial, codes(first), 'Hinting=Off Slant=0.2', 60, 300)
    yield from drawn('arial_needs_instructions', renamed(arial), codes(0x41), 'Hinting=On', 60)
    yield from drawn('superscripts', font('Trattatello.ttf'), codes(0xa8), 'Hinting=On', 300, 600)
    yield from drawn('small_cyrillic', font('Trattatello.ttf'), codes(0x430), 'Hinting=On Rotate=Yes', 100)
    marvosym = font('marvosym.ttf', os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/truetype/public/marvosym'))
    yield from drawn('no_unicode', marvosym, codes(0xf080), 'Hinting=On Pid=3 Eid=0', 300)

    # damaged fonts: coordinates beyond 16 bits, glyphs of thousands of lines
    fonetika = font(FON)
    enc = codes(0x20, 120)
    yield from drawn('far_points', fonetika[:4730] + b'ae\0\0B' + fonetika[4730:], enc, 'Hinting=On', 60, 300)
    yield from drawn('high_glyphs', fonetika[:3521] + b'\0\xf0\0\xf6\0' + fonetika[3521:], enc, 'Hinting=On Extend=1.3', 300)
    for i, at in enumerate((1300, 1900, 2500, 3300, 4100, 5200, 5900)):
        yield from drawn('damaged_glyphs%d' % i, fonetika[:at] + b'\0\xf0\0' + fonetika[at + 2:], enc, 'Hinting=On', 100, 300)

    # map files and encodings with mistakes
    small = dict(next(drawn('', fonetika, codes(0x41, 26), '', 60))[1])
    for i, line in enumerate((b'x f.ttf Encoding=e.enc Slant=0.2x', b'x f.ttf Encoding=e.enc Slant=', b'x f.ttf Slant', b'x f.ttf Encoding=e.enc Extend=11', b'x f.ttf Encoding=e.enc Pid=x',
                              b'x f.ttf Encoding=e.enc Pid=9 Eid=9', b'x f.ttf Encoding=none.enc', b'x', b'x none.ttf', b'x f.ttf Encoding=e.enc Fontindex=3', b'x f.ttf Encoding=e.enc Unknown=1',
                              b'% x f.ttf\n\nx f.ttf \\\nEncoding=e.enc \\\nRotate=yes', b'x\xe9 f.ttf', b'x f.ttf Encoding=e.enc Rotate=No Hinting=No PS=No', b'x f.ttf Encoding=e.enc R=1', b'x@U@ f.ttf')):
        yield ('map%d' % i, dict(small, **{'x.map': line + b'\n'}), ['x', '60'], dict(BASE_ENV, ENCFONTS='.'))
    for i, enc in enumerate((b'', b'/E', b'/E [', b'/E [ /A', b'/E [ /A ] def', b'/E [ /.c0x41 /.c99999999 /.g3 /.c /.x ] def', b'/E [ A ] def', b'E [ /A ] def', codes(0x41).replace(b'/.c0x43', b'%/.c0x43'), b'/E [' + b' /A' * 300 + b' ] def')):
        yield ('encoding%d' % i, dict(small, **{'e.enc': enc + b'\n'}), ['x', '60'], dict(BASE_ENV, ENCFONTS='.'))
    for i, tfm in enumerate((b'', small['x.tfm'][:30], small['x.tfm'][:300], b'\0\1' + small['x.tfm'][2:])):
        yield ('tfm%d' % i, dict(small, **{'x.tfm': tfm}), ['x', '60'], dict(BASE_ENV, ENCFONTS='.'))
