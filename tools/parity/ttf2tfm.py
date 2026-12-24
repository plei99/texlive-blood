import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T2P = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/ttf2pk2')
TESTS = os.path.join(T2P, 'tests')
DATA = os.path.join(T2P, 'data')
FON = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests/FonetikaDaniaIwonaeBold.ttf')
MARVO = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/truetype/public/marvosym/marvosym.ttf')
ENC_TEX = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/enc/dvips/base/texnansx.enc')

BASE_ENV = {
    'TEXMFCNF': os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/kpathsea'),
    'TEXFONTS': '.:' + TESTS,
    'TTFONTS': '.:' + TESTS,
    'ENCFONTS': '.:' + TESTS + ':' + os.path.dirname(ENC_TEX),
    'SFDFONTS': DATA + ':' + TESTS,
    'TTF2PKINPUTS': TESTS,
}


def cases():
    yield ('version', {}, ['--version'], BASE_ENV)
    yield ('help', {}, ['--help'], BASE_ENV)
    yield ('err_no_args', {}, [], BASE_ENV)
    yield ('err_missing_font', {}, ['no_such_font_xyz'], BASE_ENV)
    yield ('err_bad_pid', {}, ['GenR102', '-q', '-P', '9', '-E', '9', 'out'], BASE_ENV)

    # Upstream ttf2pk.test cases (5 exact commands)
    yield (
        'upstream_GenR102_ec',
        {},
        ['GenR102', '-u', '-q', '-N', '-T', 'gentium-ec', '-v', 'GenR-ec', 'GenR102-ec'],
        BASE_ENV,
    )
    yield (
        'upstream_GenR102_h_UBig5',
        {},
        ['GenR102', '-q', 'GenR102-h@UBig5@'],
        BASE_ENV,
    )
    yield (
        'upstream_GenR102_v_UBig5',
        {},
        ['GenR102', '-q', '-x', 'GenR102-v@UBig5@'],
        BASE_ENV,
    )
    yield (
        'upstream_ipaexg_h_Test',
        {},
        ['ipaexg', '-q', 'ipaexg-h@Test@'],
        BASE_ENV,
    )
    yield (
        'upstream_ipaexg_v_Test',
        {},
        ['ipaexg', '-q', '-x', 'ipaexg-v@Test@'],
        BASE_ENV,
    )

    # Verbose output + default encoding + VPL
    yield (
        'GenR102_verbose_vpl',
        {},
        ['GenR102', '-v', 'gr_verb', 'gr_raw'],
        BASE_ENV,
    )
    # Small caps (-V -c) + extend (-e) + slant (-s) + octal (-O)
    yield (
        'GenR102_smallcaps_es_octal',
        {},
        ['GenR102', '-q', '-e', '1.15', '-s', '0.167', '-c', '0.75', '-O', '-V', 'gr_sc', 'gr_raw'],
        BASE_ENV,
    )
    # PS names with cmap (-n) + -p + -t + -r replacement
    yield (
        'GenR102_psnames_repl',
        {},
        ['GenR102', '-q', '-n', '-r', 'A', 'A_alt', '-p', 'gentium-ec', '-t', 'gentium-ec', '-v', 'gr_r', 'gr_rraw'],
        BASE_ENV,
    )
    # Subfont with -w (enc), -l (subfont ligs), -o (OVP), -y (y-offset)
    yield (
        'ipaexg_subfont_w_l_o_y',
        {},
        ['ipaexg', '-q', '-w', '-l', '-x', '-y', '0.3', '-o', 'ipa_ovp', 'ipa-v@Test@'],
        BASE_ENV,
    )
    # Mac Roman platform (-P 1 -E 0) with -T encoding
    yield (
        'GenR102_mac_roman',
        {},
        ['GenR102', '-q', '-P', '1', '-E', '0', '-u', '-T', 'gentium-ec', '-v', 'gr_mac', 'gr_mac_raw'],
        BASE_ENV,
    )
    # Another real TTF (FonetikaDaniaIwonaeBold.ttf) with texnansx encoding
    yield (
        'fonetika_texnansx_vpl',
        {},
        [FON, '-q', '-T', 'texnansx', '-v', 'fon_v', 'fon_raw'],
        BASE_ENV,
    )
    # Symbol / FontSpecific cmap (marvosym.ttf, PID 3 EID 0)
    yield (
        'marvosym_pid3_eid0',
        {},
        [MARVO, '-q', '-P', '3', '-E', '0', 'marvo_raw'],
        BASE_ENV,
    )
