"""Parity cases for bibtexu: upstream's own tests, its styles on made-up entries in many scripts, and the options."""

import random
import re
from pathlib import Path

import bibtex
from bibtex8 import mistakes

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "vendor/texlive-20260301-source/texk"
TESTS = SRC / "bibtex-x/tests"
C = {"LC_ALL": "C", "LANGUAGE": "C"}


def mask(b):
    """The version of ICU: the system's here, TeX Live's in the reference."""
    return re.sub(rb"ICU version [0-9.]+", b"ICU version", b)


def upstream(test, *names, aux=None):
    files = {"x%s.aux" % test: (TESTS / ("%s.aux" % (aux or test))).read_bytes()}
    for n in names:
        files[n] = (TESTS / n).read_bytes()
    return files


WORDS = ("Élan été ÅNGSTRÖM naïve straße STRASSE Œuvre œuvre Łódź łódź Ñandú ﬁn ŉ Ðað þorn İstanbul ısı "
         "Привет МИР война Война Ωmega ωμέγα ΣΊΣΥΦΟΣ σοφός Ἀθῆναι Đorđe đak Šibenik šibenik Žižek čaj Čaj "
         "東京 日本語 ひらがな カタカナ ｶﾀｶﾅ ＡＢＣ 中文 漢字かな 한국어 한글 ㄅㄆㄇ 𠀀𠮷 𝔸𝔹 😀 e\u0301a n\u0303o "
         "and the of Alpha beta GAMMA {\\'e}tude {\\\"O}l {\\ss} {\\OE}uvre {\\l}a {\\AA}s {NATO} {\\i}n x-y").split()
NAMES = ["Émile Zola", "Zola, Émile", "von Österreich, Öttö", "Łukasz Żółw", "Иван Петрович Сидоров", "Ζωή Παπαδοπούλου",
         "山田 太郎", "山田　太郎", "김 철수", "Đặng, Thị Ánh", "de la Vallée Poussin, Charles", "Åse {\\O}st", "Jean-Étienne Ünal",
         "Müller, III, Jörg", "{Ünicode Consortium}", "ʻAlī ibn Ṣāliḥ"]

STYLE = b"""ENTRY { author title note } { width } { label }
INTEGERS { n len }
STRINGS { s t }
FUNCTION {show} { write$ "|" write$ }
FUNCTION {num} { int.to.str$ show }
FUNCTION {letters} { 's := #1 'n := s text.length$ 'len :=
  { n len > { #0 } { #1 } if$ } { s n #1 substring$ show n #1 + 'n := } while$ }
FUNCTION {article} {
  title empty$ { "" } { title } if$ 's :=
  s "l" change.case$ show s "u" change.case$ show s "t" change.case$ show
  s purify$ show s width$ num s text.length$ num s num.names$ num
  s #3 text.prefix$ show s #2 #3 substring$ show s #-2 #3 substring$ show s #1 #4 substring$ show s #-1 #2 substring$ show
  s #1 #1 substring$ duplicate$ empty$ { pop$ #0 } { chr.to.int$ } if$ duplicate$ num int.to.chr$ show
  s is.cjk.str$ num s is.kanji.str$ num s add.period$ show newline$
  s letters newline$
  author empty$ { "" } { author } if$ 't :=
  #1 'n := t num.names$ 'len :=
  { n len > { #0 } { #1 } if$ }
  { t n "{ff }{vv }{ll}{, jj}" format.name$ show t n "{f. }{v. }{l.}{j}" format.name$ show
    t n "{f{-}}{vv~}{ll{.}}" format.name$ show n #1 + 'n := } while$ newline$
  note empty$ { } { note write$ newline$ } if$
}
FUNCTION {default.type} { article }
FUNCTION {presort} { title empty$ { cite$ } { title } if$ purify$ #1 entry.max$ substring$ 'sort.key$ := }
FUNCTION {plainkey} { title empty$ { cite$ } { title } if$ 'sort.key$ := }
FUNCTION {named} { "* " cite$ * write$ newline$ }
READ
ITERATE {article}
ITERATE {%s}
SORT
ITERATE {named}
"""


# In the original, a character whose other case has another number of bytes leaves the string's length as it was,
# and a colon before a character of several bytes makes change.case$ start in the middle of it.
GROWS = set("ﬁn ŉ ısı İstanbul Ἀθῆναι ΣΊΣΥΦΟΣ".split())


