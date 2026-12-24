"""dvi2tty: preview TeX/pTeX/upTeX DVI files as plain text."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dvi2tty', 'dvi2tty-src', 'test')


def _rd(name):
    return open(os.path.join(SRC, name), 'rb').read()


def cases():
    test = _rd('test.dvi')
    lig = _rd('ligtest.dvi')
    tbl = _rd('table.dvi')
    ptex1 = _rd('ptex1.dvi')
    uptex1 = _rd('uptex1.dvi')

    # Upstream dvi2tty.test cases (all 26!)
    yield 'test-default', {'test.dvi': test}, ['test.dvi'], {}
    yield 'test-c', {'test.dvi': test}, ['-c', 'test.dvi'], {}
    yield 'test-s', {'test.dvi': test}, ['-s', 'test.dvi'], {}
    yield 'test-u', {'test.dvi': test}, ['-u', 'test.dvi'], {}
    yield 'test-Eu', {'test.dvi': test}, ['-Eu', 'test.dvi'], {}

    yield 'lig-noext', {'ligtest.dvi': lig}, ['ligtest'], {}
    yield 'lig-u', {'ligtest.dvi': lig}, ['-u', 'ligtest'], {}
    yield 'lig-Eu', {'ligtest.dvi': lig}, ['-Eu', 'ligtest'], {}

    yield 'table-default', {'table.dvi': tbl}, ['table.dvi'], {}
    yield 'table-c', {'table.dvi': tbl}, ['-c', 'table.dvi'], {}
    yield 'table-s', {'table.dvi': tbl}, ['-s', 'table.dvi'], {}
    yield 'table-u', {'table.dvi': tbl}, ['-u', 'table.dvi'], {}
    yield 'table-u-C', {'table.dvi': tbl}, ['-u', '-C', 'table.dvi'], {}
    yield 'table-Eu', {'table.dvi': tbl}, ['-Eu', 'table.dvi'], {}
    yield 'table-Eu1', {'table.dvi': tbl}, ['-Eu1', 'table.dvi'], {}
    yield 'table-Eu-C', {'table.dvi': tbl}, ['-Eu', '-C', 'table.dvi'], {}
    yield 'table-Eu-a', {'table.dvi': tbl}, ['-Eu', '-a', 'table.dvi'], {}

    # CJK by pTeX / upTeX
    yield 'ptex1-A-Eu', {'ptex1.dvi': ptex1}, ['-A', '-Eu', '-w100', '-o', 'out.tty', 'ptex1.dvi'], {}
    yield 'ptex1-J-Eu', {'ptex1.dvi': ptex1}, ['-J', '-Eu', '-w100', '-o', 'out.tty', 'ptex1.dvi'], {}
    yield 'ptex1-A-Ee', {'ptex1.dvi': ptex1}, ['-A', '-Ee', '-w100', 'ptex1.dvi'], {}
    yield 'ptex1-A-Es', {'ptex1.dvi': ptex1}, ['-A', '-Es', '-w100', 'ptex1.dvi'], {}
    yield 'ptex1-A-Ej', {'ptex1.dvi': ptex1}, ['-A', '-Ej', '-w100', 'ptex1.dvi'], {}
    yield 'ptex1-A-Ee-file', {'ptex1.dvi': ptex1}, ['-A', '-Ee', '-w100', '-o', 'out.tty', 'ptex1.dvi'], {}
    yield 'ptex1-A-Es-file', {'ptex1.dvi': ptex1}, ['-A', '-Es', '-w100', '-o', 'out.tty', 'ptex1.dvi'], {}
    yield 'ptex1-A-Ej-file', {'ptex1.dvi': ptex1}, ['-A', '-Ej', '-w100', '-o', 'out.tty', 'ptex1.dvi'], {}
    yield 'uptex1-U-Eu', {'uptex1.dvi': uptex1}, ['-U', '-Eu', '-w100', '-o', 'out.tty', 'uptex1.dvi'], {}
    yield 'uptex1-J-Eu', {'uptex1.dvi': uptex1}, ['-J', '-Eu', '-w100', '-o', 'out.tty', 'uptex1.dvi'], {}

    # fntdef positions
    for n in ['0', '1', '2', '3']:
        yield f'fntdef{n}', {f'fntdef{n}.dvi': _rd(f'fntdef{n}.dvi')}, [f'fntdef{n}.dvi'], {}

    # Extra options: -w, -l, -b, -p, -P, -e, -v, DVI2TTY env, errors
    yield 'opt-width-l-b', {'test.dvi': test}, ['-w60', '-l', '-b[]', 'test.dvi'], {}
    yield 'opt-pages', {'table.dvi': tbl}, ['-P1:2', '-l', 'table.dvi'], {}
    yield 'opt-env', {'test.dvi': test}, ['test.dvi'], {'DVI2TTY': 'w72 l'}
    yield 'help', {}, ['-h'], {}
    yield 'missing', {}, ['nosuch.dvi'], {}
    yield 'bad-width', {'test.dvi': test}, ['-w10', 'test.dvi'], {}
    yield 'conflict-JA', {'test.dvi': test}, ['-J', '-A', 'test.dvi'], {}
