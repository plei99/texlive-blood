# Where these programs differ from TeX Live 2026 on purpose

Output, logs and messages are compared byte for byte (`tools/parity`). What is left different falls into
these groups.

## Memory figures and limits

- The log's "words of memory out of" may be lower: boxes share their contents, and free nodes are kept by size.
  METAFONT counts no pictures there, as it keeps them elsewhere (except under `-ini`).
- Fixed limits of the C programs are not copied where they only end the program (`ps2pk` runs out of memory on
  `qtmbi.pfb`). A document that needs more than
  the release's 5,000,000 words of memory may go through.
- With e-TeX's extensions, "Memory usage before" of `\tracingstats=2` may be 4 higher for each stretched or shrunk space of the page: the original frees its glue while it writes the page.
- "multiletter control sequences out of 15000+N" does not raise N if `hash_extra` is set lower than what the format needs.
- LuaJIT's nested calls end with "stack overflow" at other depths: 6500 for metamethods and `pcall`, 3000 for functions that C code
  calls, such as `tex.runtoks`, `table.sort` or an ffi callback (LuaJIT: 5000 to 13,000).
- METAFONT's `%CAPSULE1234` has the address of a value in it; the number may be another one.

## Undefined behaviour in the originals

| Program | What the original does |
|---|---|
| `bibtex` | An error in the line of a style that holds `read` shows a piece of the database in place of the line; `int.to.str$` garbles -2147483648. |
| `bibtexu` | `change.case$` loses or repeats the end of a string when a letter's other case has another number of bytes, and prints `Error in icu_toUChars` for an accented letter after a colon, or for a byte that starts no character. A string that ends within a character is read beyond its end, and `substring$` counts each broken character as three bytes and may read on past the string. |
| `bibtex8`, `bibtexu` | After a `read` that comes before `entry`, `iterate` and `reverse` run for entries that were never set up. |
| `upbibtex` | `is.kanji.str$` steps backwards through `str_pool` on an invalid UTF-8 lead byte (`multibytelen < 0`). |
| `tangle` | Bytes above 127 inside strings or verbatim text are misinterpreted as two-byte tokens in `tok_mem`, reading arbitrary entries of `ilk`/`equiv` or corrupting module numbers. |
| `weave`, `twill` | When an unmatched change-file entry is reported at EOF, `buffer[change_limit]` is not reset, so a stale `\|` from formatting section names may be echoed on the context line. |
| `tex4ht` | On damaged DVI files, indexing `font_tbl[-1]` or corrupting font/span tables triggers `SIGSEGV` (`Illegal storage address`) or reads memory before `font_tbl`; a missing `.tfm` name is passed unquoted to `system("kpsewhich ... > tex4ht.tmp")`, leaving an empty `tex4ht.tmp` or shell syntax errors. A `%` in the name of a picture is taken as a `printf` format; here it is a plain character. An output file name that is not UTF-8 makes the original stop, as macOS refuses it; here the file is written with a replacement character in its name. |
| `t4ht` | A `<tag>` longer than 90 bytes in `tex4ht.env` overflows the stack buffer `cur_block[90]` and triggers `SIGSEGV` (`Illegal storage address`). |
| `makeindex` | An unclosed string in a style file prints uninitialised stack bytes in `No closing delimiter`; a page number with more than 10 fields writes past `type_guess[10]`. |
| `mendex` | A truncated multibyte UTF-8 sequence at the end of a line or before NUL reads past the line's NUL terminator in `copy_multibyte_char` and `convline`. |
| `upmendex` | A line that ends inside a character, or right after the keyword, is read on into what an earlier and longer line left in the buffer. |
| `chktex` | An empty user pattern, or an empty token before a comment, reads outside the string. |
| `devnag` | A command that is still open at the end of the file reads memory that was never set. |
| `scor2prt` | A score that ends inside a header, or in a comment, loops or reads old data. |
| `prepmx` | Voices that the style does not define, more than 15 voices, and macros that play each other read or write outside the tables. |
| `pmxab` | Setup data that ends early, note names with more than five octave marks and chord notes far outside the staff read outside the tables. |
| `gregorio` | A style that ends without a beginning, and some notes with errors, are read after they were freed. |
| `xml2pmx` | Loops at the end of a file without a last newline when a skipped record has 255 characters. |
| `tftopl`, `ptftopl`, `uptftopl` | When the stated word count `lf` is smaller than the header table (`4 * lf < 24` for TFM or `< 28` for JFM/VFM), subfile sizes are read from uninitialised `xmalloc_array` memory. |
| `kpsewhich -path=a:b` | Loses its place in the path when it reads `texmf.cnf`, which is during the first search: the first file is only looked for in `a`. |
| `ttf2pk` | The release's arm64 binary leaves glyphs blank (`%` and `&` of Gentium at 100 dpi). The same source built locally draws them, and so does ours. |
| `ttf2pk` | Prints glyph numbers from uninitialised memory for fonts without glyph names. |
| `ttf2pk` | Copies the bitmaps that some fonts have for small sizes into a buffer of 10 columns and 11 rows: larger ones are cut, or damage the memory behind it. Ours draws them whole. |
| `ttf2tfm` | Reads past a table of 257 entries, and may list glyphs above 256 or not. |
| `ttf2tfm -R` | Marks the place of a mistake in the file with the distance between two buffers: it prints blanks for minutes. |
| `ttfdump` | For a simple glyph with `numberOfContours == 0`, `ttfPrintSimpleGlyph` indexes `endPtsOfContours[-1]` out of bounds. |
| `makejvf` | On damaged JFM or AFM files, `jfmread` and `tfmidx` index `char_info`, `width`, `param`, `glue_kern`, `kern`, and `glue` without bounds checks, and out-of-range `double`-to-`int` conversions produce undefined results. |
| `dvicopy` | Setting a character before any font is selected emits the sentinel slot `font 400 =  scaled 0` before reporting `Bad DVI file`. |
| `ptekf` | When the last line before EOF contains a NUL byte and no trailing newline, `ptekf.c` re-prints the stale buffer after `mfgets` returns `NULL`. |
| `updvitype` | When a `xxx` special ends with an incomplete UTF-8 lead byte, `putc2` holds the pending bytes across a direct `fprintf` of `non-ASCII character in xxx command!`. |
| `t1reencode`, `t1lint`, `t1testpage`, `t1rawafm` | Read behind the font when a charstring is longer than what is left of the file; `t1rawafm` prints the width of the glyph before for one that has none. |
| `otfinfo` | Aborts with a C++ exception when a table points behind its end or has an unknown version; ours says `bounds error` or `format error`. |
| `otftotfm` | Prints an uninitialised width for a glyph whose charstring fails before it sets one. |
| `mmafm` | Names an uninitialised field number for an unknown command in the first line of an `.amcp` file, and warns for ever of an unknown part of a `PC` line; ours says `unknown command` once. |
| `autosp`, `msxlint`, `tex2aspc` | Read on behind the end of a line when a brace of a collective note or of `\TransformNotes` is missing (ours: an error); `autosp` has room for 8 staffs; `msxlint` stays for ever at a `\def\atnextbar` without `\znotes`. |
| `axohelp` | Looks for the numbers of a last object without any behind the end of the file. |
| `mmpfb` | Now and then drops an interpolated number (`ItalicAngle`, `BlueScale`) with `--minimize`, as it reads it again from text without an end; the warnings "didn't interpolate" come in the order of addresses in memory, ours in the order of the font. |
| `detex -n` | Crashes on an empty `\includeonly{}`. |
| `dvidvi` | Mixes up the text of long specials in a buffer that is copied onto itself. |
| `dvispc -d` | Keeps the stacks of `color` and `pdf:bcolor` in one buffer, where they overwrite each other. |
| `dviconcat`, `dviselect` | A special of nearly 2^32 bytes makes them write a file of 1 GB; `dviconcat`'s `UseFont` error format string omits `DVIFileName`, printing `(null)` and a stack value (or crashing) on an undefined font. |
| `dvilj*` | Characters above 255 index past the end of a font's table; after 255 numbers for fonts, which a few pages of mathematics use up, the table of fonts to print as pictures is read past its end, and output changes from run to run; missing Japanese fonts print uninitialised memory; truncated PK packets read zero bytes past EOF in `pk_raster`. |
| `dvipos` | Damaged TFM files or incomplete `\pospxyplus` specials read uninitialised stack/heap values (`hafter`). |
| `ps2pk` | Uses our Type 1 parser rather than X11 `type1`, so damaged `.pfb` files can return a different `Type1OpenScalable` error code; on an AFM metric line truncated without `\n`, `encoding.c`'s `value_after` scans past NUL into stale bytes of the previous line. |
| `ctwill` | Crashes on some damaged files, and never ends on `hiformat.w` and `texprof.w`. |
| `ctwill-twinx` | On a short `\I` line (`len < 5`), `buf[4]` reads stale bytes left from the previous line past the NUL terminator. |
| `patgen` | When its input ends before the last question it repeats the question for ever; ours stops with `end of input`. A pattern longer than the longest it allows is written past an array; ours stops with `Pattern too long`. |
| `devnag` | Stops with a trap on `{` without `}` in Hindi text, before it writes anything; ours reports `missing }`. |
| `outocp` | Invalid opcodes (`> 36`) index past `otp_names[]` and print unrelated process memory; ours prints `(null)`. |
| `mpost` | Crashes on colour parts of an empty picture, SVG output with a missing glyph, `--no-kpathsea`, pens with corners in `decimal` and `tracingspecs` in `binary`; leaves gaps in `headerbyte` uninitialised; loses objects added after `addto … also glyph …`. With `-numbersystem=interval`, `uniformdeviate` gives back something that was never computed. For troff, calls the macro for lines `D` though it defines `_D`, takes the absolute value where it means to round down (so arcs with negative angles come out wrong), and crashes on characters made by a macro of `charlib`. In PNG files, a flat pen, a singular text matrix or an invalid dash pattern drops everything drawn after it, and text in a font that cannot be read leaves its transformation in force. |
| `mf` | `-file-line-error` prints a NUL for the name of the terminal. The release's `mf-nowin` crashes when a trap test shows the screen before there is a log. |
| `mf` with a window | Draws rectangles one pixel too wide, and shows nothing new after the window was covered. Ours paints exactly the pixels asked for and draws them again. |
| `mflua`, `mfluajit` | Their font builder (`otfcc`) crashes in half of the OpenType fonts of TeX Live, as it turns negative numbers into unsigned ones; reads freed memory for the message about bad JSON and past the end of a number it prints; and forgets the place in the command line. |
| `dvipng`, `dvigif` | Crash with a bus error in some runs with raw PostScript specials, always with `--gamma -1`, read uninitialised bytes past an empty `-T` argument, and crash or hang on damaged files. |
| `dvisvgm` | Crashes on some damaged files; `dvisvgm:bbox` with some arguments never ends. |
| `dvips` | A message about a missing figure cuts its name off after 500 characters; a truncated PK character packet reads past its end into adjacent raster memory, and `-z` leaves `head.tmp`/`body.tmp` on a fatal error. |
| `xdvipdfmx` | Fixed limits on the DVI and PostScript stacks, Type 1 stems and charstrings, ligatures, long names; vertical text in some fonts writes uninitialised memory; `-M` without a file crashes; the bits after the end of each row of a PNG image with fewer than 8 bits per pixel, which nobody sees, are whatever was in memory (0 here); a failed converter leaves temporary files and is not reported as one; an empty page of a PDF file, one without `/Contents`, ends the run when it is included as a picture. |
| `texprof` | Cannot make today's LaTeX format, as its list of open macro calls ends at 40,000; ours goes on, and counts calls deeper than 65,535 as made from there. `\special` writes nothing to the DVI file, and `\special shipout` ends the run. `\gluestretchorder` and `\glueshrinkorder` always give 140. `-pdf` spoils the name `\ifpdfprimitive`, and is forgotten by the format, so that `\meaning\pdfprimitive` says `\primitive`. `\strcmp` spoils the name of a control sequence that its second argument makes. After `\expanded` and `\input{…}`, a file that ends too early is not noticed. Some errors show the help of the error before. Quotes around a job name with spaces stay in the names of its files. More than 255 input files end the run; ours lists the rest as unknown. |
| `texprofile` | Compares only 32 bits of the times, so commands and lines that took more than 4.29 seconds come at the wrong place. |
| `xsqueeze`, `squeeze` | Never end if the last line is a comment without a line end. |
| `histretch` | On truncated `.hnt` files, `hget_section` does not check section bounds against the mapped file size, reading zero-padded mmap bytes past EOF (or crashing with `SIGBUS`). |
| `hishrink` | On truncated BMP/PNG image headers, `GET_IMG_BUF` accepts short non-zero `fread` reads and uses stale bytes from `static img_buf[54]`. |
| `synctex` | On heavily damaged `.synctex.gz` files, `Ignored record <%.20s...>` can be cut shorter in the original when its 32 KB `SYNCTEX_BUFFER_SIZE` read buffer ends mid-record. |
| `xdvipsk` | Indexes a hash table entry as an array when it embeds a bitmap font under a rare encoding, and reads past its end; damaged OpenType/`.dfont` files and damaged JPEG/TIFF images use our SFNT/image decoders' error behavior rather than FreeType's or FreeImage's. |
| `tex`, `etex`, `pdftex` with `-enc` | If a sequence for `\endlinechar` or one that a longer one begins with leaves a character behind, it is looked up before the start of the table of commands; ours takes it for `\relax`, as the original mostly does. `\mubyte` before there is a log writes to a file that is not open. |
| `xetex` | A `max_strings` below what INITEX needs crashes it. `\textfont N is undefined (character …)` shows, for characters beyond U+FFFF, the text that happens to have that number in memory; ours shows the character. |
| `pdftex` | Links left open at the end of a page, `\pdfsnapycomp` in a copied node, links in leaders over shared boxes; a fixed-width link broken across lines aborts. Under a `\pdfsetmatrix`, as in turned tables and figures, the place of a destination depends on sizes that were never set, often 4096 pt off; ours is the current point under the matrix. A line that font expansion would change by less than a thousandth keeps in its glue setting what was in memory before, so its spaces may come out a few per cent narrower or wider, and SyncTeX may tell of them as kerns; ours leaves them at their natural width. With `\pdfadjustinterwordglue`, a space at the very start of a list is changed as if it came after a character that has been in that place of the memory before; ours leaves it alone. |

