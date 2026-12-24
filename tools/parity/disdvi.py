"""disdvi: disassemble TeX DVI, pTeX/upTeX DVI, and XeTeX XDV files."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dvi2tty', 'dvi2tty-src', 'test')


def _rd(name):
    return open(os.path.join(SRC, name), 'rb').read()


def cases():
    yield 'ligtest-noext', {'ligtest.dvi': _rd('ligtest.dvi')}, ['ligtest'], {}
    yield 'ptex1', {'ptex1.dvi': _rd('ptex1.dvi')}, ['ptex1.dvi'], {}
    yield 'uptex1', {'uptex1.dvi': _rd('uptex1.dvi')}, ['uptex1.dvi'], {}
    yield 'ptex2-Eu', {'ptex2.dvi': _rd('ptex2.dvi')}, ['-p', '-Eu', 'ptex2.dvi'], {}
    yield 'ptex2-Ee', {'ptex2.dvi': _rd('ptex2.dvi')}, ['-p', '-Ee', 'ptex2.dvi'], {}
    yield 'ptex2-Es', {'ptex2.dvi': _rd('ptex2.dvi')}, ['-p', '-Es', 'ptex2.dvi'], {}
    yield 'ptex2-Ej', {'ptex2.dvi': _rd('ptex2.dvi')}, ['-p', '-Ej', 'ptex2.dvi'], {}
    yield 'uptex2-Eu', {'uptex2.dvi': _rd('uptex2.dvi')}, ['-u', '-Eu', 'uptex2.dvi'], {}
    yield 'table', {'table.dvi': _rd('table.dvi')}, ['table.dvi'], {}
    yield 'help', {}, ['-h'], {}
    yield 'bad-opt', {}, ['-Z'], {}
    yield 'too-many', {'table.dvi': _rd('table.dvi')}, ['table.dvi', 'table.dvi'], {}
    yield 'missing', {}, ['nosuch.dvi'], {}
