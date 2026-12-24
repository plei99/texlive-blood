#!/opt/homebrew/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BLOOD="${BLOOD_BIN:-$ROOT/tools/blood-bin/blood}"
OPT_FLAGS=(--release --opt 3 --lto thin)

if [ ! -x "$BLOOD" ]; then
  echo "error: blood compiler not found at $BLOOD (set BLOOD_BIN or install into tools/blood-bin/blood)" >&2
  exit 1
fi

mkdir -p "$ROOT/bin" "$ROOT/formats"
cd "$ROOT"

APPS=(
  kpsewhich
  tftopl pltotf vftovp vptovf afm2tfm
  dvitype dvicopy dvips dvipdfmx
  bibtex makeindex
  gftopk pktogf tangle weave
  tex etex pdftex latex pdflatex
)

echo "Building ${#APPS[@]} pure-Blood TeX Live binaries (${OPT_FLAGS[*]})..."
for app in "${APPS[@]}"; do
  "$BLOOD" build "${OPT_FLAGS[@]}" "apps/$app/main.blood" -o "$ROOT/bin/$app"
done

if [ -d "$ROOT/texlive-release/texmf-dist/web2c" ]; then
  echo "Regenerating preloaded Plain TeX formats..."
  (
    cd "$ROOT/formats"
    TEXMFCNF="$ROOT/texlive-release/texmf-dist/web2c" \
      "$ROOT/bin/pdftex" -ini -jobname=plain '\input plain \dump'
    cp plain.bfmt etex.bfmt
    cp plain.bfmt pdftex.bfmt
  )
fi

echo "Done! Binaries in $ROOT/bin/"
