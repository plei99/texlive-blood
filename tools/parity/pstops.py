"""pstops: general PostScript page rearrangement with specs."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'psutils')
PLAY_PS = os.path.join(SRC, 'tests', 'play.ps')
DATA = os.path.join(SRC, 'data')


def cases():
    play = open(PLAY_PS, 'rb').read()
    env = {'PSUTILSINPUTS': DATA}
    yield 'upstream-2up', {'play.ps': play}, ['-pa4', '2:0L@.7(21cm,0)+1L@.7(21cm,14.85cm)', 'play.ps', 'out.ps'], env
    yield 'booklet-4', {'play.ps': play}, ['-q', '4:-3L@.7(21cm,0)+0L@.7(21cm,14.85cm),1R@.7(0,29.7cm)+-2R@.7(0,14.85cm)', 'play.ps', 'out.ps'], env
    yield 'flips-and-draw', {'play.ps': play}, ['-d2pt', '-b', '2:0H@0.5(0,0)+1V@0.5(0.5w,0.5h)', 'play.ps', 'out.ps'], env
    yield 'upside-down', {'play.ps': play}, ['-w612', '-h792', '1:0U(1w,1h)', 'play.ps'], env
    yield 'reverse-dash-spec', {'play.ps': play}, ['-0', 'play.ps', 'out.ps'], env
    yield 'version', {}, ['-v'], env
    yield 'no-paper-cfg', {'play.ps': play}, ['1:0', 'play.ps'], {}
    yield 'missing-file', {}, ['1:0', 'nosuch.ps'], env
