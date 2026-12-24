"""dvibook: rearrange DVI pages into booklet signatures (including pTeX right-hand binding)."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'seetexk', 'tests')


def cases():
    play = open(os.path.join(SRC, 'play.dvi'), 'rb').read()
    playtate = open(os.path.join(SRC, 'playtate.dvi'), 'rb').read()

    yield 'default-sig', {'play.dvi': play}, ['play.dvi', 'out.dvi'], {}
    yield 'sig4', {'play.dvi': play}, ['-s4', 'play.dvi', 'out.dvi'], {}
    yield 'sig8-quiet-io', {'play.dvi': play}, ['-q', '-s8', '-i', 'play.dvi', '-o', 'out.dvi'], {}
    yield 'stdout', {'play.dvi': play}, ['-s4', 'play.dvi'], {}
    yield 'ptex-sig4', {'playtate.dvi': playtate}, ['-s4', 'playtate.dvi', 'out.dvi'], {}
    yield 'ptex-righty', {'playtate.dvi': playtate}, ['-r', '-s4', 'playtate.dvi', 'out.dvi'], {}
    yield 'bad-sig3', {'play.dvi': play}, ['-s3', 'play.dvi'], {}
    yield 'bad-sig0', {'play.dvi': play}, ['-s0', 'play.dvi'], {}
    yield 'missing-file', {}, ['nosuch.dvi'], {}
    yield 'bad-dvi', {'b.dvi': b'\x00' * 20}, ['b.dvi'], {}