## Damaged files

`tools/parity/mutate_tex.py` and `mutate.py` damage documents, fonts, maps and pictures and compare what the programs make of them. What is
left are messages about the inside of a file that is damaged beyond use:

- `pdftex`, `pdftosrc`: the text and the place in a complaint of xpdf when a compressed stream of an included or input PDF file is damaged, as its reader goes on with
  bytes of an earlier read. A virtual font whose packets are cut off prints part of the packet in place of the font's name.
- `luatex`: writes the unused rest of its buffer after the damaged stream of an included PDF file. Lines of a font map end after 1024 bytes there.
  A control sequence of one character that isn't UTF-8 is complained about when it is printed, but not when `\detokenize` or Lua turn it into text.
- `luatex`: a group of pages whose `/Kids` is damaged counts as one page, as only the first letters of its type are compared (`Page`, `Pages`). Here it is no page.
- `pdftex` and `luatex`: a damaged TrueType font makes the release read outside of its tables, so that it crashes on some runs or writes other
  bytes on each: names that lie outside of the `name` table (zeros here), glyphs made of glyphs that the font doesn't have ("unexpected EOF" here).
- XeTeX and `xdvipdfmx`: which damage in the outlines of an OpenType font is noticed first.

## Unusual command lines

Every program ran 300 command lines made by mixing the options of its tests. What is left:

