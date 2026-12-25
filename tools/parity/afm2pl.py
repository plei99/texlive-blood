"""afm2pl: upstream logo10 test, real distribution AFMs + encodings + ligs, transforms, letterspacing, and errors."""
import os
from run import ROOT

SRC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/afm2pl/tests')
DIST = os.path.join(ROOT, 'texlive-release/texmf-dist')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


SYN_AFM = """StartFontMetrics 2.0
FontName TestFont-Regular
EncodingScheme AdobeStandardEncoding
ItalicAngle -12.5
IsFixedPitch false
XHeight 450
StartCharMetrics 8
C 32 ; WX 250 ; N space ; B 0 0 0 0 ;
C 48 ; WX 500 ; N zero ; B 40 -10 460 680 ;
C 65 ; WX 722 ; N A ; B 15 0 706 674 ;
C 86 ; WX 722 ; N V ; B 16 -14 705 662 ;
C 102 ; WX 333 ; N f ; B 20 0 383 683 ; L i fi ; L f ff ;
C 105 ; WX 278 ; N i ; B 37 0 242 683 ;
C -1 ; WX 556 ; N fi ; B 31 0 521 683 ;
C -1 ; WX 667 ; N ff ; B 31 0 620 683 ;
EndCharMetrics
StartKernData
StartKernPairs 3
KPX A V -80
KPX V A -70
KPX f i 20
EndKernPairs
EndKernData
EndFontMetrics
"""

SYN_ENC = """% LIGKERN || = 127 ; space {} * ; * {} space ; A <> zero ;
/TestEnc [
""" + '\n'.join(['/space' if i == 32 else '/zero' if i == 48 else '/A' if i == 65 else '/V' if i == 86 else '/f' if i == 102 else '/i' if i == 105 else '/fi' if i == 11 else '/ff' if i == 12 else '/missingglyph' if i == 200 else '/.notdef' for i in range(256)]) + '\n] def\n'

SYN_LIG = """% custom lig file
|| = 127 ;
A V =: ff ;
space {} * ;
"""


def cases():
    logo = read(os.path.join(SRC, 'logo10.afm'))
    yield 'upstream-logo10', {'logo10.afm': logo}, ['-l', '0', 'logo10', 'logo10.pl'], {}
    yield 'logo10-default-out', {'logo10.afm': logo}, ['-l', '0', 'logo10.afm'], {}
    yield 'syn-basic', {'t.afm': SYN_AFM}, ['-l', '0', 't.afm'], {}
    yield 'syn-octal', {'t.afm': SYN_AFM}, ['-l', '0', '-o', 't.afm', 'toct.pl'], {}
    yield 'syn-extend-slant', {'t.afm': SYN_AFM}, ['-l', '0', '-e', '1.2', '-s', '0.167', 't.afm', 'tx.pl'], {}
    yield 'syn-afm2tfm-dims', {'t.afm': SYN_AFM}, ['-l', '0', '-f', 'afm2tfm', 't.afm', 'tcompat.pl'], {}
    yield 'syn-custom-dims', {'t.afm': SYN_AFM}, ['-l', '0', '-f', '200,100,111,1000,333', 't.afm', 'tdims.pl'], {}
    yield 'syn-enc-ligkern', {'t.afm': SYN_AFM, 'test.enc': SYN_ENC}, ['-n', '-p', 'test.enc', '-V', 't.afm', 'tenc.pl'], {}
    yield 'syn-custom-lig', {'t.afm': SYN_AFM, 'c.lig': SYN_LIG}, ['-n', '-l', 'c.lig', 't.afm', 'tlig.pl'], {}
    yield 'syn-letterspace', {'t.afm': SYN_AFM, 'pre.lig': 'space {} * ;\n', 'post.lig': 'A {} V ;\n'}, ['-n', '-m', '50', '-l', 'pre.lig', '-L', 'post.lig', 't.afm', 'tls.pl'], {}
    yield 'syn-letterspace-keepligs', {'t.afm': SYN_AFM, 'pre.lig': 'space {} * ;\n', 'post.lig': 'A {} V ;\n'}, ['-n', '-m', '50', '-k', '-l', 'pre.lig', '-L', 'post.lig', 't.afm', 'tlsk.pl'], {}
    yield 'err-bad-line', {'t.afm': 'StartFontMetrics 2.0\nStartCharMetrics 1\nC 65 ; WX bad ; N A ;\n'}, ['-l', '0', 't.afm', 't.pl'], {}
    yield 'err-no-count', {'t.afm': 'StartFontMetrics 2.0\nC 65 ; WX 500 ; N A ; B 0 0 1 1 ;\n'}, ['-l', '0', 't.afm', 't.pl'], {}
    yield 'err-nul-line', {'t.afm': b'StartFontMetrics 2.0\nStartCharMetrics 1\nC 65 ; WX 500 ;\x00 N A ; B 0 0 1 1 ;\n'}, ['-l', '0', 't.afm', 't.pl'], {}
    # Real font from texlive-release if present
    ptmr = os.path.join(DIST, 'fonts/afm/urw/times/utmr8a.afm')
    if os.path.exists(ptmr):
        yield 'real-utmr8a', {}, ['-l', '0', 'utmr8a', 'utmr8a.pl'], {}
        yield 'real-utmr8a-t1', {}, ['-p', 'ec.enc', 'utmr8a', 'utmr8a_ec.pl'], {}
    for a in ([], ['--help'], ['--version'], ['-h'], ['-v'], ['-e', '0.001', 't.afm'], ['nosuch.afm']):
        yield 'args-' + '_'.join(a), {}, a, {}
