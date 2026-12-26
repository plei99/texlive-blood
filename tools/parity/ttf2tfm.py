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


def text(path):
    with open(path, 'rb') as f:
        return f.read()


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

    # encodings with ligature and kerning commands, and mistakes in them
    enc = text(ENC_TEX)
    small = b'/E [' + b' /A /B /C /a /b /f /i /.notdef' * 32 + b' ] def\n'
    commands = (b'% LIGKERN f i =: fi ; f f =: ff ; fi f =:| ff ; A B |=:|> C ; A a |=:| b ; A b |=:|>> c ; A c |=:> d ; A d =:|> e ;', b'% LIGKERN A {} * ; * {} B ; || A =: B ; A || =: C ; || = 39 ;', b'% LIGKERN A = B = 300 ;',
                b'% LIGKERN A B ;', b'% LIGKERN A B =: ;', b'% LIGKERN A B =: C', b'% LIGKERN A {} B {} ;', b'% LIGKERN || || =: A ;', b'% LIGKERN A B := C ;', b'%LIGKERNX A B =: C ;', b'% LIGKERN ;; A B =: C ;')
    for i, c in enumerate(commands):
        for n, data in (('after', small + c + b'\n'), ('before', c + b'\n' + small)):
            yield ('ligkern%d_%s' % (i, n), {'y.enc': data}, [FON, '-q', '-T', './y', '-v', 'o', 'o'], BASE_ENV)
    for i, data in enumerate((b'', b'/E', b'/E [', b'/E [ /A', b'/E [ A ]', b'/E [ /A ] def', b'/E [' + b' /A' * 300 + b' ] def', small.replace(b'/A', b'/\xe9'), small.replace(b'/A', b'/.c0x41'), small.replace(b'/A', b'/.g5'),
                              small.replace(b'/A', b'/.c0xffffffff'), small.replace(b'/A', b'/' + b'A' * 300), b'%' * 3000 + b'\n' + small, small.replace(b' ', b'\0'), small.replace(b' ', b'\r'))):
        yield ('encoding%d' % i, {'y.enc': data}, [FON, '-q', '-T', './y', '-v', 'o', 'o'], BASE_ENV)

    # replaced glyph names, subfont definitions, options
    for i, data in enumerate((b'A B\n', b'% x\n\n  A \t B % y\nC D  \n', b'A A\nA B\n', b'\xe9 A\n')):
        yield ('replaced%d' % i, {'r.rpl': data}, [FON, '-q', '-T', 'texnansx', '-R', './r.rpl', '-v', 'o', 'o'], BASE_ENV)
    for i, data in enumerate((b'41 0x41_0x50\n42 0x61_0x70\n', b'41 0x41_0x50 \\\n 0x61\n', b'41 1: 0x41\n', b'41 300: 0x41\n', b'41 0x41_\n', b'41 0x50_0x41\n', b'41 x\n', b'41', b'', b'# c\n41 65 66 0103\n', b'41 ' + b'65 ' * 250 + b'\n')):
        yield ('subfonts%d' % i, {'S.sfd': data}, [FON, '-q', 'o@S@'], dict(BASE_ENV, SFDFONTS='.'))
    for i, a in enumerate((['-e', 'x'], ['-e', '200'], ['-s', '1e9'], ['-c', ''], ['-f', '3'], ['-f', 'x'], ['-r', 'A'], ['-P', 'x'], ['-E'], ['-y', '1'], ['-T'], ['-n', '-N'], ['-p', 'none'], ['-t', 'none'], ['-x'], ['-Z'], ['-V', 'o', '-T', 'texnansx'])):
        yield ('options%d' % i, {}, [FON, '-q', *a, 'o'], BASE_ENV)

    # damaged fonts
    font = text(FON)
    for i, (at, data) in enumerate(((4, b'\0\3'), (12, b'XXXX'), (0, b'OTTO'), (0, b'ttcf'), (100, b'\xff\xff\xff'), (204, b'\xff' * 60), (260, b'\xff' * 36), (296, b'\0' * 8), (330, b'\xff' * 60), (416, b'\xff' * 80), (620, b'\0\1'), (650, b'\x80'), (690, b'\xff'),
                                    (1108, b'\xff\xff'), (1300, b'\x80\0\x7f\xff'), (6300, b'\xff' * 90), (7228, b'\0\3\0\0'), (7228, b'\0\1\0\0'), (7260, b'\xff\xff'), (7290, b'\xff\xe9'))):
        yield ('damaged%d' % i, {'f.ttf': font[:at] + data + font[at + len(data):]}, ['./f.ttf', '-T', 'texnansx', '-v', 'o', 'o'], BASE_ENV)
    for n in (0, 11, 300, 1200, 5000, 7300):
        yield ('cut%d' % n, {'f.ttf': font[:n]}, ['./f.ttf', '-T', 'texnansx', 'o'], BASE_ENV)
