import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LCDF = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools')
TESTDIR = os.path.join(LCDF, 'tests')
GL = os.path.join(LCDF, 'lcdf-typetools-src/glyphlist.txt')
TGL = os.path.join(LCDF, 'lcdf-typetools-src/texglyphlist.txt')
ANT = os.path.join(TESTDIR, 'antpolt-regular.otf')
FON = os.path.join(TESTDIR, 'FonetikaDaniaIwonaeBold.ttf')
ENC_TEX = os.path.join(TESTDIR, 'texnansx.enc')
ENC_EC = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/enc/dvips/base/ec.enc')
TG_SCHOLA = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/opentype/public/tex-gyre/texgyreschola-regular.otf')
TG_BONUM = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/opentype/public/tex-gyre/texgyrebonum-italic.otf')
TG_TERMES = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/opentype/public/tex-gyre/texgyretermes-bold.otf')
TG_HEROS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/opentype/public/tex-gyre/texgyreheroscn-regular.otf')
BASE_ENV = {'TZ': 'UTC0'}


def _g():
    return ['--glyphlist=' + GL, '--glyphlist=' + TGL]


def cases():
    yield ('version', {}, ['--version'], BASE_ENV)
    yield ('help', {}, ['--help'], BASE_ENV)
    yield ('err_no_args', {}, [], BASE_ENV)
    yield ('err_missing_file', {}, ['-p', 'nonexistent.otf'], BASE_ENV)
    yield ('err_bad_feature', {}, ['-p', '-fbadfeature', ANT], BASE_ENV)
    yield ('err_ttf_no_enc', {}, ['-p', FON], BASE_ENV)

    # Upstream tfm.test case (PL + encoding + map + PFB)
    yield (
        'antpolt_pl_kern_liga',
        {},
        ['-e', ENC_TEX, '--glyphlist=' + GL, '-p', '-fkern', '-fliga', ANT, 'Ant'],
        BASE_ENV,
    )
    # TeX Gyre Schola with smcp, onum, kern, liga, no-type1
    yield (
        'schola_smcp_onum',
        {},
        ['-e', ENC_TEX] + _g() + ['-p', '--no-type1', '-fkern', '-fliga', '-fsmcp', '-fonum', TG_SCHOLA, 'ScholaSC'],
        BASE_ENV,
    )
    # Letterspacing -> virtual font (VPL + base PL)
    yield (
        'schola_letterspace_vpl',
        {},
        ['-e', ENC_TEX] + _g() + ['-p', '--no-type1', '-L', '40', '-fkern', '-fliga', TG_SCHOLA, 'ScholaLS'],
        BASE_ENV,
    )
    # Extend + slant + italic-angle + space-factor + min-kern
    yield (
        'bonum_extend_slant',
        {},
        ['-e', ENC_TEX] + _g() + ['-p', '--no-type1', '-E', '1.15', '-S', '0.15', '--space-factor=1.2', '-k', '5', '-fkern', TG_BONUM, 'BonumES'],
        BASE_ENV,
    )
    # Math spacing with skew char
    yield (
        'bonum_math_spacing',
        {},
        ['-e', ENC_TEX] + _g() + ['-p', '--no-type1', '--math-spacing=127', TG_BONUM, 'BonumMath'],
        BASE_ENV,
    )
    # EC encoding with synthetic glyphs (cwm, visiblespace, SS, etc.)
    yield (
        'termes_ec_vpl',
        {},
        ['-e', ENC_EC] + _g() + ['-p', '--no-type1', '--no-dotlessj', '-fkern', '-fliga', TG_TERMES, 'TermesEC'],
        BASE_ENV,
    )
    # Letter-feature + subs-filter + exclude-subs
    yield (
        'heros_lf_subs_filter',
        {},
        ['-e', ENC_TEX] + _g() + ['-p', '--no-type1', '--exclude-subs=a*', '--lf=smcp', '-fliga', '-fkern', TG_HEROS, 'HerosLF'],
        BASE_ENV,
    )
    # Custom ligkern, position, unicoding, coding-scheme, design-size, x-height
    yield (
        'antpolt_ligkern_pos_uni',
        {},
        [
            '-e', ENC_TEX, '--glyphlist=' + GL, '-p', '--no-type1',
            '--ligkern=A V {-80}', '--ligkern=f i =: fi',
            '--position=A 10 20 30', '--unicoding=Euro =: euro',
            '--coding-scheme=MY-TEST-SCHEME', '--design-size=11.5',
            '--x-height=x', '--fixed-width', '--no-default-ligkern',
            ANT, 'AntCustom',
        ],
        BASE_ENV,
    )
    # Warn missing + boundary-char + altselector
    yield (
        'antpolt_warn_missing_alt',
        {},
        [
            '-e', ENC_TEX, '--glyphlist=' + GL, '-p', '--no-type1',
            '--warn-missing', '--boundary-char=255', '--altselector-char=254',
            '-fkern', '-fliga', '-funknownfeat',
            ANT, 'AntWarn',
        ],
        BASE_ENV,
    )
    # Literal encoding + no-virtual + no-map + no-encoding
    yield (
        'antpolt_literal_novirt',
        {},
        [
            '--literal-encoding=' + ENC_TEX, '--glyphlist=' + GL,
            '-p', '--no-type1', '--no-virtual', '--no-map', '--no-encoding',
            ANT, 'AntLit',
        ],
        BASE_ENV,
    )
    # Output encoding only (to stdout)
    yield (
        'antpolt_output_enc_stdout',
        {},
        ['-e', ENC_TEX, '--glyphlist=' + GL, '--output-encoding', '-fliga', ANT],
        BASE_ENV,
    )
    # TrueType font with --no-truetype and --type42
    yield (
        'ttf_fonetika_pl_t42',
        {},
        ['-e', ENC_TEX] + _g() + ['-p', '--no-truetype', '--type42', '-fkern', FON, 'FonTest'],
        BASE_ENV,
    )
    # Dotless-j generation on a font without dotlessj (use an encoding with dotlessj)
    yield (
        'heros_dotlessj_ec',
        {},
        ['-e', ENC_EC] + _g() + ['-p', '-fkern', TG_HEROS, 'HerosDJ'],
        BASE_ENV,
    )
    # Default font name derivation (no FONTNAME arg) + -e - (builtin CFF encoding)
    yield (
        'antpolt_builtin_enc',
        {},
        ['-e', '-', '--glyphlist=' + GL, '-p', '--no-type1', '-fkern', ANT],
        BASE_ENV,
    )