- A file named as both input and output: `dvicopy`, `odvicopy`, `dvidvi`, `tftopl` and `uppltotf` empty it before they read it. Here it is read first.
- An option at the end of the line that misses its value: `dvipdfmx` and `gregorio` read the options twice, and the second time the option takes the input file as its
  value (`dvipdfmx doc.dvi -o` writes the PDF over `doc.dvi`). Here it is only an error.
- `synctex update` writes plain text to `.synctex.gz` files and packed text to `.synctex` files. Here each gets its own kind.
- `pktest -c X` and `dt2dv -so -so` go on reading beyond an argument; `pstops` prints memory in its complaint about a page specification;
  `t1unmac --raw` tries to seek to position -2 in a file that is too short; `prepmx` now and then complains about the number of voices, but not each time.
- `dvispc -x` without an output file says "Write -1 byte" when the output is a pipe.
- `xdvipsk` names its output file before it complains that no page was asked for; with `-E` it doesn't list the characters that a composite font lacks; `-v` leaves no
  empty log; `-H` (turbo) goes on without a figure file that is missing.
- `omfonts -ovp2ovf` with the same name for both outputs: the original mixes them, here the metrics win.
- `dvipdfmx -S -v` asks for the passwords before it names the font maps, and `hishrink -d` has no lines of flex's own trace.

