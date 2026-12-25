#!/opt/homebrew/bin/bash
# Build upstream TeX Live natively. It is what the programs are compared with that the release lacks, and what runs upstream's tests.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$ROOT/vendor/texlive-20260301-source"
cd "$ROOT/vendor/build-ref"
export CC="/usr/bin/clang" CXX="/usr/bin/clang++ -std=gnu++17" OBJCXX="/usr/bin/clang++ -std=gnu++17"
export CFLAGS="-O2 -g" CXXFLAGS="-O2 -g"
"$SRC/configure" -C --without-x --disable-shared --enable-silent-rules --disable-dependency-tracking \
  --prefix="$ROOT/vendor/inst-ref" 2>&1 | tee configure.out | tail -5
make -k -j18 2>&1 | tee make.out | grep -E 'Error|error:|\*\*\*' || true
echo "BUILD DONE"
