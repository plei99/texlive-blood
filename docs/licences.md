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

| Binary | Programs | Files | Terms |
|---|---|---|---|
| `plexus` | `ctangle`, `cweave`, `ctwill`, `ctwill-refsort`, `ctwill-twinx`, `tie`, `ctie` | `lib/plexus`, `cmd/plexus_cmd` | [their own](../licences/plexus.txt), which a modified version has to keep |
| `indextools` | `makeindex`, `mendex`, `upmendex` | `lib/index`, `lib/upindex`, `cmd/indextools_cmd` | [that of `makeindex`](../licences/makeindex.txt), which a modified version has to keep. `mendex` and `upmendex` are under BSD licences, but share its code here |
| `tex4ht` | `tex4ht`, `t4ht` | `lib/hyper`, `cmd/tex4ht_cmd` | [LaTeX Project Public License 1.3c](../licences/tex4ht.txt) or later |
| `suture` | `suture`, made from `vlna` | `lib/suture`, `cmd/suture_cmd` | [that of `vlna`](../licences/suture.txt) |
| `ps2pk` | `ps2pk` | `lib/ps2pk`, `cmd/ps2pk_cmd` | [those of IBM's rasterizer](../licences/ps2pk.txt), which ask for rights for IBM |

These programs use `lib/host`, `lib/icu`, `lib/kanji`, `lib/keep` and `lib/kpath`. As an additional permission under section 7 of
the GPL, what is new in this repository of those libraries may be combined with the programs of the table, and the result be passed on, with
the terms of the table for its files.

## Passing on built programs

Each binary is under one set of terms: those of the table for the five in it, the GPL for all others. The first line of a file says if it isn't under the GPL, and
`tools/make.py` refuses to build a binary that would have both kinds. Pass a binary on with its terms and the notices in [licences](../licences), and with the source or
word of where it is.

CWEB and `vlna` also ask that a modified version has another name. The version of CWEB here is called Plexus as a whole; `ctangle`, `cweave` and the others in it keep
the names that documents and scripts call them by. `vlna` is called `suture`, the command too. Whoever has scripts that call `vlna` can make a link of that name to
`suture`, which then prints what the original does; don't pass that link on.

## Not settled

- LCDF Typetools (`otftotfm`, `cfftot1` and others): the README says "Version 2 (and only Version 2)" of the GPL, the source files say version 2 "or
  any later version". The files are followed here. If the README were right, these programs couldn't be under version 3.
- pplib, by whose behaviour `lib/pdfdoc` reads PDF files for LuaTeX, comes without a licence. It is a part of LuaTeX, which is under the GPL.
- PSUtils 1 asks that people can get the original source free of charge, which the GPL doesn't ask. Its programs are under the GPL, version 3 or later,
  since PSUtils 2.0; the original source is in TeX Live's.
- The files of encTeX name no licence; [CTAN](https://ctan.org/pkg/enctex) lists it under the GPL, without a version.

This is a reading of the notices in the source of TeX Live 2026, and no legal advice.