## Japanese TeXs (`ptex`, `eptex`, `uptex`, `euptex`, `platex`, `uplatex`)

What the release does in these cases depends on stale or unrelated memory; here the value is the one it means to have.

| Input | What the original does |
|---|---|
| `\/` after a Japanese character that came from an unboxed list | Reads the character code as a font. No correction here. |
| A reversed box that begins with a baseline shift (`\TeXXeTstate=1`) | Adds the width of a rule set before. |
| An insertion after the error about a box of another direction | Is split by a height that was never set. |
| `\showbox` of a Latin character above 255 of an OFM font | Prints a control sequence name with that number. |
| `\show` of an active Latin character of e-upTeX; match characters above 255 in messages | Print unrelated text. |
| An error right after a Japanese character that was read again | The log shows the rest of an old input line. |
| `\Uchar`, `\Ucharcat` with codes that EUC or Shift JIS does not have | Make tokens of categories 0 and 1. |
| Math codes and `\delcode` of Latin characters above 255 | Are read from outside of the table. |
| Improper discretionary lists with a kinsoku penalty | Links the rest of the list to a freed node. |
| `^^` before a byte above 127 in a file name | Never ends. |

A Japanese character takes one word of memory instead of two, so that memory figures differ.

## XeTeX (`xetex`, `xelatex`)

Wrong output that is the same on every run is copied, such as the text after a picture in a line, which XeTeX moves too far.
These differ:

