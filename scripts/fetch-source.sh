#!/bin/bash
# Fetch what the build needs into gitignored folders: the TeX Live 2026 source and the Blood toolchain.
set -euo pipefail
cd "$(dirname "$0")/.."
U=https://ftp.math.utah.edu/pub/tex/historic/systems/texlive/2026
F=texlive-20260301-source.tar.xz
mkdir -p vendor/dl vendor/cclog vendor/build-ref
if [ ! -d "vendor/${F%.tar.xz}" ]; then
  (cd vendor/dl; curl -fsSO "$U/$F.sha512"; curl -fSO "$U/$F"; shasum -a 512 -c "$F.sha512")
  tar -xJf "vendor/dl/$F" -C vendor
fi
if [ ! -x .toolchain/bin/blood ]; then
  curl -fsSL -o vendor/dl/install.sh https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
  sh vendor/dl/install.sh --root "$PWD/.toolchain" --version 0.0.22
fi
