# TeX Live 2026 in Blood

The compiled programs of [TeX Live](https://tug.org/texlive/) 2026, rewritten from C, C++ and WEB
in [Blood](https://blood-lang.org/). The TeX, LaTeX and Lua files of a TeX Live installation are
used as they are.

All 156 programs that the source builds without X11 and OpenGL are here, written by hand: typed structures, owned data
and slices, services and tasks. The libraries are in `lib/`, the programs in `cmd/`. A few binaries hold many programs each and
choose one by the name they are called by. What they do differently from the originals is listed in
[docs/differences.md](docs/differences.md).

It runs on macOS on Apple silicon only.

## Build

```sh
scripts/fetch-source.sh        # TeX Live source and Blood toolchain, into gitignored folders
tools/make.py                  # all programs, into texlive-release/bin/new; needs the release, whose files train the build
tools/make.py engine tl        # or only some binaries
tools/refbuild/build.sh        # native build: runs upstream's tests, and stands in for programs the release lacks
tools/parity/refbin.sh         # installs those programs
```

## Test and measure

```sh
tools/refbuild/check.sh vendor/build-base            # upstream's tests on the native build
tools/check.sh                                       # upstream's tests on the programs here
tools/parity/run.py bibtex                           # thousands of runs next to the release, byte by byte
tools/bench/bench.py                                 # speed and output against the official binaries
tools/bench/profile.py CASE BINARY                   # where the time goes; needs symbols
```

`bench.py` expects an official TeX Live 2026 installation in `texlive-release/`.

## Speed

Median of 11 runs against the official TeX Live 2026 binaries on an Apple M5 Pro that had other work to do.
The output is byte-identical.

| Program | Release | Here | Times as fast |
|---|---|---|---|
| Plain TeX | 157 ms | 82 ms | 1.9 |
| LaTeX to DVI | 202 ms | 98 ms | 2.1 |
| LaTeX to PDF | 425 ms | 211 ms | 2.0 |
| LaTeX to PDF, a paper with figures | 743 ms | 311 ms | 2.4 |
| upLaTeX | 237 ms | 102 ms | 2.3 |
| XeLaTeX to XDV | 356 ms | 142 ms | 2.5 |
| xdvipdfmx | 150 ms | 41 ms | 3.6 |
| xdvipsk | 43 ms | 19 ms | 2.3 |
| MetaPost, figures | 295 ms | 127 ms | 2.3 |
| METAFONT | 49 ms | 33 ms | 1.5 |

| Binary | Release programs it replaces | Size here |
|---|---|---|
| TeX, e-TeX, pdfTeX, XeTeX, HiTeX, the Japanese TeXs and texprof | 34.4 MB | 3.20 MB |
| METAFONT, MetaPost and its Japanese versions, xdvipdfmx | 9.21 MB | 4.09 MB |

## Not here

- `xdvi`, `pdfopen` and `pdfclose` need X11, and `asy` needs OpenGL: not built.
- `biber`, `xindy` and `luametatex` are not in the TeX Live source tree: not built.
