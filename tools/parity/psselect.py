"""psselect: select and reorder pages from a PostScript document."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'psutils')
PLAY_PS = os.path.join(SRC, 'tests', 'play.ps')


def cases():
    play = open(PLAY_PS, 'rb').read()
    yield 'range-5-15', {'play.ps': play}, ['5:15', 'play.ps', 'out.ps'], {}
    yield 'range-1-18', {'play.ps': play}, ['1:18', 'play.ps', 'out.ps'], {}
    yield 'flag-p-complex', {'play.ps': play}, ['-p1-3,0,_3-_1', 'play.ps', 'out.ps'], {}
    yield 'even-quiet', {'play.ps': play}, ['-e', '-q', 'play.ps', 'out.ps'], {}
    yield 'odd-reverse', {'play.ps': play}, ['-o', '-r', 'play.ps', 'out.ps'], {}
    yield 'reverse-range', {'play.ps': play}, ['-r', '-p2-6,10-12', 'play.ps'], {}
    yield 'open-end', {'play.ps': play}, ['-p15-', 'play.ps', 'out.ps'], {}
    yield 'open-start', {'play.ps': play}, ['-p-4', 'play.ps', 'out.ps'], {}
    yield 'descending-range', {'play.ps': play}, ['-p8-3', 'play.ps', 'out.ps'], {}
    yield 'version', {}, ['-v'], {}
    yield 'bad-range', {'play.ps': play}, ['-pabc', 'play.ps'], {}
    yield 'no-args', {}, [], {}
    yield 'missing-file', {}, ['-e', 'nosuch.ps'], {}
