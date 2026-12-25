"""dviselect: select pages from a DVI file by count registers, absolute index, or even/odd."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'seetexk', 'tests')


def cases():
    play = open(os.path.join(SRC, 'play.dvi'), 'rb').read()
    playtate = open(os.path.join(SRC, 'playtate.dvi'), 'rb').read()

    yield 'upstream-out-of-range', {'play.dvi': play}, ['=25', 'play.dvi', 'out.dvi'], {}
    yield 'upstream-count-15-25', {'play.dvi': play}, ['15:25', 'play.dvi', 'out.dvi'], {}
    yield 'upstream-abs-5-15', {'play.dvi': play}, ['=5:15', 'play.dvi', 'out.dvi'], {}
    yield 'upstream-ptex', {'playtate.dvi': playtate}, ['=5:15', 'playtate.dvi', 'out.dvi'], {}
    yield 'even-pages', {'play.dvi': play}, ['even', 'play.dvi', 'out.dvi'], {}
    yield 'odd-silent', {'play.dvi': play}, ['-s', 'odd', '-i', 'play.dvi', '-o', 'out.dvi'], {}
    yield 'multi-range-stdout', {'play.dvi': play}, ['=1:3,=18:', 'play.dvi'], {}
    yield 'upper-only', {'play.dvi': play}, ['=:4', 'play.dvi', 'out.dvi'], {}
    yield 'star-all', {'play.dvi': play}, ['*', 'play.dvi', 'out.dvi'], {}
    yield 'no-args', {}, [], {}
    yield 'missing-file', {}, ['1:5', 'nosuch.dvi'], {}
    yield 'bad-spec', {'play.dvi': play}, ['1::2', 'play.dvi'], {}
    # Regression: truncated bop counters fail with `unexpected EOF, help` before emitting bop
    yield 'trunc-in-bop', {'play.dvi': play[:65]}, ['even', 'play.dvi', 'out.dvi'], {}
