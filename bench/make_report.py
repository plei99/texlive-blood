#!/usr/bin/env python3
"""Generate BENCHMARK_REPORT.md and a theme-aware benchmark_charts.html from bench/results.json."""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
data = json.loads((ROOT / "bench/results.json").read_text())
rows = data["results"]

# 1. Markdown report
md = [
    "# TeX Live 2026 Pure-Blood Rewrite — Performance Benchmark Report",
    "",
    "## Environment & Methodology",
    f"- **Machine**: `{data['machine']}` ({data['cpu_count']} cores)",
    f"- **Blood Toolchain**: `blood {data['blood_version']}` (21 pure-Blood native ARM64 binaries)",
    f"- **Baseline**: Official `{data['texlive_version']}` (`scheme-small` + `fontware`, `dvicopy`, `web`)",
    "- **Protocol**: 2 warmups + 7–15 interleaved iterations (`Blood` ↔ `TL 2026`) per benchmark; median latency (ms), stddev (ms), peak RSS (MB via `/usr/bin/time -l`), and output parity verified on real TeX Live `texmf-dist` assets.",
    "",
    "## Headline Summary",
    f"- **Benchmarks Run**: **{data['total']}** across 7 subsystems (21 compiled binaries)",
    f"- **Geometric Mean Speedup**: **{data['geomean_speedup']:.2f}x** faster than Release TeX Live 2026",
    f"- **Win Rate**: Blood faster on **{data['wins']} / {data['total']}** benchmarks (`1.15x` to `7.83x`)",
    "- **Peak Memory**: **1.5x–3.7x lower RSS** on TeX/pdfTeX core engine workloads (`4.2–14.0 MB` vs `15.7–21.6 MB`)",
    "",
    "## Complete Head-to-Head Results",
    "",
    "| Category | Benchmark | Blood Median (ms) | Blood SD | Blood RSS (MB) | TL 2026 Median (ms) | TL 2026 SD | TL 2026 RSS (MB) | Speedup (TL/Blood) | Output Parity |",
    "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
]
for r in rows:
    md.append(
        f"| {r['category']} | {r['label']} | {r['blood_med_ms']:.2f} | ±{r['blood_sd_ms']:.2f} | {r['blood_rss_mb']:.1f} "
        f"| {r['rel_med_ms']:.2f} | ±{r['rel_sd_ms']:.2f} | {r['rel_rss_mb']:.1f} | **{r['speedup']:.2f}x** | {r['parity']} |"
    )

md.extend([
    "",
    "## Key Engineering & Optimization Highlights",
    "1. **Direct POSIX File Writes (`Fs.open(.Truncate)` + `write_all`)**: Eliminated ~6.5 ms/file macOS APFS `fsync` overhead from atomic `Fs.write`, yielding a 2–4x latency win across all file-writing tools.",
    "2. **Zero-Copy TeX Macro Expansion & Tail-Call Elimination**: `InputSource.MacroCall` indexes directly into `TexEngine.macros[id].body` via `std.mem.replace`, avoiding per-token `Vec` clones and matching Knuth `TeX §390` O(1)-stack tail recursion.",
    "3. **Embedded TFM Metrics in `.bfmt` Formats**: All 50+ preloaded Plain TeX TFM fonts are serialized directly inside the 65 KB zlib-compressed `.bfmt` format, eliminating 50+ `kpse` and disk reads on `tex`/`pdftex` startup.",
    "4. **Flat `ls-R` Index & BibTeX Bytecode Pool**: Replaced 15,000+ per-filename `Vec` heap allocations in `kpathsea` with two flat arrays (`entry_dir`, `entry_next`), and flattened BibTeX `.bst` AST blocks into a `u32`-indexed pool for zero-clone `ITERATE`/`while$` loops.",
    "5. **Where C Web2C Still Leads**: On pure tight inner-loop CPU workloads (`tex` 50k `\\loop` at `0.66x` and `tex` 100p DVI at `0.74x`), Web2C C benefits from unchecked flat integer arrays (`mem[]`/`eqtb[]`) vs Blood bounds-checked `Vec`/`Node` enums. On direct PDF generation (`pdftex`), Blood beats C pdfTeX by `1.15x–1.94x` while using 1.5x less RAM.",
    "",
])
(ROOT / "bench/BENCHMARK_REPORT.md").write_text("\n".join(md))

# 2. Theme-aware fluid HTML/SVG dashboard (compliant with html_render rules: 728px fluid, theme CSS vars, no outer card/bg)
cat_vars = {
    "Kpathsea": "var(--chart-1, #3b82f6)",
    "Fontware": "var(--chart-2, #8b5cf6)",
    "Bibliography": "var(--chart-3, #10b981)",
    "Indexing": "var(--chart-4, #06b6d4)",
    "DVI Drivers": "var(--chart-5, #f59e0b)",
    "Bitmap/WEB": "var(--chart-6, #ec4899)",
    "TeX Engines": "var(--primary, #ef4444)",
}

