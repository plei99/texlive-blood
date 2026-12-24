import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LTEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
T1S = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/type1')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.pfb'], {})
    yield ('empty_file', {'empty.pfb': b''}, ['empty.pfb'], {})

    uhv = os.path.join(LTEST, 'uhvrrc8a.pfb')
    uhv_dl = os.path.join(LTEST, 'uhv_dl.pfb')
    yield ('uhv_pfb', {}, [uhv, 'dl.pfb'], {})
    yield ('uhv_pfa', {}, ['-a', uhv, 'dl.pfa'], {})
    yield ('uhv_name', {}, ['-n', 'MyDotlessJ', uhv, 'dl.pfb'], {})
    yield ('uhv_stdout', {}, ['-a', uhv], {})
    yield ('uhv_already_exists', {}, [uhv_dl], {})
    yield ('uhv_already_quiet', {}, ['-q', uhv_dl], {})

    for rel, label in [
        ('public/amsfonts/cm/cmr10.pfb', 'cmr10'),
        ('public/amsfonts/cm/cmsy10.pfb', 'cmsy10'),
        ('urw/helvetic/uhvr8a.pfb', 'uhvr8a'),
        ('urw/times/utmr8a.pfb', 'utmr8a'),
        ('urw/courier/ucrr8a.pfb', 'ucrr8a'),
    ]:
        p = os.path.join(T1S, rel)
        if os.path.exists(p):
            yield (label, {}, [p, f'{label}_dl.pfb'], {})
