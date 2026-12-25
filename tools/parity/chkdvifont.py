"""chkdvifont: inspect DVI, TFM/JFM/OFM, VF, GF, PK font files and check AMS fonts."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dviout-util', 'tests')


def rd(name):
    return open(os.path.join(SRC, name), 'rb').read()


def cases():
    yield 'usage-noargs', {}, [], {}
    yield 'dvi-oldindep-c', {'oldindep.dvi': rd('oldindep.dvi')}, ['-c', './oldindep.dvi'], {}
    yield 'dvi-oldindep-default', {'oldindep.dvi': rd('oldindep.dvi')}, ['oldindep'], {}
    yield 'dvi-oldindep-silent', {'oldindep.dvi': rd('oldindep.dvi')}, ['-s', 'oldindep.dvi'], {}
    yield 'tfm-jis', {'jis.tfm': rd('jis.tfm')}, ['-c', 'jis.tfm'], {}
    yield 'tfm-jis-verbose', {'jis.tfm': rd('jis.tfm')}, ['-c', '-v', 'jis.tfm'], {}
    yield 'tfm-eufm10', {'eufm10.tfm': rd('eufm10.tfm')}, ['-c', 'eufm10.tfm'], {}
    yield 'pk-cmr10', {'cmr10.pk': rd('cmr10.pk')}, ['-c', 'cmr10.pk'], {}
    yield 'vf-upjisr', {'upjisr-h.vf': rd('upjisr-h.vf')}, ['-c', 'upjisr-h.vf'], {}
    yield 'jfm-uparse', {'uparse.tfm': rd('uparse.tfm')}, ['-c', 'uparse.tfm'], {}
    yield 'jfm-skipjfmp', {'skipjfmp.tfm': rd('skipjfmp.tfm')}, ['-c', 'skipjfmp.tfm'], {}
    yield 'jfm-upp3', {'upphirakakuw3-h.tfm': rd('upphirakakuw3-h.tfm')}, ['-c', 'upphirakakuw3-h.tfm'], {}
    yield 'jfm-upp6', {'upphirakakuw6-h.tfm': rd('upphirakakuw6-h.tfm')}, ['-c', 'upphirakakuw6-h.tfm'], {}
    yield 'user-fontdata', {'eufm10.tfm': rd('eufm10.tfm'), 'f.dat': b'# custom\neufm10 8F256EB2 11111111\n'}, ['-c', '-Ff.dat', 'eufm10.tfm'], {}
    yield 'bad-opt', {'jis.tfm': rd('jis.tfm')}, ['-z', 'jis.tfm'], {}
    yield 'missing-file', {}, ['nosuch.dvi'], {}
    yield 'bad-dvi', {'b.dvi': b'\x00' * 30}, ['b.dvi'], {}
    # Regression: non-UTF-8 raw bytes and NUL truncation in bad font_data_file error
    yield 'bad-fontdata-raw', {'f.dat': b'1\xf4\x00rest\n', 'b.dvi': b'\x00' * 30}, ['-cf', 'f.dat', 'b.dvi'], {}
