"""Parity cases for bibtex8."""

from pathlib import Path

import bibtex

ROOT = Path(__file__).resolve().parent.parent.parent
BX_DIR = ROOT / "vendor/texlive-20260301-source/texk/bibtex-x"
TESTS_DIR = BX_DIR / "tests"
CSF_DIR = BX_DIR / "csf"
WEB2C_TESTS = ROOT / "vendor/texlive-20260301-source/texk/web2c/tests"


def _f(p: Path) -> bytes:
    return p.read_bytes()


def mistakes():
    """bibtex's own small cases: odd styles, databases and .aux files.

    Not those with a mistake in the line of `read`: the originals show a piece of the database there."""
    for name, files, args, env in bibtex.cases():
        if "READ " not in str(files.get("t.bst")) and name.startswith(("aux-", "run-", "bst-", "db-", "tiny", "crlf", "small-sizes", "bad-size")):
            yield name, files, args, env


# Statements for one entry, `one`, in a style that has the integer variables i and n and the strings s and label.
STATEMENTS = [
    b'#99999999999 int.to.str$ write$ #2147483647 #1 + top$ #3000000000 \'i := i top$ i \'n := n #2 + top$',
    b'"a\x01b\tc\x7f" duplicate$ write$ top$ "d\x02" cite$ * top$',
    b'#10 int.to.chr$ duplicate$ empty$ top$ "x" swap$ * write$ newline$ #10 int.to.chr$ chr.to.int$ top$ #13 int.to.chr$ warning$',
    b'", Al" duplicate$ #1 "{vv~}{ll}{, f.}" format.name$ top$ #1 "{ ll{ }}{x v}" format.name$ top$',
    b'"A: " "t" change.case$ " BC D" "t" change.case$ * top$ " BC" "t" change.case$ top$',
]


