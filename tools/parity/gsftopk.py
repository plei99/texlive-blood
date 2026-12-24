"""gsftopk: PostScript font to PK via Ghostscript (with and without gs on PATH)."""
import os
import stat

GSDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'gsftopk')

MOCK_GS_SCRIPT = b"""#!/opt/homebrew/bin/bash
read design
read chars
echo "V10.02.1"
for c in $chars; do
  if [ "$c" -eq 65 ]; then
    # Larger glyph that triggers RLE + row repeat
    echo "#^ $c -1 0 15 15 16.0"
    printf "P4\\n20 20\\n"
    printf "\\x00\\x00\\x00\\x00\\x00\\x00\\x1f\\xf8\\x00\\x10\\x08\\x00\\x10\\x08\\x00\\x10\\x08\\x00\\x1f\\xf8\\x00\\x10\\x08\\x00\\x10\\x08\\x00\\x10\\x08\\x00\\x10\\x08\\x00\\x1f\\xf8\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00"
  elif [ "$c" -eq 66 ]; then
    # Empty glyph
    echo "#^ $c 0 0 2 2 5.0"
    printf "P4\\n6 6\\n"
    printf "\\x00\\x00\\x00\\x00\\x00\\x00"
  else
    echo "#^ $c 0 0 3 3 4.0"
    printf "P4\\n7 7\\n"
    printf "\\x00\\x00\\x3c\\x24\\x3c\\x00\\x00"
  fi
done
"""


def _setup_mock_gs():
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'build', 'agents', 'dvitools', 'mock_gs_bin')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'gs')
    with open(p, 'wb') as f:
        f.write(MOCK_GS_SCRIPT)
    os.chmod(p, 0o755)
    return os.path.abspath(d)


def cases():
    mock_dir = _setup_mock_gs()
    env_no_gs = {'TEXPSHEADERS': GSDIR + ':'}
    env_with_gs = {'TEXPSHEADERS': GSDIR + ':', 'PATH': mock_dir + ':' + os.environ.get('PATH', '')}

    yield 'version', {}, ['--version'], {}
    yield 'help', {}, ['--help'], {}
    yield 'test-found', {}, ['-t', 'ptmr8r'], {}
    yield 'test-missing', {}, ['-t', 'nosuchfontxyz'], {}
    yield 'test-mapfile', {'my.map': b'myfont MyFont-Roman\n'}, ['-t', '--mapfile=my.map', 'myfont'], {'TEXFONTMAPS': '.:'}
    yield 'no-render-ps', {}, ['--mapline=ptmr8r Times-Roman', 'ptmr8r', '300'], {'TEXPSHEADERS': '/nonexistent'}
    yield 'no-gs-on-path', {}, ['--mapline=ptmr8r Times-Roman', 'ptmr8r', '300'], env_no_gs
    yield 'no-gs-quiet', {}, ['-q', '--mapline=ptmr8r Times-Roman', 'ptmr8r', '300'], env_no_gs
    yield 'with-mock-gs-300', {}, ['--mapline=ptmr8r Times-Roman', 'ptmr8r', '300'], env_with_gs
    yield 'with-mock-gs-dosnames-q', {}, ['-q', '--dosnames', '--mapline=ptmr8r Times-Roman', 'ptmr8r', '600'], env_with_gs
    yield 'err-missing-args', {}, [], {}
    yield 'err-missing-dpi', {}, ['ptmr8r'], {}
    yield 'err-both-map', {}, ['--mapfile=a', '--mapline=b', 'ptmr8r', '300'], {}
    yield 'err-bad-opt', {}, ['-Z'], {}
    yield 'err-mapline-mismatch', {}, ['--mapline=otherfont Foo', 'ptmr8r', '300'], {}
