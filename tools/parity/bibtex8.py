"""Parity cases for bibtex8."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BX_DIR = ROOT / "vendor/texlive-20260301-source/texk/bibtex-x"
TESTS_DIR = BX_DIR / "tests"
CSF_DIR = BX_DIR / "csf"
WEB2C_TESTS = ROOT / "vendor/texlive-20260301-source/texk/web2c/tests"


def _f(p: Path) -> bytes:
    return p.read_bytes()


def cases():
    # CLI options: help, version, bad options, missing aux
    yield ("help", {}, ["--help"], {})
    yield ("version", {}, ["--version"], {})
    yield ("no_args", {}, [], {})
    yield ("bad_opt", {}, ["--no-such-opt"], {})
    yield ("conflict_78", {}, ["-7", "-8", "x"], {})
    yield ("conflict_bh", {}, ["-B", "-H", "x"], {})
    yield ("missing_aux", {}, ["does_not_exist"], {})

    # Upstream bibtex8-sort.test: sort1/2/3 + casea with sort1/2/3.csf
    for i in (1, 2, 3):
        csf = f"sort{i}.csf"
        sort_files = {
            "xsort.aux": _f(TESTS_DIR / "sort.aux"),
            "teststyle.bst": _f(TESTS_DIR / "teststyle.bst"),
            "testdata.bib": _f(TESTS_DIR / "testdata.bib"),
            csf: _f(TESTS_DIR / csf),
        }
        yield (f"sort_{i}", sort_files, ["--csfile", csf, "xsort"], {})
        yield (f"sort_{i}_stats", sort_files, ["-s", "--csfile", csf, "xsort"], {})

        case_files = {
            "xcase.aux": _f(TESTS_DIR / "casea.aux"),
            "testcase.bst": _f(TESTS_DIR / "testcase.bst"),
            "testcasea.bib": _f(TESTS_DIR / "testcasea.bib"),
            csf: _f(TESTS_DIR / csf),
        }
        yield (f"case_{i}", case_files, ["--csfile", csf, "xcase"], {})

    # Upstream bibtex8-char.test: perioda, substra, txtprfxa, widtha, chara, namea
    csf_def = {"88591lat.csf": _f(CSF_DIR / "88591lat.csf")}
    yield ("char_period", {
        **csf_def,
        "xperioda.aux": _f(TESTS_DIR / "perioda.aux"),
        "testperiod.bst": _f(TESTS_DIR / "testperiod.bst"),
        "testperioda.bib": _f(TESTS_DIR / "testperioda.bib"),
    }, ["xperioda"], {})

    yield ("char_substr", {
        **csf_def,
        "xsubstra.aux": _f(TESTS_DIR / "substra.aux"),
        "testsubstr.bst": _f(TESTS_DIR / "testsubstr.bst"),
        "testsubstra.bib": _f(TESTS_DIR / "testsubstra.bib"),
    }, ["xsubstra"], {})

    yield ("char_txtprfx", {
        **csf_def,
        "xtxtprfxa.aux": _f(TESTS_DIR / "txtprfxa.aux"),
        "testtxtprfx.bst": _f(TESTS_DIR / "testtxtprfx.bst"),
        "ltnbib.bib": _f(TESTS_DIR / "ltnbib.bib"),
    }, ["xtxtprfxa"], {})

    yield ("char_width", {
        "sort1.csf": _f(TESTS_DIR / "sort1.csf"),
        "xwidtha.aux": _f(TESTS_DIR / "widtha.aux"),
        "testwidth.bst": _f(TESTS_DIR / "testwidth.bst"),
        "testwidtha.bib": _f(TESTS_DIR / "testwidtha.bib"),
    }, ["--csfile", "sort1.csf", "xwidtha"], {})

    yield ("char_chr", {
        **csf_def,
        "xchara.aux": _f(TESTS_DIR / "chara.aux"),
        "testchar.bst": _f(TESTS_DIR / "testchar.bst"),
        "testchara.bib": _f(TESTS_DIR / "testchara.bib"),
    }, ["xchara"], {})

    yield ("char_name", {
        **csf_def,
        "xnamea.aux": _f(TESTS_DIR / "namea.aux"),
        "testname.bst": _f(TESTS_DIR / "testname.bst"),
        "ltnbib.bib": _f(TESTS_DIR / "ltnbib.bib"),
    }, ["xnamea"], {"max_print_line": "119"})

    # Traditional 7-bit mode (-7) and raw 8-bit mode (-8) + -B/-H/-W/-M
    exampl_files = {
        **csf_def,
        "xexampl.aux": _f(WEB2C_TESTS / "exampl.aux"),
        "xampl.bib": _f(WEB2C_TESTS / "xampl.bib"),
    }
    yield ("exampl_7bit", exampl_files, ["-7", "-s", "xexampl"], {})
    yield ("exampl_8bit", exampl_files, ["-8", "-B", "xexampl"], {})
    yield ("exampl_csf", exampl_files, ["-H", "-M", "1", "xexampl"], {})
    yield ("exampl_wolfgang", exampl_files, ["-W", "xexampl"], {})

    # Bitwise & and | built-ins test
    bit_files = {
        **csf_def,
        "bit.aux": b"\\citation{a}\n\\bibstyle{bit}\n\\bibdata{bit}\n",
        "bit.bib": b"@misc{a, title={A}}\n",
        "bit.bst": (
            b"ENTRY { title } {} {}\n"
            b"FUNCTION {misc} { #12 #10 & int.to.str$ write$ \",\" write$ #12 #10 | int.to.str$ write$ newline$ }\n"
            b"READ\n"
            b"ITERATE {call.type$}\n"
        ),
    }
    yield ("bitwise_ops", bit_files, ["-s", "bit"], {})