def cases():
    for name, files, args, env in mistakes():
        yield (f"bibtex_{name}", files, ["-8", *args], env)
    for i, s in enumerate(STATEMENTS):
        yield (f"statements_{i}", bibtex.tiny("") | {"t.bst": (bibtex.TINY % ("FUNCTION{go}{@}", "ITERATE{go}")).encode().replace(b"@", s)}, ["-8", "t"], {})
    for a in (["--mc", "3"], ["--m", "3"], ["--trace=3", "t"], ["--csf"], ["--stat", "--big", "--trad", "t"], ["-8M", "0", "t"], ["-8", "t.AUX"]):
        yield ("options_" + "_".join(a), bibtex.tiny(), a, {})
    yield ("damaged_csf", {**bibtex.tiny(), "odd.csf": (
        b"\\lowupcase{ ^^e4 ^^0xc4\n a b \xe9 }\\lowercase { ^^ C9 ^^ e9 ^^d6 ^^F6 }\n\\ORDER{ a }\\nosuch\n{ x }\n"
        b"\\order{ A - C\n \t D_F ^^e4 % x\n -G\n _h * \xe9"
    )}, ["-t", "-s", "-c", "odd", "t"], {})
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

    # Every --debug keyword alone, combinations, empty, unknown, --trace, --statistics
    dbg_files = {
        "xsort.aux": _f(TESTS_DIR / "sort.aux"),
        "teststyle.bst": _f(TESTS_DIR / "teststyle.bst"),
        "testdata.bib": _f(TESTS_DIR / "testdata.bib"),
        "sort1.csf": _f(TESTS_DIR / "sort1.csf"),
    }
    for kw in ("csf", "io", "mem", "misc", "search", "all", "", "unknown", "io,mem", "csf+misc", "foo,mem,bar"):
        tag = kw.replace(",", "_").replace("+", "_") or "empty"
        yield (f"dbg_{tag}", dbg_files, [f"--debug={kw}", "--csfile", "sort1.csf", "xsort"], {})
    yield ("dbg_override", dbg_files, ["-d", "mem", "-d", "io", "--csfile", "sort1.csf", "xsort"], {})
    yield ("dbg_misc_help", {}, ["-d", "misc", "--help"], {})
    yield ("dbg_misc_version", {}, ["-d", "misc", "--version"], {})
    yield ("dbg_misc_badopt", {}, ["-d", "misc", "--no-such-opt"], {})
    yield ("dbg_all_missing_aux", {}, ["-t", "-s", "-d", "all", "does_not_exist"], {})
    yield ("trace_sort1", dbg_files, ["-t", "--csfile", "sort1.csf", "xsort"], {})
    yield ("trace_stats_dbg_sort1", dbg_files, ["-t", "-s", "-d", "all", "--csfile", "sort1.csf", "xsort"], {})
    yield ("trace_stats_dbg_7bit", exampl_files, ["-7", "-t", "-s", "-d", "all", "xexampl"], {})
    yield ("trace_stats_dbg_8bit", exampl_files, ["-8", "-t", "-s", "-d", "all", "xexampl"], {})
    yield ("trace_stats_dbg_exampl", exampl_files, ["-t", "-s", "-d", "all", "xexampl"], {})
    yield ("trace_stats_dbg_bitwise", bit_files, ["-t", "-s", "-d", "all", "bit"], {})
    yield ("dbg_csf_missing", {
        "bit.aux": bit_files["bit.aux"],
        "bit.bib": bit_files["bit.bib"],
        "bit.bst": bit_files["bit.bst"],
    }, ["-d", "all", "--csfile", "no_such.csf", "bit"], {})
    yield ("dbg_csf_sections", {
        "bit.aux": bit_files["bit.aux"],
        "bit.bib": bit_files["bit.bib"],
        "bit.bst": bit_files["bit.bst"],
        "custom.csf": b"\\lowercase{\n  ^^c0 ^^e0\n}\n\\uppercase{\n  ^^e1 ^^c1\n}\n\\order{\n  \tA-Z\n  a-z\n}\n",
    }, ["-d", "csf", "--csfile", "custom.csf", "bit"], {})

    # Error cases in .aux, .bst, .bib under -t -s -d all
    yield ("err_aux_missing_files", {
        **csf_def,
        "e.aux": (
            b"\\citation{KeyA,KeyA,keya,*,*}\n"
            b"\\@input{sub.aux}\n"
            b"\\@input{no_such.aux}\n"
            b"\\@input{bad.txt}\n"
            b"\\bibstyle{no_such_bst}\n"
            b"\\bibdata{no_such_bib}\n"
        ),
        "sub.aux": b"\\citation{KeyB}\n\\citation{bad arg}\n\\citation{ok}extra\n\\citation{unclosed\n",
    }, ["-t", "-s", "-d", "all", "e"], {})

    yield ("err_aux_empty", {
        **csf_def,
        "e.aux": b"% nothing here\n",
    }, ["-t", "-s", "-d", "all", "e"], {})

    yield ("err_bst_syntax_and_exec", {
        **csf_def,
        "e.aux": b"\\citation{a,missingkey}\n\\bibstyle{bad}\n\\bibdata{e}\n",
        "e.bib": (
            b"@comment{ignored}\n"
            b"@preamble{\"P\"}\n"
            b"@string{MyMac = \"val\"}\n"
            b"@Article{a, Title = MyMac # \" extra\", Extra = {x}, Title = {dup}}\n"
            b"@Article{a, title = {repeated}}\n"
            b"@UnknownType{u, title = undefmac}\n"
        ),
        "bad.bst": (
            b"READ\n"
            b"SORT\n"
            b"ENTRY { Title Author } { EInt } { EStr }\n"
            b"ENTRY { dup }\n"
            b"INTEGERS { GInt }\n"
            b"STRINGS { GStr s1 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 }\n"
            b"MACRO { MyM } { \"hello\" }\n"
            b"MACRO { MyM } { \"dup\" }\n"
            b"FUNCTION {MyRec} {\n"
            b"  #abc\n"
            b"  #12x\n"
            b"  \"unterminated\n"
            b"  \"ok\"y\n"
            b"  NoSuchFn\n"
            b"  'NoSuchQuoted\n"
            b"  MyRec\n"
            b"  'MyRec\n"
            b"  #5 'GInt :=\n"
            b"  \"hi\" 'GStr :=\n"
            b"  #1 #2 + pop$\n"
            b"  { #1 } { \"yes\" write$ } { \"no\" write$ } if$\n"
            b"}\n"
            b"FUNCTION {Article} {\n"
            b"  Title missing$ { \"\" } { Title } if$ 'EStr :=\n"
            b"  #7 'EInt :=\n"
            b"  Author empty$ pop$\n"
            b"  pop$\n"
            b"  #1 \"x\" =\n"
            b"  pop$\n"
            b"  \"leftover\"\n"
            b"}\n"
            b"READ\n"
            b"READ\n"
            b"MACRO { Late } { \"x\" }\n"
            b"EXECUTE { MyRec }\n"
            b"ITERATE { Call.Type$ }\n"
            b"SORT\n"
            b"REVERSE { Article }\n"
            b"BOGUS\n"
        ),
    }, ["-t", "-s", "-d", "all", "e"], {})

    yield ("err_bst_eof", {
        **csf_def,
        "e.aux": b"\\citation{a}\n\\bibstyle{eof}\n\\bibdata{e}\n",
        "e.bib": b"@misc{a, title={A}}\n",
        "eof.bst": b"ENTRY { title } {} {}\nBOGUS_AT_EOF",
    }, ["-t", "-s", "-d", "all", "e"], {})

    yield ("err_bib_syntax_and_xref", {
        **csf_def,
        "e.aux": b"\\citation{c1,c2,c3}\n\\bibstyle{plain}\n\\bibdata{e}\n",
        "e.bib": (
            b"@article{c1, author={A}, title={T}, journal={J}, year=2020, crossref={p1}}\n"
            b"@article{c2, author={B}, title={T2}, journal={J}, year=2020, crossref={missing_parent}}\n"
            b"@article{c3, author={C}, title={Unbal}}, year=2020}\n"
            b"@article{p1, author={P}, title={PT}, journal={J}, year=2020, crossref={p2}}\n"
            b"@article{p2, author={P2}, title={PT2}, journal={J}, year=2020}\n"
            b"@article{bad1 title={no comma}}\n"
            b"@article{bad2, title {no equals}}\n"
            b"@string{self = self}\n"
        ),
    }, ["-t", "-s", "-d", "all", "e"], {})

    # Reallocation stress: >50 tokens in one function (singl_function) and >50 stack items (lit_stack)
    big_fn = b" ".join([b"#1"] * 55 + [b"pop$"] * 55)
    yield ("realloc_fn_and_stack", {
        **csf_def,
        "r.aux": b"\\citation{a}\n\\bibstyle{r}\n\\bibdata{r}\n",
        "r.bib": b"@misc{a, title={A}}\n",
        "r.bst": b"ENTRY { title } {} {}\nFUNCTION {big} { " + big_fn + b" }\nREAD\nEXECUTE {big}\n",
    }, ["-t", "-s", "-d", "all", "r"], {})

    # Reallocation stress: >20000-byte line (buffer/ex_buf/name_tok/out_buf/sv_buffer) & >65000 pool
    long_val = b"x" * 21000
    yield ("realloc_buf_and_pool", {
        **csf_def,
        "b.aux": b"\\citation{a,b,c,d}\n\\bibstyle{b}\n\\bibdata{b}\n",
        "b.bib": (
            b"@misc{a, title={" + long_val + b"}}\n"
            b"@misc{b, title={y" + long_val + b"}}\n"
            b"@misc{c, title={z" + long_val + b"}}\n"
            b"@misc{d, title={w" + long_val + b"}}\n"
        ),
        "b.bst": b"ENTRY { title } {} {}\nFUNCTION {misc} { title write$ newline$ }\nREAD\nITERATE {call.type$}\n",
    }, ["-s", "-d", "mem", "b"], {})

    # Reallocation stress: >750 cites (cite_info/cite_list/entry_exists/type_list/field_info)
    many_aux = b"\\bibstyle{m}\n\\bibdata{m}\n" + b"".join(f"\\citation{{k{i}}}\n".encode() for i in range(760))
    many_bib = b"".join(f"@misc{{k{i}, title={{T{i}}}}}\n".encode() for i in range(760))
    yield ("realloc_cites_and_fields", {
        **csf_def,
        "m.aux": many_aux,
        "m.bib": many_bib,
        "m.bst": b"ENTRY { title f1 f2 f3 f4 f5 f6 } {} {}\nFUNCTION {misc} {}\nREAD\n",
    }, ["-s", "-d", "mem", "m"], {})
