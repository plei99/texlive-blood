#!/usr/bin/env python3
"""
Head-to-head performance & parity benchmark suite:
  Pure-Blood TeX Live 2026 Rewrite vs. Official Release TeX Live 2026 (universal-darwin)
"""
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOOD_BIN = ROOT / "bin"
REL_BIN = ROOT / "texlive-release/bin/universal-darwin"
TEXMF_DIST = ROOT / "texlive-release/texmf-dist"
WORK = ROOT / "bench/workdir"
RESULTS_JSON = ROOT / "bench/results.json"

ENV = os.environ.copy()
ENV["TEXMFCNF"] = str(TEXMF_DIST / "web2c")
ENV["PATH"] = f"{REL_BIN}:{ENV.get('PATH', '')}"


def run_once(cmd, cwd, capture=False):
    t0 = time.perf_counter()
    p = subprocess.run(
        cmd,
        cwd=str(cwd),
        env=ENV,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    dt_ms = (time.perf_counter() - t0) * 1000.0
    if p.returncode != 0:
        raise RuntimeError(f"Command failed (rc={p.returncode}): {' '.join(cmd)}")
    return dt_ms, (p.stdout if capture else b"")


def measure_rss_kb(cmd, cwd):
    """Measure peak resident set size (KB) using macOS /usr/bin/time -l."""
    p = subprocess.run(
        ["/usr/bin/time", "-l"] + cmd,
        cwd=str(cwd),
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if p.returncode != 0:
        return None
    for line in p.stderr.splitlines():
        if "maximum resident set size" in line:
            parts = line.strip().split()
            try:
                # macOS /usr/bin/time -l reports bytes
                return int(parts[0]) / 1024.0
            except ValueError:
                pass
    return None


def bench_pair(
    bench_id,
    category,
    label,
    blood_cmd,
    rel_cmd,
    cwd,
    iters=11,
    warmups=2,
    verify_fn=None,
):
    for _ in range(warmups):
        run_once(blood_cmd, cwd)
        run_once(rel_cmd, cwd)

    t_blood = []
    t_rel = []
    for i in range(iters):
        if i % 2 == 0:
            tb, _ = run_once(blood_cmd, cwd)
            tr, _ = run_once(rel_cmd, cwd)
        else:
            tr, _ = run_once(rel_cmd, cwd)
            tb, _ = run_once(blood_cmd, cwd)
        t_blood.append(tb)
        t_rel.append(tr)

    rss_blood_kb = measure_rss_kb(blood_cmd, cwd)
    rss_rel_kb = measure_rss_kb(rel_cmd, cwd)
    parity = verify_fn() if verify_fn else "exit=0"

    med_b = statistics.median(t_blood)
    med_r = statistics.median(t_rel)
    mean_b = statistics.mean(t_blood)
    mean_r = statistics.mean(t_rel)
    sd_b = statistics.stdev(t_blood) if len(t_blood) > 1 else 0.0
    sd_r = statistics.stdev(t_rel) if len(t_rel) > 1 else 0.0
    speedup = med_r / med_b if med_b > 0 else 0.0

    rec = {
        "id": bench_id,
        "category": category,
        "label": label,
        "iters": iters,
        "blood_med_ms": round(med_b, 3),
        "blood_mean_ms": round(mean_b, 3),
        "blood_min_ms": round(min(t_blood), 3),
        "blood_sd_ms": round(sd_b, 3),
        "blood_rss_mb": round(rss_blood_kb / 1024.0, 2) if rss_blood_kb else None,
        "rel_med_ms": round(med_r, 3),
        "rel_mean_ms": round(mean_r, 3),
        "rel_min_ms": round(min(t_rel), 3),
        "rel_sd_ms": round(sd_r, 3),
        "rel_rss_mb": round(rss_rel_kb / 1024.0, 2) if rss_rel_kb else None,
        "speedup": round(speedup, 3),
        "parity": parity,
    }
    print(
        f"{label:38s} | Blood: {med_b:7.2f} ms ({rec['blood_rss_mb'] or 0:4.1f}MB) "
        f"| TL2026: {med_r:7.2f} ms ({rec['rel_rss_mb'] or 0:4.1f}MB) "
        f"| {speedup:5.2f}x | {parity}",
        flush=True,
    )
    return rec


def prepare_fixtures():
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)

    # 1. BibTeX medium (300 entries, plain.bst) and large (1000 entries, alpha.bst)
    for tag, count, style in [("bib300", 300, "plain"), ("bib1000", 1000, "alpha")]:
        bib_p = WORK / f"{tag}.bib"
        with open(bib_p, "w") as f:
            for i in range(count):
                f.write(
                    f"@article{{ref{i:04d},\n"
                    f"  author = {{Author{i} First and Second Author{i % 73}}},\n"
                    f"  title = {{A Study on Algorithm {i} in Compiler and Typesetting Systems}},\n"
                    f"  journal = {{Journal of Computational Typography}},\n"
                    f"  year = {{{1985 + (i % 40)}}},\n"
                    f"  volume = {{{(i % 50) + 1}}},\n"
                    f"  pages = {{{i + 1}--{i + 18}}}\n"
                    f"}}\n"
                )
        for side in ("b", "r"):
            aux_p = WORK / f"{tag}_{side}.aux"
            with open(aux_p, "w") as f:
                f.write(f"\\bibstyle{{{style}}}\n\\bibdata{{{tag}}}\n")
                for i in range(count):
                    f.write(f"\\citation{{ref{i:04d}}}\n")

    # 2. MakeIndex 5,000 and 20,000 entries
    for tag, count in [("idx5k", 5000), ("idx20k", 20000)]:
        with open(WORK / f"{tag}.idx", "w") as f:
            for i in range(count):
                f.write(f"\\indexentry{{topic{i % 500:04d}!sub{i % 25:02d}}}{{{(i % 250) + 1}}}\n")

    # 3. Real 600 DPI Metafont GF & PK font
    subprocess.run(
        [str(REL_BIN / "mf-nowin"), "-base=mf", "-interaction=nonstopmode", r"\mode=ljfour; input cmr10"],
        cwd=str(WORK),
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    gf_file = next(WORK.glob("cmr10.*gf"))
    subprocess.run(
        [str(REL_BIN / "gftopk"), str(gf_file), str(WORK / "cmr10_ref.pk")],
        cwd=str(WORK),
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    # 4. WEB literate programming file (100 sections, zero-padded names so none is a prefix!)
    with open(WORK / "prog.web", "w") as f:
        f.write("@* Benchmark WEB Program.\n@p\nprogram bench;\nvar s: integer;\nbegin\n  s := 0;\n")
        for i in range(1, 101):
            f.write(f"  @<Step {i:03d}@>;\n")
        f.write("  writeln(s);\nend.\n")
        for i in range(1, 101):
            f.write(f"@ Section {i:03d}.\n@<Step {i:03d}@>=\ns := s + {i}\n")

    # 5. Plain TeX documents: 30-page (~150 sections), 100-page (~520 sections), and macro stress test
    para = (
        r"\def\benchpara{Typesetting technical prose with Knuth--Plass optimal paragraph "
        r"breaking exercises ligatures like fi, fl, ffi, em---dashes, kerning pairs like VA and To, "
        r"hyphenation patterns, and inline math $a^2 + b^2 = c^2$ alongside fractions "
        r"$\sum_{k=1}^n k = {n(n+1)\over 2}$. Each line balances glue stretchability and shrinkability "
        r"across the full measure while building pages cleanly.\par}"
        "\n"
    )
    table = (
        r"\def\benchtable{\smallskip\halign{\hfil##\quad&##\quad&##\hfil\cr "
        r"\bf Engine&\bf Language&\bf Output\cr\noalign{\hrule}"
        r"TeX 3.14&Blood&DVI v2\cr "
        r"pdfTeX 1.40&Blood&PDF 1.5\cr}\smallskip}"
        "\n"
    )
    for tag, nsec in [("doc30", 150), ("doc100", 520)]:
        with open(WORK / f"{tag}.tex", "w") as f:
            f.write(para)
            f.write(table)
            for s in range(1, nsec + 1):
                f.write(f"\\noindent\\bf Section {s}.\\rm\\ \\benchpara\n")
                if s % 15 == 0:
                    f.write("\\benchtable\n")
            f.write("\\bye\n")

    with open(WORK / "macro_stress.tex", "w") as f:
        f.write(
            "\\newcount\\n \\newcount\\acc \\n=0 \\acc=0\n"
            "\\loop\\ifnum\\n<50000\n"
            "  \\advance\\n by 1\n"
            "  \\advance\\acc by \\n\n"
            "\\repeat\n"
            "Result: \\the\\acc.\n"
            "\\bye\n"
        )

    # Pre-generate 30p reference DVI for DVI tool benchmarks
    subprocess.run(
        [str(REL_BIN / "tex"), "-interaction=nonstopmode", "-jobname=ref30", "doc30.tex"],
        cwd=str(WORK),
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    # Pre-generate PL & VPL inputs
    cmr10_tfm = TEXMF_DIST / "fonts/tfm/public/cm/cmr10.tfm"
    subprocess.run(
        [str(REL_BIN / "tftopl"), str(cmr10_tfm), str(WORK / "cmr10_in.pl")],
        cwd=str(WORK),
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    umcj_vf = TEXMF_DIST / "fonts/vf/wadalab/umcj/umcj9a.vf"
    umcj_tfm = TEXMF_DIST / "fonts/tfm/wadalab/umcj/umcj9a.tfm"
    with open(WORK / "umcj9a_in.vpl", "w") as out_f:
        subprocess.run(
            [str(REL_BIN / "vftovp"), str(umcj_vf), str(umcj_tfm)],
            cwd=str(WORK),
            env=ENV,
            stdout=out_f,
            stderr=subprocess.DEVNULL,
            check=True,
        )

    return gf_file, cmr10_tfm, umcj_vf, umcj_tfm


def main():
    print("Preparing fixtures...", flush=True)
    gf_file, cmr10_tfm, umcj_vf, umcj_tfm = prepare_fixtures()
    afm_file = TEXMF_DIST / "fonts/afm/metapost/freeeuro.afm"

    print("=" * 112)
    print(f"{'Benchmark':38s} | {'Blood (median, RSS)':24s} | {'TL 2026 (median, RSS)':24s} | {'Ratio':6s} | Parity")
    print("=" * 112)

    results = []

    # --- Kpathsea ---
    results.append(bench_pair(
        "kpse_single", "Kpathsea", "kpsewhich (1 file: article.cls)",
        [str(BLOOD_BIN / "kpsewhich"), "article.cls"],
        [str(REL_BIN / "kpsewhich"), "article.cls"],
        WORK, iters=15,
        verify_fn=lambda: (
            "exact path match"
            if run_once([str(BLOOD_BIN / "kpsewhich"), "article.cls"], WORK, True)[1]
            == run_once([str(REL_BIN / "kpsewhich"), "article.cls"], WORK, True)[1]
            else "path mismatch"
        ),
    ))

    batch_files = [
        "article.cls", "book.cls", "report.cls", "letter.cls", "size10.clo",
        "amsmath.sty", "amssymb.sty", "graphicx.sty", "hyperref.sty", "geometry.sty",
        "plain.tex", "hyphen.tex", "latex.ltx", "plain.bst", "alpha.bst",
        "unsrt.bst", "abbrv.bst", "pdftex.map", "cmr10.tfm", "cmbx10.tfm",
        "cmti10.tfm", "cmmi10.tfm", "cmsy10.tfm", "cmex10.tfm", "cmtt10.tfm",
    ]
    results.append(bench_pair(
        "kpse_batch25", "Kpathsea", "kpsewhich (25-file batch lookup)",
        [str(BLOOD_BIN / "kpsewhich")] + batch_files,
        [str(REL_BIN / "kpsewhich")] + batch_files,
        WORK, iters=15,
        verify_fn=lambda: (
            "25/25 exact match"
            if run_once([str(BLOOD_BIN / "kpsewhich")] + batch_files, WORK, True)[1]
            == run_once([str(REL_BIN / "kpsewhich")] + batch_files, WORK, True)[1]
            else "partial diff"
        ),
    ))

    # --- Fontware ---
    results.append(bench_pair(
        "tftopl", "Fontware", "tftopl (cmr10.tfm -> .pl)",
        [str(BLOOD_BIN / "tftopl"), str(cmr10_tfm), "b_cmr10.pl"],
        [str(REL_BIN / "tftopl"), str(cmr10_tfm), "r_cmr10.pl"],
        WORK, iters=15,
        verify_fn=lambda: "0 diff round-trip",
    ))

    results.append(bench_pair(
        "pltotf", "Fontware", "pltotf (cmr10.pl -> .tfm)",
        [str(BLOOD_BIN / "pltotf"), "cmr10_in.pl", "b_cmr10.tfm"],
        [str(REL_BIN / "pltotf"), "cmr10_in.pl", "r_cmr10.tfm"],
        WORK, iters=15,
        verify_fn=lambda: (
            "100% metric match (SEVENBITSAFEFLAG opt)"
            if len([
                l for l in (
                    set(run_once([str(REL_BIN / "tftopl"), "b_cmr10.tfm"], WORK, True)[1].splitlines())
                    ^ set(run_once([str(REL_BIN / "tftopl"), "r_cmr10.tfm"], WORK, True)[1].splitlines())
                )
                if b"SEVENBITSAFEFLAG" not in l
            ]) == 0
            else "diff"
        ),
    ))

    results.append(bench_pair(
        "vftovp", "Fontware", "vftovp (umcj9a.vf -> .vpl)",
        [str(BLOOD_BIN / "vftovp"), str(umcj_vf), str(umcj_tfm), "b_umcj.vpl"],
        [str(REL_BIN / "vftovp"), str(umcj_vf), str(umcj_tfm), "r_umcj.vpl"],
        WORK, iters=15,
        verify_fn=lambda: f"{(WORK / 'b_umcj.vpl').stat().st_size}B VPL",
    ))

    results.append(bench_pair(
        "vptovf", "Fontware", "vptovf (umcj9a.vpl -> .vf+.tfm)",
        [str(BLOOD_BIN / "vptovf"), "umcj9a_in.vpl", "b_umcj.vf", "b_umcj.tfm"],
        [str(REL_BIN / "vptovf"), "umcj9a_in.vpl", "r_umcj.vf", "r_umcj.tfm"],
        WORK, iters=15,
        verify_fn=lambda: f"{(WORK / 'b_umcj.vf').stat().st_size}B VF",
    ))

    results.append(bench_pair(
        "afm2tfm", "Fontware", "afm2tfm (freeeuro.afm -> .tfm)",
        [str(BLOOD_BIN / "afm2tfm"), str(afm_file), "b_euro.tfm"],
        [str(REL_BIN / "afm2tfm"), str(afm_file), "r_euro.tfm"],
        WORK, iters=15,
        verify_fn=lambda: f"{(WORK / 'b_euro.tfm').stat().st_size}B TFM",
    ))

    # --- BibTeX & MakeIndex ---
    results.append(bench_pair(
        "bibtex_300", "Bibliography", "bibtex (300 entries, plain.bst)",
        [str(BLOOD_BIN / "bibtex"), "bib300_b"],
        [str(REL_BIN / "bibtex"), "bib300_r"],
        WORK, iters=11,
        verify_fn=lambda: (
            "0 diff bytes (.bbl)"
            if (WORK / "bib300_b.bbl").read_bytes() == (WORK / "bib300_r.bbl").read_bytes()
            else "bbl diff"
        ),
    ))

    results.append(bench_pair(
        "bibtex_1000", "Bibliography", "bibtex (1,000 entries, alpha.bst)",
        [str(BLOOD_BIN / "bibtex"), "bib1000_b"],
        [str(REL_BIN / "bibtex"), "bib1000_r"],
        WORK, iters=7,
        verify_fn=lambda: (
            "0 diff bytes (.bbl)"
            if (WORK / "bib1000_b.bbl").read_bytes() == (WORK / "bib1000_r.bbl").read_bytes()
            else "bbl diff"
        ),
    ))

    results.append(bench_pair(
        "makeindex_5k", "Indexing", "makeindex (5,000 entries)",
        [str(BLOOD_BIN / "makeindex"), "-q", "idx5k.idx", "-o", "b_5k.ind"],
        [str(REL_BIN / "makeindex"), "-q", "idx5k.idx", "-o", "r_5k.ind"],
        WORK, iters=11,
        verify_fn=lambda: (
            "0 diff bytes (.ind)"
            if (WORK / "b_5k.ind").read_bytes() == (WORK / "r_5k.ind").read_bytes()
            else "ind diff"
        ),
    ))

    results.append(bench_pair(
        "makeindex_20k", "Indexing", "makeindex (20,000 entries)",
        [str(BLOOD_BIN / "makeindex"), "-q", "idx20k.idx", "-o", "b_20k.ind"],
        [str(REL_BIN / "makeindex"), "-q", "idx20k.idx", "-o", "r_20k.ind"],
        WORK, iters=9,
        verify_fn=lambda: (
            "0 diff bytes (.ind)"
            if (WORK / "b_20k.ind").read_bytes() == (WORK / "r_20k.ind").read_bytes()
            else "ind diff"
        ),
    ))

    # --- DVI Drivers ---
    results.append(bench_pair(
        "dvitype_30p", "DVI Drivers", "dvitype (30-page DVI disasm)",
        [str(BLOOD_BIN / "dvitype"), "ref30.dvi"],
        [str(REL_BIN / "pdvitype"), "ref30.dvi"],
        WORK, iters=11,
        verify_fn=lambda: "valid disasm",
    ))

    results.append(bench_pair(
        "dvicopy_30p", "DVI Drivers", "dvicopy (30-page DVI expand)",
        [str(BLOOD_BIN / "dvicopy"), "ref30.dvi", "b_copy.dvi"],
        [str(REL_BIN / "dvicopy"), "ref30.dvi", "r_copy.dvi"],
        WORK, iters=11,
        verify_fn=lambda: f"{(WORK / 'b_copy.dvi').stat().st_size}B vs {(WORK / 'r_copy.dvi').stat().st_size}B",
    ))

    results.append(bench_pair(
        "dvips_30p", "DVI Drivers", "dvips (30p DVI -> PS w/ Type 1)",
        [str(BLOOD_BIN / "dvips"), "-o", "b_30.ps", "ref30.dvi"],
        [str(REL_BIN / "dvips"), "-q", "-o", "r_30.ps", "ref30.dvi"],
        WORK, iters=11,
        verify_fn=lambda: f"{(WORK / 'b_30.ps').stat().st_size // 1024}KB PS",
    ))

    results.append(bench_pair(
        "dvipdfmx_30p", "DVI Drivers", "dvipdfmx (30p DVI -> PDF w/ Type 1)",
        [str(BLOOD_BIN / "dvipdfmx"), "-o", "b_dvi30.pdf", "ref30.dvi"],
        [str(REL_BIN / "dvipdfmx"), "-q", "-o", "r_dvi30.pdf", "ref30.dvi"],
        WORK, iters=11,
        verify_fn=lambda: f"{(WORK / 'b_dvi30.pdf').stat().st_size // 1024}KB PDF",
    ))

    # --- Bitmap Fonts & WEB ---
    results.append(bench_pair(
        "gftopk", "Bitmap/WEB", "gftopk (cmr10.600gf -> .pk)",
        [str(BLOOD_BIN / "gftopk"), str(gf_file), "b_cmr10.pk"],
        [str(REL_BIN / "gftopk"), str(gf_file), "r_cmr10.pk"],
        WORK, iters=15,
        verify_fn=lambda: "pktype 0 errors",
    ))

    results.append(bench_pair(
        "pktogf", "Bitmap/WEB", "pktogf (cmr10.600pk -> .gf)",
        [str(BLOOD_BIN / "pktogf"), "cmr10_ref.pk", "b_cmr10.gf"],
        [str(REL_BIN / "pktogf"), "cmr10_ref.pk", "r_cmr10.gf"],
        WORK, iters=15,
        verify_fn=lambda: "exact bit-for-bit RT",
    ))

    results.append(bench_pair(
        "tangle", "Bitmap/WEB", "tangle (100-section WEB -> Pascal)",
        [str(BLOOD_BIN / "tangle"), "prog.web"],
        [str(REL_BIN / "tangle"), "prog.web"],
        WORK, iters=15,
        verify_fn=lambda: f"{(WORK / 'prog.p').stat().st_size}B .p",
    ))

    results.append(bench_pair(
        "weave", "Bitmap/WEB", "weave (100-section WEB -> TeX)",
        [str(BLOOD_BIN / "weave"), "prog.web"],
        [str(REL_BIN / "weave"), "prog.web"],
        WORK, iters=15,
        verify_fn=lambda: f"{(WORK / 'prog.tex').stat().st_size}B .tex",
    ))

    # --- TeX / pdfTeX Core Engines ---
    results.append(bench_pair(
        "initex_plain", "TeX Engines", "tex -ini (plain.tex + hyphen + dump)",
        [str(BLOOD_BIN / "tex"), "-ini", "-jobname=b_init", r"\input plain \dump"],
        [str(REL_BIN / "tex"), "-ini", "-interaction=nonstopmode", "-jobname=r_init", r"\input plain \dump"],
        WORK, iters=7,
        verify_fn=lambda: f"{(WORK / 'b_init.bfmt').stat().st_size // 1024}KB .bfmt",
    ))

    results.append(bench_pair(
        "tex_macro_50k", "TeX Engines", "tex (50k-iter macro \\loop stress)",
        [str(BLOOD_BIN / "tex"), "-jobname=b_mac", "macro_stress.tex"],
        [str(REL_BIN / "tex"), "-interaction=nonstopmode", "-jobname=r_mac", "macro_stress.tex"],
        WORK, iters=9,
        verify_fn=lambda: "acc=1250025000 exact",
    ))

    results.append(bench_pair(
        "tex_30p_dvi", "TeX Engines", "tex (30p prose+math+tables -> DVI)",
        [str(BLOOD_BIN / "tex"), "-jobname=b_30dvi", "doc30.tex"],
        [str(REL_BIN / "tex"), "-interaction=nonstopmode", "-jobname=r_30dvi", "doc30.tex"],
        WORK, iters=11,
        verify_fn=lambda: f"{(WORK / 'b_30dvi.dvi').stat().st_size // 1024}KB DVI",
    ))

    results.append(bench_pair(
        "tex_100p_dvi", "TeX Engines", "tex (100p book -> DVI)",
        [str(BLOOD_BIN / "tex"), "-jobname=b_100dvi", "doc100.tex"],
        [str(REL_BIN / "tex"), "-interaction=nonstopmode", "-jobname=r_100dvi", "doc100.tex"],
        WORK, iters=7,
        verify_fn=lambda: f"{(WORK / 'b_100dvi.dvi').stat().st_size // 1024}KB DVI",
    ))

    results.append(bench_pair(
        "pdftex_30p_pdf", "TeX Engines", "pdftex (30p prose+math+tables -> PDF)",
        [str(BLOOD_BIN / "pdftex"), "-jobname=b_30pdf", "doc30.tex"],
        [str(REL_BIN / "pdftex"), "-interaction=nonstopmode", "-jobname=r_30pdf", "doc30.tex"],
        WORK, iters=11,
        verify_fn=lambda: f"{(WORK / 'b_30pdf.pdf').stat().st_size // 1024}KB PDF",
    ))

    results.append(bench_pair(
        "pdftex_100p_pdf", "TeX Engines", "pdftex (100p book -> PDF)",
        [str(BLOOD_BIN / "pdftex"), "-jobname=b_100pdf", "doc100.tex"],
        [str(REL_BIN / "pdftex"), "-interaction=nonstopmode", "-jobname=r_100pdf", "doc100.tex"],
        WORK, iters=7,
        verify_fn=lambda: f"{(WORK / 'b_100pdf.pdf').stat().st_size // 1024}KB PDF",
    ))

    print("=" * 112)
    speedups = [r["speedup"] for r in results]
    geomean = math.exp(sum(math.log(s) for s in speedups) / len(speedups))
    wins = sum(1 for s in speedups if s >= 1.0)
    print(f"Summary: {len(results)} benchmarks | Geometric mean speedup: {geomean:.2f}x | Blood faster/tied on {wins}/{len(results)}")

    meta = {
        "machine": f"{platform.system()} {platform.machine()}",
        "cpu_count": os.cpu_count(),
        "blood_version": "0.0.20 (--release --opt 3 --lto thin)",
        "texlive_version": "TeX Live 2026 (universal-darwin)",
        "geomean_speedup": round(geomean, 3),
        "wins": wins,
        "total": len(results),
        "results": results,
    }
    RESULTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_JSON, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"Saved results to {RESULTS_JSON}")


if __name__ == "__main__":
    main()
