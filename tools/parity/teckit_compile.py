"""Parity cases for teckit_compile."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TECKIT_DIR = ROOT / "vendor/texlive-20260301-source/libs/teckit"
TEST_DIR = TECKIT_DIR / "TECkit-src/test"
FONTMAP_DIR = ROOT / "texlive-release/texmf-dist/fonts/misc/xetex/fontmapping"

TEX_TEXT_MAP = (TECKIT_DIR / "tex-text.map").read_bytes()
ISO_MAP = (TEST_DIR / "ISO-8859-1.map").read_bytes()
SIL_GREEK_MAP = (TEST_DIR / "SILGreek2004-04-27.map").read_bytes()

# Synthetic map exercising Unicode names, Define macros, classes, ranges, contexts, groups,
# tags, copy (@tag), repeats, normalization passes, supplementary chars, and UTF-8 source.
RICH_MAP = (
    b"LHSName \"Test-Rich-2026\"\n"
    b"RHSName \"UNICODE\"\n"
    b"LHSDescription \"Rich synthetic test mapping\"\n"
    b"Version \"1.0\"\n"
    b"Contact \"test@example.org\"\n"
    b"Copyright \"Public domain\"\n"
    b"LHSFlags (ExpectsNFD)\n"
    b"RHSFlags (GeneratesNFC)\n"
    b"\n"
    b"Define MY_A latin_small_letter_a\n"
    b"\n"
    b"Pass(Byte_Unicode)\n"
    b"ByteDefault 0x3F\n"
    b"UniDefault U+FFFD\n"
    b"ByteClass [lower] = ('a'..'z')\n"
    b"UniClass [ulower] = (U+0061..U+007A)\n"
    b"ByteClass [vowels] = ('a' 'e' 'i' 'o' 'u')\n"
    b"UniClass [uvowels] = (latin_small_letter_a latin_small_letter_e latin_small_letter_i latin_small_letter_o latin_small_letter_u)\n"
    b"\n"
    b"[lower] <> [ulower]\n"
    b"'A' <> MY_A\n"
    b"'B' > U+1D400 ; supplementary plane char\n"
    b"0x80 0x81 <> U+00E9 / _ [vowels]\n"
    b"('x' | 'y')=g 'z' <> U+0058 @g\n"
    b"'q' {1,3} <> U+0051\n"
    b"^[vowels] '!' > U+00A1\n"
    b"\n"
    b"Pass(NFC)\n"
    b"\n"
    b"Pass(Unicode)\n"
    b"Class [math_a] = (U+1D400..U+1D405)\n"
    b"Class [ascii_a] = (U+0041..U+0046)\n"
    b"[math_a] <> [ascii_a]\n"
    b"U+002D U+002D > U+2013\n"
    b"U+002D U+002D U+002D > U+2014\n"
)

UTF8_MAP = (
    "LHSName \"UTF8-Map\"\n"
    "Pass(Unicode)\n"
    "\"é\" <> \"e\" U+0301\n"
    "\"α\" > \"a\"\n"
).encode("utf-8")

BAD_MAP = (
    b"LHSName \"Broken\"\n"
    b"Pass(Byte_Unicode)\n"
    b"[undef] <> U+0041\n"
    b"0x100 <> U+0042\n"
)


def cases():
    # Upstream teckit.test: tex-text.map (compressed, uncompressed, XML, stdout)
    yield ("tex_text_default", {"tex-text.map": TEX_TEXT_MAP}, ["tex-text.map"], {})
    yield ("tex_text_out", {"tex-text.map": TEX_TEXT_MAP}, ["tex-text.map", "-o", "out.tec"], {})
    yield ("tex_text_uncomp", {"tex-text.map": TEX_TEXT_MAP}, ["-z", "tex-text.map", "-o", "out.tec"], {})
    yield ("tex_text_xml", {"tex-text.map": TEX_TEXT_MAP}, ["-x", "tex-text.map", "-o", "out.xml"], {})
    yield ("tex_text_stdout", {"tex-text.map": TEX_TEXT_MAP}, ["tex-text.map", "-o", "-"], {})
    yield ("tex_text_noext", {"tex-text.map": TEX_TEXT_MAP}, ["tex-text", "-o", "out.tec"], {})

    # Upstream TECkit-src/test maps
    yield ("iso_8859_1", {"ISO-8859-1.map": ISO_MAP}, ["ISO-8859-1.map"], {})
    yield ("iso_8859_1_uncomp", {"ISO-8859-1.map": ISO_MAP}, ["-z", "ISO-8859-1.map"], {})
    yield ("sil_greek", {"SILGreek.map": SIL_GREEK_MAP}, ["SILGreek.map"], {})
    yield ("sil_greek_uncomp", {"SILGreek.map": SIL_GREEK_MAP}, ["-z", "SILGreek.map"], {})
    yield ("sil_greek_xml", {"SILGreek.map": SIL_GREEK_MAP}, ["-x", "SILGreek.map"], {})

    # Synthetic rich features
    yield ("rich_comp", {"rich.map": RICH_MAP}, ["rich.map"], {})
    yield ("rich_uncomp", {"rich.map": RICH_MAP}, ["-z", "rich.map"], {})
    yield ("rich_xml", {"rich.map": RICH_MAP}, ["-x", "rich.map"], {})
    yield ("utf8_flag", {"utf8.map": UTF8_MAP}, ["-u", "utf8.map"], {})
    yield ("utf8_bom", {"utf8.map": b"\xef\xbb\xbf" + UTF8_MAP}, ["utf8.map"], {})

    # Real TeX Live fontmapping files (arabxetex, unimath, etc.)
    real_maps = [
        ("real_unimath_bf", FONTMAP_DIR / "unimath-plain-xetex/unimath-bf.map"),
        ("real_arabtex_fullvoc", FONTMAP_DIR / "arabxetex/arabtex-fullvoc.map"),
        ("real_arabtex_urdu", FONTMAP_DIR / "arabxetex/arabtex-urdu-fullvoc.map"),
    ]
    for name, path in real_maps:
        if path.exists():
            data = path.read_bytes()
            yield (name, {path.name: data}, [path.name], {})
            yield (name + "_z", {path.name: data}, ["-z", path.name], {})

    # CLI & compilation errors
    yield ("bad_map", {"bad.map": BAD_MAP}, ["bad.map"], {})
    yield ("no_args", {}, [], {})
    yield ("bad_opt", {}, ["-q"], {})
    yield ("missing_file", {}, ["nonexistent.map"], {})

    # Unicode character name table boundary & mixed-case lookups
    uname_map = (
        b"LHSName \"UName-Bounds\"\n"
        b"RHSName \"UNICODE\"\n"
        b"Pass(Unicode)\n"
        b"abacus <> U+E000\n"
        b"Account_Of <> U+E001\n"
        b"Z_NOTATION_TYPE_COLON <> U+E002\n"
        b"mathematical_bold_capital_a <> U+E003\n"
        b"zero_width_joiner <> U+E004\n"
    )
    yield ("uname_bounds", {"uname.map": uname_map}, ["uname.map"], {})
