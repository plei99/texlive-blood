"""psresize: scale and reposition pages to a new paper size."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'psutils')
PLAY_PS = os.path.join(SRC, 'tests', 'play.ps')
DATA = os.path.join(SRC, 'data')


def cases():
    play = open(PLAY_PS, 'rb').read()
    env = {'PSUTILSINPUTS': DATA}
    yield 'a4-to-a5', {'play.ps': play}, ['-Pa4', '-pa5', 'play.ps'], env
    yield 'letter-to-a4-file', {'play.ps': play}, ['-Pletter', '-pa4', 'play.ps', 'out.ps'], env
    yield 'quiet-dims', {'play.ps': play}, ['-q', '-W8.5in', '-H11in', '-w21cm', '-h29.7cm', 'play.ps', 'out.ps'], env
    yield 'rotate-better', {'play.ps': play}, ['-W11in', '-H8.5in', '-pa4', 'play.ps', 'out.ps'], env
    yield 'no-input-size', {'play.ps': play}, ['-pa4', 'play.ps'], env
    yield 'bad-paper', {'play.ps': play}, ['-pnosuch', 'play.ps'], env
    yield 'no-paper-cfg', {'play.ps': play}, ['-Pa4', '-pa5', 'play.ps'], {}
    yield 'missing-file', {}, ['-Pa4', '-pa5', 'nosuch.ps'], env
