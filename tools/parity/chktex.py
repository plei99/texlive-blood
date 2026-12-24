"""Parity cases for chktex."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHKTEX_DIR = ROOT / "vendor/texlive-20260301-source/texk/chktex"
SRC_DIR = CHKTEX_DIR / "chktex-src"
RC_BYTES = (CHKTEX_DIR / "chktexrc").read_bytes()
TEST_TEX = (SRC_DIR / "Test.tex").read_bytes()
INPUT_TEX = (SRC_DIR / "input.tex").read_bytes()

BASIC_TEX = (
    b"\\documentclass{article}\n"
    b"\\begin{document}\n"
    b"Hello \\TeX world. See Fig. \\ref{a} and p. \\pageref{b}.\n"
    b"Some \"quoted\" text, e.g. foo and Mr. Smith.\n"
    b"Math: $sin(x) + 1...n$ and $$a^23 + b_(1) + c\\,$$.\n"
    b"Dash: 1-2, foo--bar, a --- b, and 3x4.\n"
    b"Parens: foo( bar )baz and (good).\n"
    b"Italic: {\\it hello} and {\\it ok\\/} and {\\it bad\\/}.\n"
    b"Suppressed: \\TeX world % chktex 1\n"
    b"File supp: \\TeX world % chktex-file 1\n"
    b"After supp: \\TeX world\n"
    b"\\verb|foo \"bar\" $x$|\n"
    b"\\starttext hello \\stopfoo\n"
    b"\\end{document}\n"
)

HEADER_TABS_TEX = (
    b"\\documentclass{article}\n"
    b"\"header quote\"\n"
    b"\\begin{document}\n"
    b"\tIndented\tline with  double spaces and ~ space.\n"
    b"Quotes: `a' and 'bad` and '''triple''' and `foo'.\n"
    b"Punct: hello , world!  CAPS. next\n"
    b"\\frenchspacing\n"
    b"CAPS. next\n"
    b"\\nonfrenchspacing\n"
    b"CAPS. next\n"
    b"\\begin{verbatim}\n"
    b"ignored \"quotes\" $math\n"
    b"\\end{verbatim} trailing\n"
    b"\\end{document}\n"
)

INC_TEX = b"Included \"text\" and \\not\\mid here.\n"
MAIN_REGEX_TEX = (
    b"\\documentclass{article}\n"
    b"\\begin{document}\n"
    b"\\input{inc}\n"
    b"Check \\not | and \\not \\mid and section~\\ref{x}.\n"
    b"\\end{document}\n"
)

UNCLOSED_TEX = (
    b"\\documentclass{article}\n"
    b"\\begin{document}\n"
    b"\\begin{itemize}\n"
    b"\\item (unclosed [bracket and $math\n"
    b"\\end{enumerate}\n"
    b"\\end{document}\n"
)

LOCAL_RC = (
    b"UserWarn { FIXME TODO } [ foobar ]\n"
    b"UserWarnRegex {\n"
    b"  (?!#-3:Avoid! baz)baz[0-9]+\n"
    b"  qux[a-z]+\n"
    b"}\n"
)

UW_TEX = (
    b"\\documentclass{article}\n"
    b"\\begin{document}\n"
    b"FIXME and FooBar and baz123 and quxabc.\n"
    b"Suppressed baz456 % chktex -3\n"
    b"\\end{document}\n"
)


def _subtests_files():
    files = {"chktexrc": RC_BYTES}
    troot = SRC_DIR / "tests"
    for p in troot.rglob("*"):
        if p.is_file():
            rel = p.relative_to(SRC_DIR).as_posix()
            files[rel] = p.read_bytes()
    return files


def cases():
    env = {"CHKTEX_CONFIG": "chktexrc"}
    up = {"chktexrc": RC_BYTES, "Test.tex": TEST_TEX, "input.tex": INPUT_TEX}
    basic = {"chktexrc": RC_BYTES, "sample.tex": BASIC_TEX}
    backup = {"chktexrc": RC_BYTES, "sample.tex": BASIC_TEX, "report.out": b"old report\n"}
    hdr = {"chktexrc": RC_BYTES, "hdr.tex": HEADER_TABS_TEX}
    reg = {"chktexrc": RC_BYTES, "inc.tex": INC_TEX, "main.tex": MAIN_REGEX_TEX}
    unc = {"chktexrc": RC_BYTES, "bad.tex": UNCLOSED_TEX}
    uw = {"chktexrc": RC_BYTES, "local.rc": LOCAL_RC, "uw.tex": UW_TEX}

    yield ("upstream_test_v5", up, ["-mall", "-r", "-g0", "-lchktexrc", "-v5", "Test.tex"], env)
    yield ("upstream_test_v1", up, ["-g0", "-lchktexrc", "-v1", "Test.tex"], env)
    yield ("upstream_test_v0", up, ["-q", "-g0", "-lchktexrc", "-v0", "Test.tex"], env)
    yield ("upstream_test_v2", up, ["-q", "-g0", "-lchktexrc", "-v2", "Test.tex"], env)
    yield ("upstream_test_v3", up, ["-q", "-g0", "-lchktexrc", "-v3", "Test.tex"], env)
    yield ("upstream_test_v6", up, ["-q", "-g0", "-lchktexrc", "-v6", "Test.tex"], env)
    yield ("upstream_subtests", _subtests_files(), ["-q", "-g0", "-lchktexrc", "-v0", "tests/main.tex"], env)
    yield ("basic_default", basic, ["-g0", "-lchktexrc", "sample.tex"], env)
    yield ("basic_nolinesupp", basic, ["-q", "-g0", "-lchktexrc", "-L", "-v0", "sample.tex"], env)
    yield ("basic_nowipeverb", basic, ["-q", "-g0", "-lchktexrc", "-x0", "-v0", "sample.tex"], env)
    yield ("basic_custom_fmt", basic, ["-q", "-g0", "-lchktexrc", "-p", "pseudo.tex", "-s", "|", "-f", "%f%b%l%b%c%b%n%b%k%b%m\n", "sample.tex"], env)
    yield ("basic_warn_toggle", basic, ["-q", "-g0", "-lchktexrc", "-n1", "-e2", "-m18", "-v0", "sample.tex"], env)
    yield ("basic_pipeverb", basic, ["-q", "-g0", "-lchktexrc", "-v1", "-V0", "sample.tex"], env)
    yield ("output_backup", backup, ["-g0", "-lchktexrc", "-v0", "-o", "report.out", "sample.tex"], env)
    yield ("output_nobackup", backup, ["-g0", "-lchktexrc", "-b0", "-v0", "-o", "report.out", "sample.tex"], env)
    yield ("header_on", hdr, ["-q", "-g0", "-lchktexrc", "-H1", "-w30", "-S", "TabSize=4", "-S", "QuoteStyle=Logical", "-v1", "hdr.tex"], env)
    yield ("header_off", hdr, ["-q", "-g0", "-lchktexrc", "-H0", "-v0", "hdr.tex"], env)
    yield ("input_on", reg, ["-q", "-g0", "-lchktexrc", "-I1", "-v0", "main.tex"], env)
    yield ("input_off", reg, ["-q", "-g0", "-lchktexrc", "-I0", "-v0", "main.tex"], env)
    yield ("unclosed", unc, ["-g0", "-lchktexrc", "-v1", "bad.tex"], env)
    yield ("userwarn", uw, ["-q", "-g0", "-lchktexrc", "-llocal.rc", "-v0", "uw.tex"], env)
    yield ("version", basic, ["-W"], env)
    yield ("help", basic, ["-h"], env)
    yield ("license", basic, ["-i"], env)
    yield ("missing_file", basic, ["-g0", "-lchktexrc", "does_not_exist.tex"], env)
