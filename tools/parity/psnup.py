"""psnup: arrange multiple PostScript pages per sheet."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'psutils')
PLAY_PS = os.path.join(SRC, 'tests', 'play.ps')
DATA = os.path.join(SRC, 'data')


def cases():
    play = open(PLAY_PS, 'rb').read()
    env = {'PSUTILSINPUTS': DATA}
    yield '2up-a4', {'play.ps': play}, ['-pa4', '-2', 'play.ps', 'out.ps'], env
    yield '4up-letter-border', {'play.ps': play}, ['-pletter', '-4', '-m1cm', '-b5pt', '-d1', 'play.ps', 'out.ps'], env
    yield '18up-a4', {'play.ps': play}, ['-pa4', '-18', 'play.ps', 'out.ps'], env
    yield 'landscape-col', {'play.ps': play}, ['-q', '-l', '-c', '-n', '4', 'play.ps', 'out.ps'], env
    yield 'seascape-flip', {'play.ps': play}, ['-r', '-f', '-d', '-2', 'play.ps', 'out.ps'], env
    yield 'explicit-scale', {'play.ps': play}, ['-pa4', '-s0.5', '-2', 'play.ps'], env
    yield 'custom-in-dims', {'play.ps': play}, ['-W8.5in', '-H11in', '-w21cm', '-h29.7cm', '-2', 'play.ps', 'out.ps'], env
    yield 'bad-nup', {'play.ps': play}, ['-n', '0', 'play.ps'], env
    yield 'bad-paper', {'play.ps': play}, ['-pnosuch', 'play.ps'], env
    yield 'no-paper-cfg', {'play.ps': play}, ['-2', 'play.ps'], {}
    yield 'missing-file', {}, ['-2', 'nosuch.ps'], env
