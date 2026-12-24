"""psbook: rearrange PostScript pages into booklet signatures."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'psutils')
PLAY_PS = os.path.join(SRC, 'tests', 'play.ps')


def cases():
    play = open(PLAY_PS, 'rb').read()
    yield 'default-stdout', {'play.ps': play}, ['play.ps'], {}
    yield 'sig4-file', {'play.ps': play}, ['-s4', 'play.ps', 'out.ps'], {}
    yield 'sig8-quiet', {'play.ps': play}, ['-q', '-s8', 'play.ps', 'out.ps'], {}
    yield 'sig12-stdout', {'play.ps': play}, ['-s', '12', 'play.ps'], {}
    yield 'version', {}, ['-v'], {}
    yield 'bad-sig', {'play.ps': play}, ['-s3', 'play.ps'], {}
    yield 'bad-sig0', {'play.ps': play}, ['-s0', 'play.ps'], {}
    yield 'bad-opt', {}, ['-z'], {}
    yield 'missing-file', {}, ['nosuch.ps'], {}
    yield 'too-many-args', {'play.ps': play}, ['play.ps', 'a.ps', 'b.ps'], {}
