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

Median of 15 runs against the official TeX Live 2026 binaries on an Apple M5 Pro. The output is byte-identical.

| Program | Release | Here | Times as fast | by CPU time |
|---|---|---|---|---|
| Plain TeX | 127 ms | 57 ms | 2.2 | 2.2 |
| Plain TeX, long listing | 140 ms | 72 ms | 1.9 | 1.9 |
| LaTeX to PDF | 289 ms | 123 ms | 2.4 | 1.9 |
| LaTeX to PDF, a paper with figures | 554 ms | 158 ms | 3.5 | 2.5 |
| LaTeX to DVI | 133 ms | 56 ms | 2.4 | 2.4 |
| XeLaTeX | 277 ms | 88 ms | 3.1 | 3.1 |
| LuaLaTeX | 1042 ms | 483 ms | 2.2 | 2.2 |
| upLaTeX | 167 ms | 67 ms | 2.5 | 2.5 |
| texlua, a script of plain Lua | 265 ms | 172 ms | 1.5 | 1.5 |
| MetaPost, figures | 222 ms | 92 ms | 2.4 | 2.4 |
| METAFONT | 35 ms | 16 ms | 2.1 | 2.2 |
| BibTeX | 126 ms | 50 ms | 2.5 | 2.5 |
| upBibTeX | 121 ms | 53 ms | 2.3 | 2.3 |
| makeindex | 85 ms | 35 ms | 2.5 | 2.5 |
| mendex | 4220 ms | 242 ms | 17.5 | 17.5 |
| dvips | 153 ms | 38 ms | 4.0 | 4.1 |
| xdvipdfmx | 125 ms | 25 ms | 4.9 | 2.0 |
| dvicopy | 198 ms | 22 ms | 9.0 | 9.2 |
| tangle | 68 ms | 7.5 ms | 9.0 | 9.5 |
| weave | 135 ms | 20 ms | 6.9 | 7.1 |
| gftopk | 49 ms | 4.7 ms | 10.4 | 11.2 |
| `tex`, start-up only | 1.1 ms | 1.3 ms | 0.9 | 0.8 |

PDF output, `dvipng` and `xdvipdfmx` use several threads, so they gain more by the clock than in CPU time, and take more memory: 100 MB instead of
40 MB for the paper.

The small programs were measured in CPU cycles on the cases of their tests and on larger documents (`tools/bench/sweep.py`,
`tools/bench/large.py`): 113 of 146 are at least twice as fast. For most of the others a run is nearly all start-up, which takes 0.2 ms more than
the original's; `cfftot1`, `autosp` and the Type 1 tools stay below that on real work too, at 1.2 to 1.9 times.
LuajitTeX runs LaTeX at 1.7 to 1.8 times the speed of a native build. With `--jiton` it compiles loops to machine code as LuaJIT does: on 30
benchmarks (`tools/bench/luajit.py`) it takes 1.04 times as long as the original on average, 0.4 to 1.7 times on single ones.

## Size

Apple silicon part of each binary, without symbols. Programs that the release lacks are compared with a native build.

| Binary | Holds | Originals | Here | Part |
|---|---|---|---|---|
| `texttools` | bibtexu, upmendex, checkers, MusiXTeX tools, gregorio, TeX4ht | 52.61 MB | 4.93 MB | 9% |
| `engine` | TeX, e-TeX, pdfTeX, XeTeX, HiTeX, Aleph, the Japanese TeXs, texprof | 35.14 MB | 4.41 MB | 13% |
| `luajit` | mflua, mfluajit, xdvipsk | 9.97 MB | 3.90 MB | 39% |
| `fonttools` | LCDF Typetools, t1utils | 5.95 MB | 2.52 MB | 42% |
| `dvipic` | dvipng, dvisvgm | 4.62 MB | 2.12 MB | 46% |
| `dvitools` | DVI and PostScript tools | 2.99 MB | 1.39 MB | 47% |
| `tl` | BibTeX, makeindex, dvips, HINT, SyncTeX, font and kpathsea tools | 7.75 MB | 3.61 MB | 47% |
| `metafont` | METAFONT, MetaPost and its Japanese versions, xdvipdfmx | 9.21 MB | 4.54 MB | 49% |
| `luatex` | LuaTeX, LuaHBTeX | 14.88 MB | 7.39 MB | 50% |
| `luajittex` | LuajitTeX, LuajitHBTeX | 14.90 MB | 7.73 MB | 52% |
| `webtools` | WEB, CWEB and Omega font tools, patgen | 2.82 MB | 1.41 MB | 50% |
| all | | 160.9 MB | 44.0 MB | 27% |

`mflua-nowin` and `mfluajit-nowin` count as originals of their own here, as `mf-nowin` does; counted once with `mflua` and `mfluajit`, `luajit` is at 59%.
The native `bibtexu`, `upmendex` and XeTeX each carry a copy of ICU and its data; the programs here use the system's.

## Not here

- `xdvi`, `pdfopen` and `pdfclose` need X11, and `asy` needs OpenGL: not built.
- `biber`, `xindy` and `luametatex` are not in the TeX Live source tree: not built.
