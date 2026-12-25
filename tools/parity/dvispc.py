"""dvispc: page-independent DVI special correction, inspection, and DVI <-> text."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dviout-util', 'tests')


def _rd(name):
    return open(os.path.join(SRC, name), 'rb').read()


def cases():
    # Banner / usage
    yield 'usage-noargs', {}, [], {}

    # -s: show specials (file & stdout, Japanese encodings)
    oldindep = _rd('oldindep.dvi')
    yield 'special-file', {'oldindep.dvi': oldindep}, ['-s', 'oldindep.dvi', 'out.spc'], {}
    yield 'special-stdout', {'oldindep.dvi': oldindep}, ['-s', 'oldindep.dvi'], {}
    yield 'special-es', {'spc000_es.dvi': _rd('spc000_es.dvi')}, ['-s', 'spc000_es.dvi', 'out.spc'], {}
    yield 'special-ue', {'spc000_ue.dvi': _rd('spc000_ue.dvi')}, ['-s', 'spc000_ue.dvi', 'out.spc'], {}
    yield 'special-us', {'spc000_us.dvi': _rd('spc000_us.dvi')}, ['-s', 'spc000_us.dvi', 'out.spc'], {}

    # -d (dry run) & -c (modify) across all upstream test DVIs
    for name in ['oldindep', 'under', 'tpicpn', 'tpicsh', 'reverse', 'first', 'firstpn']:
        dvi = _rd(name + '.dvi')
        yield f'dry-{name}', {name + '.dvi': dvi}, ['-d', name + '.dvi'], {}
        yield f'mod-{name}', {name + '.dvi': dvi}, ['-c', name + '.dvi', 'out.dvi'], {}

    # Default -c, no-.dvi extension, -z book padding, -v verbose
    # (Note: piping `-c` to a non-seekable stdout pipe fails in upstream dvispc.c because
    # ftell(stdout) returns -1 and corrupts BOP/POST pointers; file redirection matches.)
    yield 'mod-default-noext', {'oldindep.dvi': oldindep}, ['oldindep', 'out'], {}
    yield 'mod-book-z', {'oldindep.dvi': oldindep}, ['-c', '-z', 'oldindep.dvi', 'out.dvi'], {}
    yield 'mod-verbose', {'oldindep.dvi': oldindep}, ['-c', '-v', 'oldindep.dvi', 'out.dvi'], {}

    # -a (DVI -> text) with -J{u,s,e,U}, -t, -l, -v, -p, -r
    jis = _rd('jisx0208.dvi')
    yield 'text-oldindep', {'oldindep.dvi': oldindep}, ['-a', 'oldindep.dvi', 'out.txt'], {}
    yield 'text-oldindep-lv', {'oldindep.dvi': oldindep}, ['-a', '-l', '-v', 'oldindep.dvi'], {}
    yield 'text-oldindep-p1', {'oldindep.dvi': oldindep}, ['-a', '-p1-1', 'oldindep.dvi'], {}
    yield 'text-oldindep-r', {'oldindep.dvi': oldindep}, ['-a', '-rxxx=special/fnt=font', 'oldindep.dvi'], {}
    yield 'text-jis-Ju', {'jisx0208.dvi': jis}, ['-a', '-Ju', 'jisx0208.dvi', 'out.txt'], {}
    yield 'text-jis-Js', {'jisx0208.dvi': jis}, ['-a', '-Js', 'jisx0208.dvi', 'out.txt'], {}
    yield 'text-jis-Je', {'jisx0208.dvi': jis}, ['-a', '-Je', 'jisx0208.dvi', 'out.txt'], {}
    yield 'text-putj-Ju', {'putj.dump.dvi': _rd('putj.dump.dvi')}, ['-a', '-Ju', 'putj.dump.dvi', 'out.txt'], {}
    yield 'text-put-JU', {'put.dump.dvi': _rd('put.dump.dvi')}, ['-a', '-JU', 'put.dump.dvi', 'out.txt'], {}
    for n in ['0', '1', '2', '3']:
        yield f'text-fntdef{n}', {f'fntdef{n}.dvi': _rd(f'fntdef{n}.dvi')}, ['-a', f'fntdef{n}.dvi', 'out.txt'], {}
    yield 'text-fntdef0-dtl', {'fntdef0.dvi': _rd('fntdef0.dvi')}, ['-a', '-t', 'fntdef0.dvi', 'out.txt'], {}
    yield 'text-fntdef3-dtl', {'fntdef3.dvi': _rd('fntdef3.dvi')}, ['-a', '-t', 'fntdef3.dvi', 'out.txt'], {}

    # -x (text -> DVI)
    yield 'dvi-jis', {'jisx0208.txt': _rd('jisx0208.txt')}, ['-x', 'jisx0208.txt', 'out.dvi'], {}
    yield 'dvi-fntdef0', {'fntdef0.txt': _rd('fntdef0.txt')}, ['-x', 'fntdef0.txt', 'out.dvi'], {}
    yield 'dvi-fntdef3', {'fntdef3.txt': _rd('fntdef3.txt')}, ['-x', 'fntdef3.txt', 'out.dvi'], {}
    yield 'dvi-fntdef0-dtl', {'fntdef0-dtl.txt': _rd('fntdef0-dtl.txt')}, ['-x', 'fntdef0-dtl.txt', 'out.dvi'], {}
    yield 'dvi-fntdef3-dtl', {'fntdef3-dtl.txt': _rd('fntdef3-dtl.txt')}, ['-x', 'fntdef3-dtl.txt', 'out.dvi'], {}
    yield 'dvi-put', {'put.txt': _rd('put.txt')}, ['-x', 'put.txt', 'out.dvi'], {}

    # Errors
    yield 'err-missing', {}, ['-d', 'nosuch.dvi'], {}
    yield 'err-bad-opt', {}, ['-Q', 'oldindep.dvi'], {}
    # Regression: preserve previous command code and raw non-UTF-8 bytes in -x unknown-key error
    yield 'err-prev-code-raw', {'bad.txt': b'pre 2 25400000 473628672 1000 0 \'\'\nbop 1 0 0 0 0 0 0 0 0 0 -1\npush\ne\xc2p\n'}, ['-x', 'bad.txt', 'out.dvi'], {}