| Input | What the original does |
|---|---|
| Text in native fonts | A word always takes 5 words of memory here, so memory figures differ. |
| Characters beyond U+FFFF in error messages | Prints `???` or some other string. Here the character is shown. |
| `\meaning` of a macro whose parameter character is above U+00FF | Prints another character for it. |
| A character of an ignored class before an interchar token | Loses the text collected so far. |
| `\XeTeXinterwordspaceshaping` | Reads the end of the list as a word when it is none; with 2, loses all but the first special or penalty inside a run that it joins. |
| Hyphenation of characters beyond U+FFFF | Counts each twice. |
| An accented letter set from a font of size 0 | Never ends. |
| `\XeTeXisdefaultselector` of a Graphite font without a language | Crashes. |
| `\XeTeXlinebreaklocale "ja@lw=phrase"` | Breaks lines between phrases, by a list of words of 2 MB. Here it is as `"ja"`. |
| `-output-driver` with a command that ends early | Is killed by the next write to it (signal 13), depending on timing, and leaves an empty log; here the run ends and tells the driver's return code. |
| Some damaged Graphite fonts | Crashes. |
| Damaged fonts | FreeType and HarfBuzz look at other tables than ours do, so some fonts are refused by one and not by the other, or show other glyphs. |

## Aleph (`aleph`, `lamed`)

There is no release binary; the reference is a native build. `tools/refbuild/aleph-fixed.sh` builds it without the undefined
behaviour below, and only then do random documents agree. `lamed` stops at the same place in LaTeX 2026 as the original, which has no `\pdfstrcmp`.

| Input | What the original does |
|---|---|
| Changes of direction in a paragraph | At line ends uses a direction as the address of a table. The end of a direction that has no beginning writes over the first bytes of the box or frees node 0. |
| `\insert` with a class above 255 | Never ends. |
| `\parfillskip` with `filll` and `\lastlinefit` | Writes behind the end of an array. |
| A direction where a number or glue is expected | Reads other memory; here it is 0. |
| `\charwd` and the like of characters that the font lacks, one-character strings in comparisons, `\lastnodetype` | Read outside of their tables. |
| Error messages after `^^^^abcd`; `\errhelp`; `\showgroups` | Print old bytes, `CLOBBERED`, or an address in memory. |
| OCP programs with a table, state or index out of range | Read other memory. Here that is an error. |
| Fonts with an offset or a charlist above 255; damaged OFM files | Go wrong in ligatures, hyphenation and delimiters; say that memory is exhausted. |
| Files whose lines end with a carriage return | Ends the run. |
| Printing to a log that is not open yet | Crashes. |
| External OCPs | Run even if `\write18` is restricted. Here only if it is fully enabled. |

## HiTeX (`hitex`, `hinitex`, `hilatex`)

There is no release binary; the reference is a native build. HINT files are equal in every byte with `-no-subset`. These differ:

| Input | What the original does |
|---|---|
| Fonts cut down by `-subset`, which is on by default | HarfBuzz cuts them. Ours have the same characters but not the same bytes, and are cut even if a font is used at several sizes, where the original may keep the whole file. |
| Words with characters beyond U+00FF that are hyphenated in OpenType fonts | Writes another character: `Œuvre` becomes `Ruvre`. |
| File names with characters beyond ASCII | Don't work after `\input` or `\font`. |
| Formats with active characters beyond U+007F | Lose them, as reading adds up positions that are not relative. |
| More than 128 different lists of parameters or 256 different sizes | Leaves out parameters that the file refers to, so that no viewer can open it. |
| Languages with more than 255 kinds of hyphenation values, such as German | Keeps eight bits of their numbers and hyphenates wrongly; ours does the same. But where such a value reaches back beyond the start of the pattern, it writes before the array. |
| A parameter list that hashes to 0 | Is taken for an empty place in the table and written again. |

`hitex` cannot make a format of the LaTeX of TeX Live 2026, the original neither, so there `hilatex` was not compared.

## LuaTeX (`luatex`, `luahbtex`, `lualatex`)

Files that hold the same but are made in another way: formats have a layout of their own and are not compressed (4.3 MB instead of 1.35 MB), and
`.synctex.gz` is packed differently. The memory figures of `status` and of the log are our own.

