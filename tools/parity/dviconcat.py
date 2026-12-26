"""dviconcat: concatenate multiple DVI files (including pTeX)."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'seetexk', 'tests')


def cases():
    play = open(os.path.join(SRC, 'play.dvi'), 'rb').read()
    playtate = open(os.path.join(SRC, 'playtate.dvi'), 'rb').read()

    yield 'two-files', {'a.dvi': play, 'b.dvi': play}, ['-o', 'out.dvi', 'a.dvi', 'b.dvi'], {}
    yield 'stdout', {'a.dvi': play, 'b.dvi': play}, ['a.dvi', 'b.dvi'], {}
    yield 'override-mag', {'a.dvi': play, 'b.dvi': play}, ['-m', '1200', '-o', 'out.dvi', 'a.dvi', 'b.dvi'], {}
    yield 'ptex-two', {'a.dvi': playtate, 'b.dvi': playtate}, ['-o', 'out.dvi', 'a.dvi', 'b.dvi'], {}
    yield 'missing-one', {'a.dvi': play}, ['-o', 'out.dvi', 'nosuch.dvi', 'a.dvi'], {}
    yield 'bad-first', {'a.dvi': b'\x00' * 20, 'b.dvi': play}, ['-o', 'out.dvi', 'a.dvi', 'b.dvi'], {}
    yield 'bad-opt', {}, ['-z'], {}
    yield 'trunc-bop', {'a.dvi': play[:play.index(b'\x8b') + 12]}, ['-o', 'out.dvi', 'a.dvi'], {}
