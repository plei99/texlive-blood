"""dv2dt: convert binary DVI files to human-readable DTL format."""
import os
from fonts import read, WEB

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source')
TESTS = os.path.join(WEB, 'tests')
DVIDVI_TESTS = os.path.join(SRC, 'texk', 'dvidvi', 'tests')


def cases():
    story = read(os.path.join(TESTS, 'story.dvi'))
    pagenum = read(os.path.join(TESTS, 'pagenum.dvi'))
    play = read(os.path.join(DVIDVI_TESTS, 'play.dvi'))
    playtate = read(os.path.join(DVIDVI_TESTS, 'playtate.dvi'))

    yield 'story-stdout', {'story.dvi': story}, ['story.dvi'], {}
    yield 'story-file', {'story.dvi': story}, ['story.dvi', 'story.dtl'], {}
    yield 'pagenum-file', {'pagenum.dvi': pagenum}, ['pagenum.dvi', 'pagenum.dtl'], {}
    yield 'play-file', {'play.dvi': play}, ['play.dvi', 'play.dtl'], {}
    yield 'playtate-file', {'playtate.dvi': playtate}, ['playtate.dvi', 'playtate.dtl'], {}
    yield 'empty-stdin', {}, [], {}
    yield 'missing-file', {}, ['nosuch.dvi'], {}
    yield 'bad-postpost-short', {'b.dvi': story[:-3]}, ['b.dvi'], {}
    yield 'bad-postpost-tail', {'b.dvi': story + b'\x01'}, ['b.dvi'], {}
    # Regression: special4 with negative i32 length copies 0 bytes; EOF inside setseq reports pushback error
    yield 'neg-special4', {'b.dvi': story[:100] + b'\xf2\x80\x00\x00\x00' + story[100:]}, ['b.dvi'], {}
    yield 'eof-in-setseq', {'b.dvi': story[:60] + b'ABC'}, ['b.dvi'], {}
