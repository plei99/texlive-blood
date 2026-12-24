import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LTEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/lcdf-typetools/tests')
OTFS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/opentype')


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.otf'], {})
    yield ('empty_file', {'empty.otf': b''}, ['empty.otf'], {})
    yield ('bad_magic', {'bad.otf': b'hello'}, ['bad.otf'], {})

    tmf = os.path.join(LTEST, 'texmfhome.otf')
    ant = os.path.join(LTEST, 'antpolt-regular.otf')
    yield ('tmf_pfa', {}, ['-a', tmf, 'tmf.pfa'], {})
    yield ('tmf_pfb', {}, ['-b', tmf, 'tmf.pfb'], {})
    yield ('tmf_default_stdout', {}, [tmf], {})
    yield ('ant_pfb', {}, [ant, 'ant.pfb'], {})
    yield ('ant_pfa', {}, ['--pfa', ant, 'ant.pfa'], {})
    yield ('ant_name', {}, ['-n', 'AntPolt-Regular', ant, 'ant.pfb'], {})
    yield ('ant_bad_name', {}, ['-n', 'NoSuchFont', ant], {})

    for rel, label in [
        ('public/tex-gyre/texgyreheros-bolditalic.otf', 'heros_bi'),
        ('public/tex-gyre/texgyreschola-regular.otf', 'schola'),
        ('public/fontawesome5/FontAwesome5Free-Solid-900.otf', 'fa5_solid'),
    ]:
        p = os.path.join(OTFS, rel)
        if os.path.exists(p):
            yield (label, {}, [p, f'{label}.pfb'], {})