| Input | What the original does |
|---|---|
| Extensible characters without a height, callbacks with an error in `show_error_hook`, `tex.definefont` out of range, a restricted shell in some cases, `tex.run` without input | Crashes or hangs. |
| `tex.scantoks`, `tex.fontidentifier(-1)`, `node.direct` functions with too few arguments, numbers that name no node | Reads unset memory. Ours count as 0 or give the error. |
| `pdf.setfontattributes` with a font that does not exist | Spoils its memory. |
| Map lines above 1,024 bytes, CFF characters with more than 48 operands or 65,536 bytes | Cuts them off or refuses them. |
| A fatal error in the middle of a PDF file | Leaves half of the file. |
| `pdf.settypeonewidemode(1)`: glyph numbers beyond the font, parts of accented glyphs | Reads memory that is not its own, and stops or crashes. Ours keeps the parts and leaves out what is not there. |
| `-recorder` without a job | Calls the list `luatexPID.fls`; ours is `luatex.fls`. |
| `luaharfbuzz`: `Buffer:add_utf8` with an offset or a length beyond the text | Goes on in the memory before or behind the text; ours takes what lies inside. |
| `luaharfbuzz`: shaping a buffer twice, adding codepoints after text | Ends with an assertion. |
| `mplib`: endless recursion ("input stack overflow") | Ends the whole program; ours ends the instance, with status 3. |
| `mplib`: `math_mode="binary"`, `get_string` and `get_boolean` for a command or an internal quantity, dash patterns of copied figures | Crashes, or shows unset memory. |
| `fontloader`: damaged tables, codes and lookups that name nothing, feature files with some mistakes | Crashes, loops, or shows unset memory. |
| `fontloader`: DecoType Nastaleeq Urdu of macOS | Has 1.4 thousand million pairs of kerns; both programs write them out until the memory is full. |
| `mplib`: `figure:postscript()` after `finish` | Uses freed memory; ours gives nil. |
| `ffi`: a fifth float argument of a callback, stack arguments that need a certain alignment, small integers after `...` | Loses or misplaces them; ours arrive as the machine wants. |
| Virtual fonts: the steps `{"special",""}`, `{"pdf",""}`, and `{"font",0}` before a `char` | Goes beyond its buffer. |
| Font tables: numbers for `type`, `format` and `identity` that mean nothing, `getcopy` of a character with `scale`, `extend=0`, `used=true`, two fonts of one name of which one has `cidinfo` | Reads memory that is not its own, or crashes. |
| Scripts: errors, scanners and `tex.run` after `tex.initialize`; libraries used before it or without `kpse.set_program_name`; no `tex.finish` | Crashes; leaves part of the PDF file, where ours leaves an empty one. |
| `tex.runtoks`: an error inside a coroutine | Ends the whole chunk; ours can be caught by a `pcall` there. LuajitTeX stops nested `runtoks` at 200. |
| `lang.hyphenation()`, "local luacall N", `status.pdf_gone`, `status.pdf_ptr` | Random order and numbers; 0 in ours. |
| `kpse.lookup` with `path` and `-output-directory`, when the file is not in that directory; `subdir` | Crashes; compares with freed memory. |
| `ffi`: null pointers, "dasm_link error", failed assertions | Ends the program; ours works or gives an ordinary error. |

The library `ffi` works, callbacks included, with these limits:

- At most 512 callbacks with whole results and 512 with floats exist at a time. Those made for an argument are used again, oldest first; beyond that
  the error is "too many callbacks". Callback values are collected, where the original keeps them for ever.
- `coroutine.yield` in a callback is an error. A callback that C calls outside any call from `ffi`, as from `atexit`, gives 0, and only 8 words of
  its arguments can be on the stack. A call may have 48.
- `ffi.debug()` lacks `abi`, `callbacks`, `functions`, `jit` and `types`. What only the original's own program exports is not found by `ffi.C`.
  Userdata of other libraries, passed as a pointer, is 256 zero bytes.

## LuajitTeX and LuajitHBTeX

What is said of LuaTeX holds for them too. The release has neither program: they are compared with a native build of the same source. Neither the
original nor ours can make a format of LaTeX 2026, whose Lua files are written for Lua 5.3; `tools/parity/lua51.py` makes copies that both can read.

| Input | What the original does |
|---|---|
| An error in the function for `show_error_hook` or `show_error_message` | Calls it for its own error until the stack is full, and ends. Ours shows the error and goes on. |
| `pdfscanner`: operands that are not there | Reads unset memory, and often ends with "string length overflow". |
| `pdf.getfontname` and others with a font number that does not exist | Gives what lies in memory; ours gives nil. |
| `unicode.*.byte` with an infinite number | Lets a number overflow and gives bytes from before the text. |
| `os.kpsepopen` in a restricted shell | Leaves a file object that LuaJIT cannot collect: "ERROR in finalizer" on the terminal. |
| `os.spawn` of a program that cannot be started | The child writes the log's buffered lines a second time. |
| `status.list().dyn_used` | Depends on when the collector frees token objects. |
| One C function under two names, as `mplib.get_number` and `get_numeric` | Two functions that are not equal; to ours they are one. |
| `md5.sumhexa`, `lfs.isfile`, `lfs.isdir`, `lfs.readlink` with a wrong argument | The message names a line of `luatex-core.lua`; ours have these functions built in. |
| `mplib` with `math_mode="double"` | The native build rounds the last digit in another way than the release's LuaTeX, with which ours agrees. |
| `ffi`: structures with arrays of floats, passed or given back by value; small structures among arguments on the stack; small arguments of a callback on the stack | Puts or looks for them in the wrong places, and often crashes. Ours follow the rules of C on Apple silicon. |
| `ffi`: a `float` or `double` from C that is not a number and has unusual bits | Takes it for a value of another type; ours is `nan`. |

