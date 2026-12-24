"""dvitodvi: rearrange and scale pages of a DVI file."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'seetexk', 'tests')


def cases():
    play = open(os.path.join(SRC, 'play.dvi'), 'rb').read()
    playtate = open(os.path.join(SRC, 'playtate.dvi'), 'rb').read()

    yield 'upstream-4up', {'play.dvi': play}, ['4:500@0+1(16.5cm,0)+2(0,28cm)+3(16.5cm,28cm)', 'play.dvi', 'out.dvi'], {}
    yield 'upstream-ptex-4up', {'playtate.dvi': playtate}, ['4:500@0+1(16.5cm,0)+2(0,28cm)+3(16.5cm,28cm)', 'playtate.dvi', 'out.dvi'], {}
    yield '2up-wh-quiet', {'play.dvi': play}, ['-q', '-w21cm', '-h29.7cm', '2:0+1(0.5w,0)', '-i', 'play.dvi', '-o', 'out.dvi'], {}
    yield 'reverse-booklet', {'play.dvi': play}, ['4:-3+0(5.5in,0),1+-2(5.5in,0)', 'play.dvi', 'out.dvi'], {}
    yield 'stdout', {'play.dvi': play}, ['2:0,1(10pt,20pt)', 'play.dvi'], {}
    yield 'no-args', {}, [], {}
    yield 'bad-spec', {'play.dvi': play}, ['0:0', 'play.dvi'], {}
    yield 'missing-file', {}, ['1:0', 'nosuch.dvi'], {}
