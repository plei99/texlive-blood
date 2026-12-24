# texlive-blood

A pure-[Blood](https://github.com/anomalyco/blood) rewrite of the compiled (non-`.sty`) software suite of **TeX Live 2026**, compatible with official `texmf-dist` packages, fonts, styles, and databases.

## Architecture (9 Library Packages, 21 Native Binaries)

| Package | Binaries | Scope |
|---|---|---|
| `pkg/kpathsea` | `kpsewhich` | `texmf.cnf` parser, `$VAR`/`SELFAUTO*`/nested brace expansion, flat-array `ls-R` index, `!!`/`//` |
| `pkg/tfm` | `tftopl`, `pltotf`, `vftovp`, `vptovf`, `afm2tfm` | TFM/VF binary codecs, Knuth PL/VPL parser/serializer, AFM→TFM |
| `pkg/dvi` + `pkg/pdf` | `dvitype`, `dvicopy`, `dvips`, `dvipdfmx` | DVI v2 codec, VF expander, PostScript Level 2 (`.pfb`→`.pfa`), PDF 1.5 with Type 1 embedding + Flate |
| `pkg/bibtex` | `bibtex` | Full `.aux`/`.bib`/`.bst` stack VM (all 37 built-ins, 0-diff parity on `plain`, `unsrt`, `alpha`, `abbrv`) |
| `pkg/makeindex` | `makeindex` | `.idx`/`.ist` parser, multi-level sort, page-range collapsing (0-diff parity vs MakeIndex 2.17) |
| `pkg/webtools` | `gftopk`, `pktogf`, `tangle`, `weave` | GF/PK bitmap font codecs + Knuth WEB tangle/weave with `.ch` changefiles |
| `pkg/tex` | `tex`, `etex`, `pdftex`, `latex`, `pdflatex` | TeX/e-TeX/pdfTeX core engine: 32-bit packed tokens, zero-copy macro expansion + §390 tail-call elimination, Knuth-Plass DP line breaking, Liang hyphenation, `\halign`, math, page builder, embedded-TFM `.bfmt` formats, DVI v2 & PDF 1.5 backends |

## Quick Start

```bash
# Typecheck and run all unit tests
./tools/blood-bin/blood check
./tools/blood-bin/blood test

# Build all 21 optimized native binaries + regenerate formats/
chmod +x scripts/build.sh
./scripts/build.sh

# Run full benchmark suite vs Release TeX Live 2026
python3 bench/run_benchmarks.py
python3 bench/make_report.py
```

## Baseline Benchmark Summary (macOS arm64)

- **2.16x geometric mean speedup** across 25 benchmarks vs official Release TeX Live 2026 (`universal-darwin`), faster on **23/25** benchmarks (`1.15x–7.83x`).
- See [bench/BENCHMARK_REPORT.md](bench/BENCHMARK_REPORT.md) for the complete table and analysis.

## Next Milestone

1. Full **LaTeX2e + `expl3`** format bootstrap (`latex.ltx` → `pdflatex.bfmt` / `latex.bfmt`) and real-world document compilation across mathematical notes, arXiv papers, and multi-package synthetic documents.
2. Beat Release TeX Live 2026 on **every** benchmark (including `tex` tight `\loop` and 100-page DVI) **and** on end-to-end compilation of real LaTeX documents.