LuaJIT's library `ffi` works: any C function, libraries, callbacks, and structures by value. It has these limits, also in `texluajit` and `mfluajit`:

- At most 508 callbacks exist at a time, LuaJIT's own number. Those made by `ffi.cast` or stored somewhere stay until `free`; those made for an
  argument are used again, oldest first, where LuaJIT never gives them back. A callback that C calls outside any call from `ffi`, as from `atexit`,
  gives 0 and does nothing.
- C functions that give a structure of more than 4096 bytes: "NYI: cannot call this C function (yet)".
- Negative whole numbers become unsigned as in C. LuaJIT does this only for numbers that it keeps as integers, and gives 0 for equal ones that it
  has computed as floats: `ffi.new("uint64_t", x)` with `x` from `-0.5-0.5`.

- The order of names in `pairs` is random in LuaJIT, from run to run; so `--jithash` can only be seen in `status.luatex_hashtype`.
- Which numbers LuaJIT keeps as integers shows in few places, where ours go by the value: `0 * x` is `0` in ours for each whole negative `x` of 32
  bits, but `-0` in LuaJIT if `x` came about as a float, as `-2^31` in `{-2^31}`; so is `-x` for an `x` that arithmetic on floats made `0`, as
  `1e15 % 1000`; and `string.buffer` writes `-2^31` as an integer.
- `#t` of a table with holes may be another of its borders, and a table that lost its names may give the rest in another order.
- Operands of `<` and `>` may change places in "attempt to compare nil with number".

`--jiton`, `jit.on` and `texluajitc`, where it is on from the start, compile loops and calls to machine code, by a compiler of our own. Results are the
same with it and without, but what looks inside it finds other things than in LuaJIT:

- Traces have other numbers, places and side exits; `jit.v` and `jit.dump` show our own steps under the names of LuaJIT's nearest ones. All traces are
  thrown away when `jit.flush` or `ffi.metatype` is called, when a metatable of a basic type changes, and when their memory is full.
- `jit.p` and `jit.profile` have everything run in the interpreter while they count, so what they show is where time goes there.
- Hooks for lines and counts also see loops that are compiled in LuaJIT and run without their hook there.
- A table or structure made in each round of a loop is always made; LuaJIT leaves out those that nothing keeps, which can make such a loop 3 to 40
  times as fast there.
- With macOS refusing memory for machine code, everything goes on in the interpreter without a word.
- `texluajitc`: the traceback lacks its last line, `[C]: at 0x...`, for the program itself, and Ctrl-C ends the program without "interrupted!".
- `buffer:set(cdata)` copies the bytes, where LuaJIT refers to them until the buffer is written to.

## TeX that goes on from its last run

With `TEX_INSTANT=DIR` in the environment, TeX, e-TeX, pdfTeX and XeTeX keep in `DIR` what they had in memory at some points of a run. The next run of the
same command in the same directory starts from the last point before the first change, typesets what is different, and takes the rest from the last run as
soon as it comes to the same state again; several processes share what is left. Without the variable nothing is kept and all is as described elsewhere.

Our `latexmk` sets it to `texlive-blood` in `$XDG_CACHE_HOME` or `~/Library/Caches`, which only you can read. A document takes a few hundred megabytes there.
After each run `latexmk` removes what was not used for 30 days, and the oldest until 3 GB are left. An empty `TEX_INSTANT` turns all of this off, and the folder may be removed at any time.

What it writes is what a run from the start would have written, as `tools/parity/again.py` checks with random changes to random documents, but for:

- the log's statistics: strings, memory, stack, words of font info, and the size and numbers of objects of the PDF file.
- the PDF file of pdfTeX after a change: objects and fonts may have other numbers and names and lie in another order, and `<image.png, id=N>` in the log shows such a number.
  A first run writes the same bytes as without `TEX_INSTANT`.
- DVI and XDV files: moves may be written in a shorter or longer form, a push and pop with nothing between them may be left out, and fonts may have other numbers.
- `.synctex.gz` is compressed in pieces: other bytes, the same text.
- `.fls` may name the files of fonts in another order, and some that only removed text needed.
- what `makeindex`, `repstopdf`, `latexminted` and other programs that TeX runs say, on the terminal and in transcripts of their own, where they need not run again:
  either TeX goes on from after them, or what they convert is as it was.
- what the reader of included PDF files complains about on the terminal, for pages that are not typeset again.
- `\pdfelapsedtime`, `\pdfuniformdeviate` and the like go on from where they were in the last run.

