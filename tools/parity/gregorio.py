"""Parity cases for gregorio."""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
GSRC = ROOT / "vendor/texlive-20260301-source/texk/gregorio/gregorio-src"
TEX = GSRC / "tex"

SYNTH_NEUMES = """name: Neume Test;
annotation: Ant.;
annotation: VIII g;
mode: 8;
mode-modifier: t;
mode-differentia: G;
author: Test Author;
gabc-copyright: Public Domain;
score-copyright: CC0;
%%
(c4) Al(f)le(gh)lú(hih)ia,(g.) *(,)
Dó(g_h_i_)mi(h'g)nus(f_0e_2d_3) re(f_4g_5)gná(h..g'1)vit(f.0g.1) (;)
ve(fg!hvGF'E)ni(d~)te(e<) ad(f>)o(gvv)ré(gvvv)mus(hss) e(hsss<)um,(g) (:)
in(g@h@i) pó(h@[ghfg])pu(f)lo(gqr) su(gR)o(gr0) (,)
e(gx)xúl(gx?gX)tet(f#f#?f##) cor(gygy?gY) me(g=)um.(f) (::)
"""

SYNTH_STYLES_TRANS = """name: Styles and Translations;
%%
(c4) <i>Pó</i>(f)pu(g)lus(h) <b>Si</b>(i)on,(h,) [People of Zion]
<sc>ec</sc>(g)ce(f) <tt>Dó</tt>(g)mi(h)nus(g.) [/]
<ul>vé</ul>(f)ni(g)et(h) <c>ad</c>(g) sal(f)ván(e)das(f) gen(g)tes:(g.) (;)
<e>et</e>(f) a{u}(g)dí(h)tam(g) <v>\\textbf{fá}</v>(f)ci(g)et(h) <sp>ae</sp>(g) <pr>vo</pr>(f)cem(g) <pr:0.5>su</pr>(h)am.(g.) (:)
<alt>Above text</alt><nlba><eu><clear>E(h) u(h) o(g) u(f) a(gh) e.</eu></nlba>(g.) (::)
"""

SYNTH_SIGNS_MACROS = """name: Signs Macros Braces Slurs;
def-m1: \\GreNoteMacro;
def-m2: \\GreGlyphMacro;
def-m3: \\GreElemMacro;
nabc-lines: 2;
%%
(c4) A(f[nm1]g[gm2]h[em3]|vi|pe)men.(g[cs:CS]h[cn:pu]|cl) (,)
B(f[ob:0;1cm]g[ob:1{]h[ob:1}]i[ub:0{]h[ub:0}]) (;)
C(f[ocb:0{]g[ocb:0}]h[ocba:1{]g[ocba:1}]) (:)
D(f[oslur:0;1cm,2mm]g[uslur:1{]h[uslur:1}]) (,)
E([[fgh]] [oh:l]g[oh:h+1mm{]h[oh}] [uh:m-2pt]f) (;)
F(f[hl:1]g[ll:0]h[oll:1]i[ull:0]j[oll:0;1cm]k[ull:0{1]l[ull:}]) (:)
G(fr1gr2hr3ir4jr5kr6lr7mr8) (,)
H(f/[1.5]g!/[-0.5]h/0i/!j//k!//l! m) (;)
I(f` g`0 h`? i`0? j^ k^0 l, m,0 n,? a,0? b;1 c;2 d;3 e;4 f;5 g;6 h:?) (::)
"""

SYNTH_CLEFS_CUSTOS = """name: Clefs and Custos;
oriscus-orientation: legacy;
%%
(c3@f4) Pri(h)ma(hi) (z0::c4) se(g)cún(gh)da(g+) (z+)
tér(f)ti(gh)a(h) (z-) quar(g)ta(f[nocustos]) (Z+)
quin(e)ta(f) (Z-) sex(g)ta(h) (cb3) sép(h)ti(g)ma.(f) (::)
"""

SYNTH_ERRORS = """author: No Name Header;
staff-lines: 3;
%%
(c3) A(f[nm9]m) B(g[ob:0{]h) (::)
"""


def _read(path: pathlib.Path) -> bytes:
    return path.read_bytes()