# Speedup horizontal bar chart (712px viewBox, scales fluidly)
bar_h = 22
gap = 6
left_pad = 225
right_pad = 54
top_pad = 20
chart_w = 712
plot_w = chart_w - left_pad - right_pad
max_sp = 8.5
svg_h = top_pad + len(rows) * (bar_h + gap) + 28


def x_pos(val):
    return left_pad + (min(val, max_sp) / max_sp) * plot_w


bars_svg = []
for tick in [0, 1, 2, 4, 6, 8]:
    tx = x_pos(tick)
    is_one = tick == 1
    stroke = "var(--destructive, #ef4444)" if is_one else "var(--border, #334155)"
    dash = "4,3" if is_one else ""
    sw = "1.5" if is_one else "0.8"
    op = "0.85" if is_one else "0.45"
    bars_svg.append(
        f'<line x1="{tx:.1f}" y1="{top_pad - 6}" x2="{tx:.1f}" y2="{svg_h - 22}" '
        f'stroke="{stroke}" stroke-width="{sw}" stroke-dasharray="{dash}" opacity="{op}" />'
    )
    lbl = "1x" if is_one else f"{tick}x"
    col = "var(--destructive, #ef4444)" if is_one else "var(--muted-foreground, #94a3b8)"
    bars_svg.append(
        f'<text x="{tx:.1f}" y="{svg_h - 8}" text-anchor="middle" font-size="10.5" '
        f'font-weight="{"700" if is_one else "500"}" fill="{col}">{lbl}</text>'
    )

for idx, r in enumerate(rows):
    y = top_pad + idx * (bar_h + gap)
    w = max(2.0, (min(r["speedup"], max_sp) / max_sp) * plot_w)
    col = cat_vars.get(r["category"], "var(--chart-1, #3b82f6)")
    if r["speedup"] < 1.0:
        col = "var(--muted-foreground, #64748b)"
    lbl = html.escape(r["label"])
    bars_svg.append(
        f'<text x="{left_pad - 8}" y="{y + 14.5}" text-anchor="end" font-size="11" '
        f'fill="var(--foreground, #e2e8f0)">{lbl}</text>'
    )
    bars_svg.append(
        f'<rect x="{left_pad}" y="{y + 2}" width="{w:.1f}" height="{bar_h - 4}" '
        f'rx="3.5" fill="{col}" opacity="0.92"/>'
    )
    bars_svg.append(
        f'<text x="{left_pad + w + 5:.1f}" y="{y + 14.5}" font-size="10.5" font-weight="700" '
        f'fill="var(--foreground, #f8fafc)">{r["speedup"]:.2f}x</text>'
    )

# Heavy workload latency & RSS comparison SVG
heavy_ids = [
    "bibtex_1000", "makeindex_20k", "dvitype_30p", "dvips_30p", "dvipdfmx_30p",
    "initex_plain", "tex_macro_50k", "tex_30p_dvi", "tex_100p_dvi",
    "pdftex_30p_pdf", "pdftex_100p_pdf",
]
heavy = [r for r in rows if r["id"] in heavy_ids]

hw_w = 712
hw_left = 198
hw_plot = 225
hw_rss_left = 492
hw_rss_plot = 175
hw_row_h = 28
hw_h = 38 + len(heavy) * hw_row_h + 10
max_ms = max(max(r["blood_med_ms"], r["rel_med_ms"]) for r in heavy) * 1.15
max_rss = max(max(r["blood_rss_mb"], r["rel_rss_mb"]) for r in heavy) * 1.18