It begins anew when the format, the engine, `texmf.cnf`, the command line or the date is another, and after a run that was cut short; and from no later than the first
command that is not one of `makeindex`, `mendex`, `upmendex`, `repstopdf`, `epstopdf`, `extractbb`, `latexminted`, `gregorio` and `kpsewhich --var-value`, as what else a command does is not known.

## latexmk

- Lists that the original gives in the random order of Perl's hashes (`-rules`, reasons for a rerun, one of several missing sources) are sorted.
- Configuration files are read without Perl as far as they are ordinary. The whole run is left to the original script, before anything
  is done, for other Perl code, for code that uses or replaces the script's inner variables and functions, and for `-commands`,
  `-showextraoptions`, `-diagnostics` and `-parallel`. That needs `perl` and the script in `texmf-dist`.
- Perl's own warnings about a configuration ("isn't numeric", "uninitialized value") are not given.

## biber

Not the same as the original's, because it is random or says how Perl works:

- What comes in the random order of Perl's hashes: the lines "Overriding locale …" and "Field 'entryset' …", warnings about several entries that a source map
  makes, schemas (`.rng`), options and names' attributes in BibLaTeXML, and key aliases in `.bblxml`. Ours is always the same.
- " at …/X.pm line N." after messages, and the folder in which the original unpacks itself (`--cache`). `(eval N)` in messages about replacements is the same.
- Perl's own warnings on stderr ("isn't numeric", "uninitialized value", "Quantifier … can't match", those of `Text::Wrap`).
- `--debug` and `--trace` log little beyond what is logged without them.
- `HASH(0x…)` that the original writes for a list of names in some fields: ours leaves the field out.

Where the original ends with an error of Perl's (exit status 25), ours goes on:

- `https` sources: the release cannot load its OpenSSL. Ours fetches `http`, `https` and `ftp` with `curl`, whose errors have other words.
- `.bblxml` with annotations or with an entry that has both `crossref` and `xref`; `--output-format=bibtex` with a BibLaTeXML source; an invalid date in BibLaTeXML; tool mode
  whose sorting template is not called `tool`; an annotation without a value; a pattern for `nolabel` or `nolabelwidthcount` that leaves nothing of a label.
- Source maps for BibLaTeXML with `per_type`, `map_entry_clone`, a missing node to delete or to change, or a path that is none.

Limits:

- `--validate-control`, `--validate-config`, `--validate-bblxml` and `--validate-bltxml` only warn that no validation is available, and `--convert-control` writes no HTML.
- `--tool-config` says that the configuration for tool mode is part of the program.
- Source maps for BibLaTeXML know paths of child elements, `//`, attributes, `text()` and simple conditions, not all of XPath.
- Patterns are Perl's, without named characters (`\N{…}` with a name) and code; replacements know `$1`, `\U`, `\L` and the like, and no other variables of Perl.
- The encodings are those of `iconv` and Perl's tables; symbol fonts and EBCDIC are unknown.

## Versions

- `upmendex` and `bibtexu` sort with the system's ICU, so their logs name another version of ICU. The output is the same.

## Not there yet

- `mpost`: in PNG files, a line cut by a clip path with corners may differ in a single pixel (seen in 1 of about 1,000 figures).
- `mf`, `mflua`: the X11 window was tested against a server made for the tests, not a real one. `XDM-AUTHORIZATION-1` is absent.
- Traces of file searches (`KPATHSEA_DEBUG`, `--kpathsea-debug`, `-d` of the DVI programs) have the text of the original for each step, but often fewer steps, as
  search paths and settings are looked up only when they are needed. `kpsewhich -debug=8` shows the paths used and not all of them. The size of the hash tables is our own.
- `texlua`, `texluajit`: libraries written in C can be found and opened (`package.loadlib`, `package.cpath`), but their functions raise an error when called,
  because our machine does not offer Lua's C interface.
- `texlua`: `collectgarbage("step")` does nothing until a whole collection is due, and hooks for calls and returns see only the functions written in Lua.
- `luatex`: Type 1 fonts with wide characters may not be multiple-master, CID-keyed or Type 3 fonts, and `/Metrics` in them is ignored; the release's tree has none of these.
- `luatex`, `luahbtex`: `fontloader` reads no Type 3 fonts, and names in East Asian byte encodings are empty.
- `luatex`, `luahbtex`: fonts cut down by `luaharfbuzzsubset` have the same characters but other bytes. Without `keep_everything` they lose `GSUB`, `GPOS`, `GDEF`
  and hinting, pinning only some axes of a variable font gives a fixed one, and fonts with `CFF2` are refused. `mplib` was not tested with the package
  `luamplib`, which the release's tree does not have.
