# Bram Stroker

*TeX Live, risen in Blood.*

The compiled programs of [TeX Live](https://tug.org/texlive/) 2026, rewritten from C, C++ and WEB
in [Blood](https://blood-lang.org/). The TeX, LaTeX and Lua files of a TeX Live installation are
used as they are.

All 156 programs that the source builds without X11 and OpenGL are here, written by hand: typed structures, owned data
and slices, services and tasks. `vlna` is called `suture` here. The libraries are in `lib/`, the programs in `cmd/`. A few binaries hold many programs each and
choose one by the name they are called by. What they do differently from the originals is listed in
[docs/differences.md](docs/differences.md).

Two programs in Perl that come with TeX Live are here too: `latexmk` and [`biber`](https://github.com/plk/biber) 2.24.
With them a document is typeset again in the time that its changes take: see [Typesetting again](#typesetting-again).

It runs on macOS on Apple silicon only.

## Build

```sh
scripts/fetch-source.sh        # TeX Live source and Blood toolchain, into gitignored folders
tools/make.py                  # all programs, into texlive-release/bin/new; needs the release, whose files train the build
tools/make.py engine tl        # or only some binaries
tools/refbuild/build.sh        # native build: runs upstream's tests, and stands in for programs the release lacks
tools/parity/refbin.sh         # installs those programs
```

## Use

```sh
tools/formats.sh                                     # makes the formats of the engines, once after each build
export PATH=$PWD/texlive-release/bin/new:$PWD/texlive-release/bin/universal-darwin:$PATH
latexmk -pdf document.tex
```

The programs find the macros and fonts of the installation in whose `bin` they are. `formats.sh` puts a `texmf.cnf` next to them, which
`kpsewhich -all` and `.fls` files then name as well; take it away before running the comparisons below.

## Test and measure

```sh
tools/refbuild/check.sh vendor/build-base            # upstream's tests on the native build
tools/check.sh                                       # upstream's tests on the programs here
tools/parity/run.py bibtex                           # thousands of runs next to the release, byte by byte
tools/bench/bench.py                                 # speed and output against the official binaries
tools/bench/profile.py CASE BINARY                   # where the time goes; needs symbols
tools/corpus/run.py check                            # long documents from GitHub, see below; needs a full TeX Live in vendor/texlive-full
```

`bench.py` expects an official TeX Live 2026 installation in `texlive-release/`.

## Speed

Median of 15 runs against the official TeX Live 2026 binaries on an Apple M5 Pro. The output is byte-identical.

| Program | Release | Here | Times as fast | by CPU time |
|---|---|---|---|---|
| Plain TeX | 119 ms | 55 ms | 2.2 | 2.2 |
| Plain TeX, long listing | 132 ms | 70 ms | 1.9 | 1.9 |
| LaTeX to PDF | 275 ms | 97 ms | 2.8 | 2.2 |
| LaTeX to PDF, a paper with figures | 531 ms | 134 ms | 4.0 | 2.6 |
| LaTeX to DVI | 127 ms | 45 ms | 2.8 | 2.8 |
| XeLaTeX | 263 ms | 77 ms | 3.4 | 3.4 |
| LuaLaTeX | 995 ms | 466 ms | 2.1 | 2.1 |
| upLaTeX | 159 ms | 55 ms | 2.9 | 2.9 |
| texlua, a script of plain Lua | 260 ms | 173 ms | 1.5 | 1.5 |
| MetaPost, figures | 216 ms | 90 ms | 2.4 | 2.4 |
| METAFONT | 34 ms | 16 ms | 2.1 | 2.2 |
| BibTeX | 115 ms | 48 ms | 2.4 | 2.4 |
| upBibTeX | 111 ms | 52 ms | 2.2 | 2.2 |
| makeindex | 83 ms | 34 ms | 2.5 | 2.5 |
| mendex | 4187 ms | 234 ms | 17.9 | 17.9 |
| dvips | 149 ms | 37 ms | 4.0 | 4.0 |
| xdvipdfmx | 121 ms | 25 ms | 4.8 | 1.9 |
| dvicopy | 175 ms | 22 ms | 8.0 | 8.2 |
| tangle | 59 ms | 7.4 ms | 7.9 | 8.4 |
| weave | 120 ms | 19 ms | 6.2 | 6.4 |
| gftopk | 39 ms | 4.8 ms | 8.2 | 9.0 |
| `tex`, start-up only | 1.1 ms | 1.3 ms | 0.9 | 0.8 |

PDF output, `dvipng` and `xdvipdfmx` use several threads, so they gain more by the clock than in CPU time, and take more memory: 100 MB instead of
40 MB for the paper.

The small programs were measured in CPU cycles on the cases of their tests and on larger documents (`tools/bench/sweep.py`,
`tools/bench/large.py`): 113 of 146 are at least twice as fast. For most of the others a run is nearly all start-up, which takes 0.2 ms more than
the original's; `cfftot1`, `autosp` and the Type 1 tools stay below that on real work too, at 1.2 to 1.9 times.
LuajitTeX runs LaTeX at 1.7 to 1.8 times the speed of a native build. With `--jiton` it compiles loops to machine code as LuaJIT does: on 30
benchmarks (`tools/bench/luajit.py`) it takes 1.04 times as long as the original on average, 0.4 to 1.7 times on single ones.

## Typesetting again

`latexmk` with our TeX goes on from the last run: TeX starts just before the first change, and as soon as all is as it was, takes over what the last run
wrote. When what follows differs only in numbers, several processes do it at the same time, from states that they foresee. What
comes out is what a run from the start would have made, but for the numbers of objects in the PDF file and the like
([docs/differences.md](docs/differences.md#tex-that-goes-on-from-its-last-run)); `tools/parity/again.py` checks this with random changes to random documents.

A document of 180 pages with `biblatex`, `hyperref`, `microtype`, figures and SyncTeX, from the command to the finished PDF file; "release" is TeX Live 2026 with its
own `latexmk` and `biber`:

| | pdfLaTeX, release | here | XeLaTeX, release | here |
|---|---|---|---|---|
| nothing changed | 67 ms | 5 ms | 67 ms | 5 ms |
| a word more | 3.7 s | 0.12 s | 3.7 s | 0.15 s |
| another section | 7.3 s | 0.5 to 0.7 s | 7.3 s | 0.9 to 1.4 s |
| another citation | 8.1 s | 0.3 to 0.4 s | 8.5 s | 0.4 to 0.7 s |
| all from the start | 11.9 s | 2.2 s | 11.7 s | 2.9 s |

`biber` alone takes 8 ms for this document's bibliography, the release 1.1 s.

## Long documents

`tools/corpus` finds long LaTeX documents on GitHub, builds them with the release and with the programs here, and compares all files that come out, PDF files object by
object. [documents.json](tools/corpus/documents.json) lists 1,558 theses, books and lecture notes of at least 60 pages, 447,000 pages in all; half of them have more than
198 pages, the longest has 10,830. Then each is changed in nine places, a word here and a section there, and what `latexmk` makes of its last run is compared with a run from the start.

| | documents | the same | time of a whole build, median |
|---|---|---|---|
| pdfLaTeX | 1,097 | 1,091 | 0.34 of the release's |
| XeLaTeX | 398 | 370 | 0.42 |
| LuaLaTeX | 63 | 59 | 0.61 |

In the 38 others the difference comes from the release: it runs out of TeX's memory at another place, meets a fixed limit, reads memory that was never set, or puts times and numbers of
processes into its files
([docs/differences.md](docs/differences.md)). Of the 12,169 changes, half took less than these times, with several documents being built at once:

| | a word | a sentence | a formula | a reference | a paragraph | a label | a citation | a section |
|---|---|---|---|---|---|---|---|---|
| from the last run | 0.4 s | 0.5 s | 0.5 s | 0.6 s | 1.1 s | 1.1 s | 1.6 s | 3.1 s |
| from the start | 3.4 s | 3.8 s | 3.4 s | 3.4 s | 4.6 s | 6.2 s | 6.2 s | 6.4 s |

```sh
tools/corpus/search.py                               # repositories with much TeX; needs `gh`
tools/corpus/fetch.py                                # clones them and picks the long documents
tools/corpus/names.py OUT.json FOUND.json...         # one list of them
tools/corpus/run.py survey|check|time|memory         # which compile; comparisons; times one by one; use of TeX's memory
```

The `book.tex` of the Stacks project is made by its own scripts and expected as `build/corpus/prepared/stacks-book.tex`. The documents are other people's: they are fetched, not kept here, and built in a sandbox without network.

## Size

Apple silicon part of each binary, without symbols. Programs that the release lacks are compared with a native build.

| Binary | Holds | Originals | Here | Part |
|---|---|---|---|---|
| `indextools` | makeindex, mendex, upmendex | 24.33 MB | 0.98 MB | 4% |
| `texttools` | bibtexu, checkers, MusiXTeX tools, gregorio | 28.67 MB | 4.68 MB | 16% |
| `engine` | TeX, e-TeX, pdfTeX, XeTeX, HiTeX, Aleph, the Japanese TeXs, texprof | 35.14 MB | 6.14 MB | 17% |
| `luajit` | mflua, mfluajit, xdvipsk | 9.97 MB | 3.91 MB | 39% |
| `fonttools` | LCDF Typetools, t1utils | 5.95 MB | 2.55 MB | 43% |
| `dvipic` | dvipng, dvisvgm | 4.62 MB | 2.16 MB | 47% |
| `dvitools` | DVI and PostScript tools | 2.79 MB | 1.29 MB | 46% |
| `tl` | BibTeX, dvips, HINT, SyncTeX, font and kpathsea tools | 6.95 MB | 2.96 MB | 43% |
| `metafont` | METAFONT, MetaPost and its Japanese versions, xdvipdfmx | 9.21 MB | 4.57 MB | 50% |
| `luatex` | LuaTeX, LuaHBTeX | 14.88 MB | 7.35 MB | 49% |
| `luajittex` | LuajitTeX, LuajitHBTeX | 14.90 MB | 7.72 MB | 52% |
| `webtools` | WEB and Omega font tools, patgen | 2.03 MB | 1.18 MB | 58% |
| `plexus` | CWEB, ctwill, tie, ctie | 0.79 MB | 0.62 MB | 78% |
| `tex4ht` | tex4ht, t4ht | 0.36 MB | 0.75 MB | 205% |
| `ps2pk` | ps2pk | 0.21 MB | 0.45 MB | 216% |
| `suture` | `vlna`, under a [name of its own](docs/licences.md#passing-on-built-programs) | 0.05 MB | 0.20 MB | 389% |
| `biber` | biber; the original brings Perl and its modules | 44.29 MB | 3.23 MB | 7% |
| all | | 205.1 MB | 50.7 MB | 25% |

`plexus`, `indextools`, `tex4ht`, `ps2pk` and `suture` would take 1.6 MB less as parts of other binaries, but can't be in one with programs under the GPL: see [docs/licences.md](docs/licences.md).

`latexmk` is 1.20 MB, where the original is a script of 0.63 MB for the system's Perl.
`mflua-nowin` and `mfluajit-nowin` count as originals of their own here, as `mf-nowin` does; counted once with `mflua` and `mfluajit`, `luajit` is at 59%.
The native `bibtexu`, `upmendex` and XeTeX each carry a copy of ICU and its data; the programs here use the system's, but for the rules and lists of words by which
XeTeX breaks lines ([lib/lines](lib/lines)), as those of macOS are others.

## Not here

- `xdvi`, `pdfopen` and `pdfclose` need X11, and `asy` needs OpenGL: not built.
- `xindy` and `luametatex` are not in the TeX Live source tree: not built.

## Licence

[GNU General Public License, version 3 only](LICENSE), except for the binaries `plexus`, `indextools`, `tex4ht`, `suture` and `ps2pk`, which keep the terms of
their originals. Which files that are, what holds for passing on built programs, and what isn't settled is in [docs/licences.md](docs/licences.md); whose work this comes from is in
[licences](licences).
