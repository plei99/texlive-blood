"""dvidvi: rearrange, select, and combine pages of a DVI file."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
DVIDVI_TESTS = os.path.join(SRC, 'texk', 'dvidvi', 'tests')


def cases():
    play = open(os.path.join(DVIDVI_TESTS, 'play.dvi'), 'rb').read()
    playtate = open(os.path.join(DVIDVI_TESTS, 'playtate.dvi'), 'rb').read()

    yield 'upstream-play', {'play.dvi': play}, ['-f', '5', '-l', '@25', '-m4:-3,0(6,0)', 'play', 'playout'], {}
    yield 'upstream-playtate', {'playtate.dvi': playtate}, ['-f', '5', '-l', '@25', '-m4:-3,0(6,0)', 'playtate', 'playout'], {}
    yield '2up-cm-stdout', {'play.dvi': play}, ['-m', '2:0,1(14.85cm,0cm)', 'play.dvi'], {}
    yield 'reverse-all', {'play.dvi': play}, ['-r', 'play', 'out.dvi'], {}
    yield 'even-only', {'play.dvi': play}, ['-m', '2:1', 'play', 'out'], {}
    yield 'include-exclude', {'play.dvi': play}, ['-i', '1..5,8,10..12', '-x', '3..4,11', 'play', 'out'], {}
    yield 'maxpages-pagemod', {'play.dvi': play}, ['-n', '8', '-p', '4', 'play', 'out'], {}
    yield 'jumping', {'play.dvi': play}, ['-j', '-n', '6', 'play', 'out'], {}
    yield 'units-pt-mm-in', {'play.dvi': play}, ['-m', '2:0(10pt,2mm),1(5.5in,1pc)', 'play', 'out'], {}
    yield 'help', {}, ['-?'], {}
    yield 'no-args', {}, [], {}
    yield 'bad-opt', {'play.dvi': play}, ['-z', 'play'], {}
    yield 'missing-file', {}, ['nosuch'], {}
    yield 'no-input', {}, ['-r'], {}