def cases():
    env = {"TEXINPUTS": f"{TEX}:"}
    yield "version", {}, ["--version"], env
    yield "help", {}, ["--help"], env
    yield "licence", {}, ["-L"], env
    yield "missing_operand", {}, [], env
    yield "unknown_out_fmt", {}, ["-F", "bogus", "-s"], env
    yield "unknown_in_fmt", {}, ["-f", "bogus", "-s"], env

    # Upstream .gabc examples & doc fixtures -> default .gtex
    fixtures = [
        ("populus_gtex", GSRC / "examples/PopulusSion.gabc"),
        ("factus_est_gtex", GSRC / "examples/FactusEst.gabc"),
        ("factus_doc_gtex", GSRC / "doc/factus.gabc"),
        ("veni_doc_gtex", GSRC / "doc/veni.gabc"),
        ("omnes_doc_gtex", GSRC / "doc/omnes.gabc"),
        ("pitches2_gtex", GSRC / "doc/pitches2.gabc"),
        ("pitches3_gtex", GSRC / "doc/pitches3.gabc"),
        ("pitches4_gtex", GSRC / "doc/pitches4.gabc"),
        ("pitches5_gtex", GSRC / "doc/pitches5.gabc"),
    ]
    for name, path in fixtures:
        fname = path.name
        yield name, {fname: _read(path)}, [fname], env

    # -F gabc, -F dump, -S stdout, -o output, -p point-and-click, -l messages + -W
    pop = _read(GSRC / "examples/PopulusSion.gabc")
    fac = _read(GSRC / "examples/FactusEst.gabc")
    yield "populus_gabc_out", {"PopulusSion.gabc": pop}, ["-F", "gabc", "-o", "out.gabc", "PopulusSion.gabc"], env
    yield "populus_dump_out", {"PopulusSion.gabc": pop}, ["-F", "dump", "-o", "out.dump", "PopulusSion.gabc"], env
    yield "factus_gabc_out", {"FactusEst.gabc": fac}, ["-F", "gabc", "-S", "FactusEst.gabc"], env
    yield "factus_dump_out", {"FactusEst.gabc": fac}, ["-F", "dump", "-S", "FactusEst.gabc"], env
    yield "point_and_click", {}, ["-p", "-o", "pc.gtex", str(GSRC / "examples/PopulusSion.gabc")], env
    yield "clobber_check", {"PopulusSion.gabc": pop}, ["-F", "gabc", "PopulusSion.gabc"], env
    yield "language_english", {"en.gabc": b"name: English;\nlanguage: English;\n%%\n(c4) Ho(f)ly,(g) ho(h)ly,(g) ho(f)ly,(e) Lord(f) God(g) of(h) hosts.(g.) (::)\n"}, ["-W", "en.gabc"], env
    yield "multiline_header", {"ml.gabc": b"name: Multi;\ncommentary: line one\nline two;;\n%%\n(c4) A(f)men.(g.) (::)\n"}, ["-F", "gabc", "-S", "ml.gabc"], env
    yield "multiline_header_gtex", {"ml.gabc": b"name: Multi;\ncommentary: line one\nline two;;\n%%\n(c4) A(f)men.(g.) (::)\n"}, ["-S", "ml.gabc"], env
    yield "verbose_debug", {"PopulusSion.gabc": pop}, ["-v", "-d", "-o", "out.gtex", "PopulusSion.gabc"], env

    # Synthetic feature-coverage suites
    yield "synth_neumes_gtex", {"neumes.gabc": SYNTH_NEUMES.encode()}, ["-W", "neumes.gabc"], env
    yield "synth_neumes_gabc", {"neumes.gabc": SYNTH_NEUMES.encode()}, ["-F", "gabc", "-S", "neumes.gabc"], env
    yield "synth_neumes_dump", {"neumes.gabc": SYNTH_NEUMES.encode()}, ["-F", "dump", "-S", "neumes.gabc"], env
    yield "synth_styles_gtex", {"styles.gabc": SYNTH_STYLES_TRANS.encode()}, ["-W", "styles.gabc"], env
    yield "synth_styles_gabc", {"styles.gabc": SYNTH_STYLES_TRANS.encode()}, ["-F", "gabc", "-S", "styles.gabc"], env
    yield "synth_signs_gtex", {"signs.gabc": SYNTH_SIGNS_MACROS.encode()}, ["-W", "signs.gabc"], env
    yield "synth_signs_gabc", {"signs.gabc": SYNTH_SIGNS_MACROS.encode()}, ["-F", "gabc", "-S", "signs.gabc"], env
    yield "synth_signs_dump", {"signs.gabc": SYNTH_SIGNS_MACROS.encode()}, ["-F", "dump", "-S", "signs.gabc"], env
    yield "synth_clefs_gtex", {"clefs.gabc": SYNTH_CLEFS_CUSTOS.encode()}, ["-W", "clefs.gabc"], env
    yield "synth_errors_log", {"err.gabc": SYNTH_ERRORS.encode()}, ["-W", "-l", "msg.log", "-o", "err.gtex", "err.gabc"], env