def made(seed):
    r = random.Random(seed)
    out = []
    keys = []
    for i in range(r.randint(3, 25)):
        key = r.choice(["k", "ключ", "é", "鍵"]) + str(i)
        keys.append(key)
        words = [w for w in WORDS if w not in GROWS and not (seed % 6 == 2 and re.search('[iI]', w))]      # i and İ, in Turkish
        def title(lo, hi):
            return r.choice([" ", " ", " ", ":", ", ", "", "\u3000"]).join(r.choice(words) for _ in range(r.randint(lo, hi))) + r.choice(["", ".", "?", "。", "！", "}{", "‽"][:5] + ["‽"])
        names = r.choice([" and ", " and ", "、", "，"]).join(r.choice(NAMES) for _ in range(r.randint(1, 4)))
        out.append("@article{%s,\n  author = {%s},\n  title = {%s},\n  note = {%s}}\n" % (key, names, title(1, 7), title(10, 60)))
    aux = "\\bibstyle{made}\n\\bibdata{made}\n" + "".join("\\citation{%s}\n" % k for k in r.sample(keys, len(keys)))
    style = STYLE % (b"presort" if seed % 2 else b"plainkey")
    return {"m.aux": aux.encode(), "made.bib": "".join(out).encode(), "made.bst": style}


# Strings that are not UTF-8, in statements for one entry.
STATEMENTS = [
    b'"a\xc3b\x80c\xf5d" duplicate$ width$ top$ duplicate$ text.length$ top$ duplicate$ purify$ top$ #4 text.prefix$ top$',
    b'"\xff Al and \xe9 Be and {\\\'\xe9}t Ce" duplicate$ num.names$ top$ duplicate$ #1 "{f. }{ll}" format.name$ top$ #3 "{f. }{ll}" format.name$ top$',
    b'"\xe2\x80 \xf0\x9f\x98 x\xed\xa0\x80 yz" duplicate$ #1 #1 substring$ top$ duplicate$ #1 #3 substring$ top$ width$ top$',
    b'"\xe3\x81\x22 chr.to.int$ top$ "\xe3\x81z" chr.to.int$ top$ #0 int.to.chr$ duplicate$ * top$ #65536 int.to.chr$ #55296 int.to.chr$ * top$',
    b'"\xe3\x80\x82}" add.period$ top$ "x\x80\x82" add.period$ top$ "\xe3A\x82" add.period$ top$',
]