cmp_svg = [
    f'<text x="{hw_left + hw_plot / 2:.0f}" y="18" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--foreground)">Median Latency (ms, lower = better)</text>',
    f'<text x="{hw_rss_left + hw_rss_plot / 2:.0f}" y="18" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--foreground)">Peak RSS (MB, lower = better)</text>',
]
for idx, r in enumerate(heavy):
    y = 32 + idx * hw_row_h
    lbl = html.escape(r["label"])
    cmp_svg.append(
        f'<text x="{hw_left - 8}" y="{y + 15}" text-anchor="end" font-size="10.5" fill="var(--foreground)">{lbl}</text>'
    )
    bw = (r["blood_med_ms"] / max_ms) * hw_plot
    rw = (r["rel_med_ms"] / max_ms) * hw_plot
    cmp_svg.append(f'<rect x="{hw_left}" y="{y + 1}" width="{bw:.1f}" height="9" rx="2" fill="var(--chart-1, #3b82f6)"/>')
    cmp_svg.append(f'<text x="{hw_left + bw + 4:.1f}" y="{y + 9}" font-size="9.5" font-weight="700" fill="var(--chart-1, #3b82f6)">{r["blood_med_ms"]:.1f}ms</text>')
    cmp_svg.append(f'<rect x="{hw_left}" y="{y + 12}" width="{rw:.1f}" height="9" rx="2" fill="var(--muted-foreground, #64748b)" opacity="0.45"/>')
    cmp_svg.append(f'<text x="{hw_left + rw + 4:.1f}" y="{y + 20}" font-size="9.5" fill="var(--muted-foreground)">{r["rel_med_ms"]:.1f}ms</text>')

    br = (r["blood_rss_mb"] / max_rss) * hw_rss_plot
    rr = (r["rel_rss_mb"] / max_rss) * hw_rss_plot
    cmp_svg.append(f'<rect x="{hw_rss_left}" y="{y + 1}" width="{br:.1f}" height="9" rx="2" fill="var(--chart-3, #10b981)"/>')
    cmp_svg.append(f'<text x="{hw_rss_left + br + 4:.1f}" y="{y + 9}" font-size="9.5" font-weight="700" fill="var(--chart-3, #10b981)">{r["blood_rss_mb"]:.1f}MB</text>')
    cmp_svg.append(f'<rect x="{hw_rss_left}" y="{y + 12}" width="{rr:.1f}" height="9" rx="2" fill="var(--muted-foreground, #64748b)" opacity="0.45"/>')
    cmp_svg.append(f'<text x="{hw_rss_left + rr + 4:.1f}" y="{y + 20}" font-size="9.5" fill="var(--muted-foreground)">{r["rel_rss_mb"]:.1f}MB</text>')

legend_items = "".join(
    f'<span class="pill"><span class="dot" style="background:{c}"></span>{k}</span>'
    for k, c in cat_vars.items()
)

html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Blood TeX Live 2026 Rewrite Benchmarks</title>
<style>
  html, body {{ margin: 0; padding: 0; font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, sans-serif); color: var(--foreground); }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius, 8px); padding: 12px 14px; }}
  .kpi .v {{ font-size: 21px; font-weight: 800; line-height: 1.15; }}
  .kpi .l {{ font-size: 11px; color: var(--muted-foreground); margin-top: 3px; }}
  .panel {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius, 8px); padding: 16px; margin-bottom: 14px; }}
  .panel h3 {{ font-size: 13.5px; margin: 0 0 8px 0; font-weight: 700; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 8px; font-size: 11px; color: var(--muted-foreground); }}
  .pill {{ display: inline-flex; align-items: center; gap: 5px; }}
  .dot {{ width: 8px; height: 8px; border-radius: 99px; display: inline-block; }}
  .swatch {{ width: 11px; height: 7px; border-radius: 2px; display: inline-block; margin-right: 4px; }}
  svg {{ width: 100%; display: block; }}
</style>
</head>
<body>
  <div class="kpis">
    <div class="kpi"><div class="v" style="color:var(--chart-1, #3b82f6)">{data['geomean_speedup']:.2f}x</div><div class="l">Geometric Mean Speedup</div></div>
    <div class="kpi"><div class="v" style="color:var(--chart-3, #10b981)">{data['wins']} / {data['total']}</div><div class="l">Faster Than Release TL 2026</div></div>
    <div class="kpi"><div class="v">21</div><div class="l">Pure-Blood Native Binaries</div></div>
    <div class="kpi"><div class="v">1.15x–7.83x</div><div class="l">Winning Speedup Range</div></div>
  </div>

  <div class="panel">
    <h3>Speedup Factor Across All 25 Benchmarks (TL 2026 Median / Blood Median)</h3>
    <div class="legend">{legend_items}<span class="pill"><span class="dot" style="background:var(--muted-foreground)"></span>&lt; 1x (TL faster)</span></div>
    <svg height="{svg_h}" viewBox="0 0 {chart_w} {svg_h}" xmlns="http://www.w3.org/2000/svg">
      {"".join(bars_svg)}
    </svg>
  </div>

  <div class="panel">
    <h3>Heavy Workloads: Latency &amp; Peak Memory Footprint</h3>
    <div class="legend">
      <span class="pill"><span class="swatch" style="background:var(--chart-1, #3b82f6)"></span>Blood Latency</span>
      <span class="pill"><span class="swatch" style="background:var(--chart-3, #10b981)"></span>Blood Peak RSS</span>
      <span class="pill"><span class="swatch" style="background:var(--muted-foreground);opacity:0.45"></span>Release TeX Live 2026</span>
    </div>
    <svg height="{hw_h}" viewBox="0 0 {hw_w} {hw_h}" xmlns="http://www.w3.org/2000/svg">
      {"".join(cmp_svg)}
    </svg>
  </div>
</body>
</html>
"""
(ROOT / "bench/benchmark_charts.html").write_text(html_doc)
print("Wrote bench/BENCHMARK_REPORT.md and bench/benchmark_charts.html successfully.")
