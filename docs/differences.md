# Where these programs differ from TeX Live 2026 on purpose

Output, logs and messages are compared byte for byte (`tools/parity`). What is left different falls into
these groups.

## Memory figures and limits

- The log's "words of memory out of" may be lower: boxes share their contents, and free nodes are kept by size.
- Fixed limits of the C programs are not copied where they only end the program (`ps2pk` runs out of memory on
  `qtmbi.pfb`). A document that needs more than
  the release's 5,000,000 words of memory may go through.

## Undefined behaviour in the originals

| Program | What the original does |
|---|---|
| `ttf2pk` | The release's arm64 binary leaves glyphs blank (`%` and `&` of Gentium at 100 dpi). The same source built locally draws them, and so does ours. |
| `ttf2pk` | Prints glyph numbers from uninitialised memory for fonts without glyph names. |
| `ttf2tfm` | Reads past a table of 257 entries, and may list glyphs above 256 or not. |
| `detex -n` | Crashes on an empty `\includeonly{}`. |
| `dvidvi` | Mixes up the text of long specials in a buffer that is copied onto itself. |
| `dvispc -d` | Keeps the stacks of `color` and `pdf:bcolor` in one buffer, where they overwrite each other. |
| `dviconcat`, `dviselect` | A special of nearly 2^32 bytes makes them write a file of 1 GB. |
| `dvilj*` | Characters above 255 index past the end of a font's table; missing Japanese fonts print uninitialised memory. |
| `ctwill` | Crashes on some damaged files, and never ends on `hiformat.w` and `texprof.w`. |
| `mpost` | Crashes on colour parts of an empty picture, SVG output with a missing glyph, `--no-kpathsea`, pens with corners in `decimal` and `tracingspecs` in `binary`; leaves gaps in `headerbyte` uninitialised; loses objects added after `addto … also glyph …`. |
| `mf` | `-file-line-error` prints a NUL for the name of the terminal. |
| `histretch` | One case reads uninitialised memory. |
| `pdftex` | Links left open at the end of a page, `\pdfsnapycomp` in a copied node, links in leaders over shared boxes; a fixed-width link broken across lines aborts. |

## Versions

- `upmendex` sorts with the system's ICU, so its log names another version of ICU. The index is the same.

## Not there yet

- `mpost`: PNG output, `-numbersystem=interval`, labels set by troff.
- `mf`: the window that shows characters on the screen (`mf-nowin` is complete).
- `xdvipsk`: Lua callbacks, OpenType and CID fonts, PNG, JPEG and TIFF images.
- `ttf2pk`: hinted glyphs may differ by single pixels.