def cases():
    for name, files, args, env in mistakes():
        yield ("bibtex-" + name, files, args, C | env)
    for i, s in enumerate(STATEMENTS):
        yield ("statements-%d" % i, bibtex.tiny("") | {"t.bst": (bibtex.TINY % ("FUNCTION{go}{@}", "ITERATE{go}")).encode().replace(b"@", s)}, ["-t", "t"], C)
    for o in (["--help"], ["--version"], ["-?"], [], ["--no-such-opt"], ["-7", "x"], ["-c", "a", "x"], ["--8bit", "x"], ["-B", "-H", "x"],
              ["nothing"], ["a", "b"], ["-M", "x", "a"], ["-l"], ["-o"]):
        yield ("option" + "".join(o), {}, o, C)
    bst = SRC / "../texk/tests/texmf"
    find = {"BSTINPUTS": ".:%s:%s" % (SRC / "tests/texmf", SRC / "web2c/tests"), "BIBINPUTS": "."}
    for t, more in (("ubasic", []), ("urange", []), ("yannis", ["-l", "fr", "-o", "fr"])):
        for extra in ([], ["-s"], ["-t", "-d", "all"]):
            yield (t + "".join(extra), upstream(t, t + ".bib"), extra + more + ["x" + t], find)
    for t, names in (("periodu", ("testperiod.bst", "testperiodu.bib")), ("substru", ("testsubstr.bst", "testsubstru.bib")),
                     ("txtprfxu", ("testtxtprfx.bst", "mlgbib.bib")), ("widthu", ("testwidth.bst", "testwidthu.bib")),
                     ("charu", ("testchar.bst", "testcharu.bib")), ("nameu", ("testname.bst", "mlgbib.bib")),
                     ("iscjku", ("testiscjk.bst", "testiscjku.bib")), ("caseu", ("testcase.bst", "testcaseu.bib"))):
        for w in ("79", "119", "30"):
            yield ("%s-%s" % (t, w), upstream(t, *names), ["x" + t], dict(C, max_print_line=w))
        yield (t + "-tr", upstream(t, *names), ["-l", "tr", "x" + t], C)
    for loc in ("en", "az", "da", "fi", "tr", "de", "ru", "ja", "zh", "xx"):
        yield ("sortu-" + loc, upstream("sortu", "teststyle.bst", "testsortu.bib"), ["-o", loc, "xsortu"], C)
    for env in ({}, C, {"LC_ALL": "en_US.UTF-8"}, {"LC_ALL": "da_DK.UTF-8"}, {"LC_ALL": "tr_TR.UTF-8"}):
        yield ("locale-" + env.get("LC_ALL", ""), upstream("sortu", "teststyle.bst", "testsortu.bib"), ["xsortu"], env)
    web = SRC / "web2c/tests"
    for style in ("plain", "alpha", "abbrv", "unsrt"):
        aux = (web / "exampl.aux").read_bytes().replace(b"apalike", style.encode()).replace(b"{plain}", b"{%s}" % style.encode())
        yield ("exampl-" + style, {"exampl.aux": aux, "xampl.bib": (web / "xampl.bib").read_bytes()}, ["-s", "exampl"], C)
    # Comprehensive --debug / --trace / --statistics combinations & error cases for bibtexu
    ubasic_files = upstream("ubasic", "ubasic.bib")
    for kw in ("csf", "io", "mem", "misc", "search", "all", "", "unknown", "io,mem", "csf+misc", "foo,mem,bar"):
        tag = kw.replace(",", "_").replace("+", "_") or "empty"
        yield ("dbg-" + tag, ubasic_files, [f"--debug={kw}", "xubasic"], find)
    yield ("dbg-override", ubasic_files, ["-d", "mem", "-d", "io", "xubasic"], find)
    yield ("dbg-misc-help", {}, ["-d", "misc", "--help"], C)
    yield ("dbg-misc-version", {}, ["-d", "misc", "--version"], C)
    yield ("dbg-all-missing-aux", {}, ["-t", "-s", "-d", "all", "does_not_exist"], C)
    yield ("ubasic-t", ubasic_files, ["-t", "xubasic"], find)
    yield ("ubasic-t-s", ubasic_files, ["-t", "-s", "xubasic"], find)
    yield ("ubasic-s-dall", ubasic_files, ["-s", "-d", "all", "xubasic"], find)
    yield ("ubasic-t-s-dall", ubasic_files, ["-t", "-s", "-d", "all", "xubasic"], find)
    yield ("sortu-en-t-dall", upstream("sortu", "teststyle.bst", "testsortu.bib"), ["-t", "-s", "-d", "all", "-o", "en", "xsortu"], C)
    yield ("sortu-da-t-dall", upstream("sortu", "teststyle.bst", "testsortu.bib"), ["-t", "-s", "-d", "all", "-o", "da", "xsortu"], C)
    yield ("exampl-plain-t-s-dall", {
        "exampl.aux": (web / "exampl.aux").read_bytes(),
        "xampl.bib": (web / "xampl.bib").read_bytes(),
    }, ["-t", "-s", "-d", "all", "exampl"], C)
    yield ("err-aux-bst-bib-t-s-dall", {
        "e.aux": b"\\citation{a,a,A,missing}\n\\@input{sub.aux}\n\\@input{nope.aux}\n\\bibstyle{bad}\n\\bibdata{e}\n",
        "sub.aux": b"\\citation{b}\n",
        "e.bib": (
            b"@string{M = \"hello\"}\n"
            b"@article{a, title = M # \" world\", crossref = {missing_p}}\n"
            b"@article{b, title = {unbal}}, year = 2020}\n"
        ),
        "bad.bst": (
            b"ENTRY { title } { ei } { es }\n"
            b"INTEGERS { gi }\n"
            b"STRINGS { gs }\n"
            b"FUNCTION {badfn} { #bad NoFn badfn 'badfn pop$ }\n"
            b"FUNCTION {article} { title 'es := #1 'ei := }\n"
            b"READ\n"
            b"EXECUTE {badfn}\n"
            b"ITERATE {call.type$}\n"
            b"SORT\n"
            b"REVERSE {article}\n"
        ),
    }, ["-t", "-s", "-d", "all", "e"], C)
    yield ("err-bst-eof-t-s-dall", {
        "e.aux": b"\\citation{a}\n\\bibstyle{eof}\n\\bibdata{e}\n",
        "e.bib": b"@misc{a, title={A}}\n",
        "eof.bst": b"ENTRY { title } {} {}\nBOGUS_AT_EOF",
    }, ["-t", "-s", "-d", "all", "e"], C)
    big_fn = b" ".join([b"#1"] * 55 + [b"pop$"] * 55)
    yield ("realloc-fn-stack-t-s-dall", {
        "r.aux": b"\\citation{a}\n\\bibstyle{r}\n\\bibdata{r}\n",
        "r.bib": b"@misc{a, title={A}}\n",
        "r.bst": b"ENTRY { title } {} {}\nFUNCTION {big} { " + big_fn + b" }\nREAD\nEXECUTE {big}\n",
    }, ["-t", "-s", "-d", "all", "r"], C)
    for i in range(150):
        where = [[], ["-o", "sv"], ["-l", "tr", "-o", "tr"], ["-o", "ru"], ["-l", "el"], ["-o", "ja"]][i % 6]
        yield ("made-%d" % i, made(i), where + ["m"], dict(C, max_print_line=random.Random(i).choice(["79", "30", "50", "1000"])))
