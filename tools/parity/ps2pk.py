"""ps2pk: PostScript Type 1 font to TeX PK bitmap font converter."""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
TESTS = os.path.join(ROOT, 'vendor', 'texlive-20260301-source', 'texk', 'ps2pk', 'tests')
TEXMF = os.path.join(ROOT, 'texlive-release', 'texmf-dist')


def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def cases():
    sym_pfb = _read(os.path.join(TESTS, 'Symbol.pfb'))
    sym_pfa = _read(os.path.join(TESTS, 'Symbol.pfa'))
    sym_afm = _read(os.path.join(TESTS, 'Symbol.afm'))

    lm_pfb = _read(os.path.join(TEXMF, 'fonts', 'type1', 'public', 'lm', 'lmmi12.pfb'))
    lm_afm = _read(os.path.join(TEXMF, 'fonts', 'afm', 'public', 'lm', 'lmmi12.afm'))
    lm_enc = _read(os.path.join(TEXMF, 'fonts', 'enc', 'dvips', 'lm', 'lm-mathit.enc'))

    base_sym_pfb = {'Symbol.pfb': sym_pfb, 'Symbol.afm': sym_afm}
    base_sym_pfa = {'Symbol.pfa': sym_pfa, 'Symbol.afm': sym_afm}
    base_lm = {'lmmi12.pfb': lm_pfb, 'lmmi12.afm': lm_afm, 'lm-mathit.enc': lm_enc}

    # Upstream tests: Symbol.pfb & Symbol.pfa (default 10pt 300dpi)
    yield 'symbol-pfb', base_sym_pfb, ['Symbol.pfb'], {}
    yield 'symbol-pfa', base_sym_pfa, ['Symbol.pfa'], {}
    yield 'symbol-noext', base_sym_pfb, ['Symbol'], {}

    # Upstream lmmath test: lmmi12 at 600dpi with lm-mathit.enc
    yield 'lmmi12-600', base_lm, ['-elm-mathit.enc', '-X600', '-Y600', '-R600', '-S0', '-E1', '-P12.0', 'lmmi12.pfb', 'lmmi12.600pk'], {}

    # Extensions, slants, pointsizes, asymmetric DPI, magsteps, old checksum
    yield 'symbol-extended', base_sym_pfb, ['-E1.2', 'Symbol.pfb', 'sym_ext.pk'], {}
    yield 'symbol-slanted', base_sym_pfb, ['-S0.167', 'Symbol.pfb', 'sym_sl.pk'], {}
    yield 'symbol-ext-slant-pt', base_sym_pfb, ['-E0.85', '-S-0.1', '-P12.5', '-X600', 'Symbol.pfb', 'sym_combo.pk'], {}
    yield 'symbol-asym-dpi', base_sym_pfb, ['-X300', '-Y600', '-R300', 'Symbol.pfb', 'sym_asym.pk'], {}
    yield 'symbol-magstep-up', base_sym_pfb, ['-X360', '-R300', 'Symbol.pfb', 'sym_m1.pk'], {}
    yield 'symbol-magstep-down', base_sym_pfb, ['-X250', '-R300', 'Symbol.pfb', 'sym_md.pk'], {}
    yield 'symbol-old-cs', base_sym_pfb, ['-O', 'Symbol.pfb', 'sym_old.pk'], {}
    yield 'symbol-verbose-debug', base_sym_pfb, ['-v', '-d', 'Symbol.pfb', 'sym_vd.pk'], {}
    yield 'symbol-explicit-afm', {'Symbol.pfb': sym_pfb, 'alt.afm': sym_afm}, ['-aalt.afm', 'Symbol.pfb', 'sym_alt.pk'], {}

    # Real TeX Live font with SEAC / flex / rich hinting (uplr8a / URW Palladio if present)
    uplr_pfb = os.path.join(TEXMF, 'fonts', 'type1', 'urw', 'palatino', 'uplr8a.pfb')
    uplr_afm = os.path.join(TEXMF, 'fonts', 'afm', 'urw', 'palatino', 'uplr8a.afm')
    enc_8r = os.path.join(TEXMF, 'fonts', 'enc', 'dvips', 'base', '8r.enc')
    if os.path.exists(uplr_pfb) and os.path.exists(uplr_afm) and os.path.exists(enc_8r):
        yield 'uplr8a-8r-300', {
            'uplr8a.pfb': _read(uplr_pfb),
            'uplr8a.afm': _read(uplr_afm),
            '8r.enc': _read(enc_8r),
        }, ['-e8r.enc', '-X300', '-P10', 'uplr8a.pfb', 'uplr8r.300pk'], {}

    # Error / usage cases
    yield 'err-usage-none', {}, [], {}
    yield 'err-usage-extra', {}, ['a', 'b', 'c'], {}
    yield 'err-invalid-opt', {}, ['-Z', 'Symbol.pfb'], {}
    yield 'err-missing-optarg', {}, ['-X'], {}
    # Note: ref/ps2pk SIGABRTs on missing *.pfb due to free(argv[0]) when newname() returns name unchanged.
    yield 'err-missing-ps', {}, ['nosuchfont_xyz.pfa'], {}
    yield 'err-missing-afm', {'onlyps.pfb': sym_pfb}, ['onlyps.pfb'], {}
    yield 'err-missing-enc', base_sym_pfb, ['-enosuch_xyz.enc', 'Symbol.pfb'], {}
    yield 'err-afm-bad-width', {'Symbol.pfb': sym_pfb, 'Symbol.afm': sym_afm.replace(b'WX 329', b'WY 329', 1)}, ['Symbol.pfb'], {}
    yield 'afm-non-ident-glyph', {'Symbol.pfb': sym_pfb, 'Symbol.afm': sym_afm.replace(b'N angleleft', b'N !ngleleft', 1)}, ['Symbol.pfb'], {}
    yield 'pfb-seg1-shifted', {'Symbol.pfb': sym_pfb.replace(b'/version', b'/v\tersion', 1), 'Symbol.afm': sym_afm}, ['Symbol.pfb'], {}
