# Licences

The programs here are rewritten from those of TeX Live, so the originals' licences hold for them. TeX Live has no single licence, and
neither can this repository: [the GNU General Public License, version 3 only](../LICENSE), covers all of it but the programs in the first
table below.

- It is a GNU GPL because pdfTeX, LuaTeX, dvipdfmx, dvips and many others are.
- It is version 3 because dvisvgm, Gregorio, axohelp, PMX and xml2pmx need that or a later one, and the Apache License goes with no earlier one.
- It is version 3 only, without "or later", because Xpdf, from which the reading of PDF files comes, allows version 2 or 3 and no other.

What is new in this repository is Copyright (C) 2026 Patrick Lei. Whose work the rest comes from is in
[licences/authors.txt](../licences/authors.txt), and the notices that have to be kept are in [licences/notices.txt](../licences/notices.txt).
There is no warranty.

## Not under the GPL

| Programs | Files | Terms |
|---|---|---|
| `ctangle`, `cweave`, `ctwill`, `ctwill-refsort`, `ctwill-twinx`, `tie`, `ctie` | `lib/cweb`, `cmd/webtools_cmd/cweb_tools.blood` | [their own](../licences/cweb.txt), which a modified version has to keep |
| `makeindex` | `lib/index`, `cmd/tl/makeindex.blood` | [its own](../licences/makeindex.txt), which a modified version has to keep; the parts from `mendex` are under a BSD licence |
| `tex4ht`, `t4ht` | `lib/hyper`, `lib/small/t4ht.blood`, `cmd/tl/t4ht.blood` | [LaTeX Project Public License 1.3c](../licences/tex4ht.txt) or later |
| `vlna` | `lib/lint/vlna.blood`, `cmd/texttools_cmd/vlna.blood` | [its own](../licences/vlna.txt) |
| `ps2pk` | `lib/dvitools/ps2pk*.blood`, `cmd/dvitools_cmd/ps2pk.blood` | [those of IBM's rasterizer](../licences/ps2pk.txt), which ask for rights for IBM |

These programs use `lib/host`, `lib/kpath` and `lib/kanji`. As an additional permission under section 7 of
the GPL, what is new in this repository of those libraries may be combined with the programs of the table, and the result be passed on, with
the terms of the table for its files.

## Passing on built programs

This repository holds source only. `tools/make.py` puts programs of the table into the same binary as programs under the GPL: `makeindex`, `tex4ht`
and `t4ht` into `tl`, the CWEB programs into `webtools`, `vlna` into `texttools`, `ps2pk` into `dvitools`. Such binaries are fine for your own use, but
should not be passed on: build them without the programs of the table, or those as binaries of their own.

CWEB and `vlna` also ask that a modified version has another name. The commands keep theirs here, as documents and scripts call them by it; under a name
of its own, or with the author's consent, is how to pass them on.

## Not settled

- LCDF Typetools (`otftotfm`, `cfftot1` and others): the README says "Version 2 (and only Version 2)" of the GPL, the source files say version 2 "or
  any later version". The files are followed here. If the README were right, these programs couldn't be under version 3.
- pplib, by whose behaviour `lib/pdfdoc` reads PDF files for LuaTeX, comes without a licence. It is a part of LuaTeX, which is under the GPL.
- PSUtils 1 asks that people can get the original source free of charge, which the GPL doesn't ask. Its programs are under the GPL, version 3 or later,
  since PSUtils 2.0; the original source is in TeX Live's.
- The files of encTeX name no licence; [CTAN](https://ctan.org/pkg/enctex) lists it under the GPL, without a version.

This is a reading of the notices in the source of TeX Live 2026, and no legal advice.
