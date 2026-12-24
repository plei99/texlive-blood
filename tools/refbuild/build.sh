#!/opt/homebrew/bin/bash
# Build upstream TeX Live natively. Used only as the reference: generated C, compile lines, baseline tests.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$ROOT/vendor/texlive-20260301-source"
export CCLOG_FILE="$ROOT/vendor/cclog/log.tsv"
: > "$CCLOG_FILE"
cd "$ROOT/vendor/build-ref"
W="$ROOT/tools/refbuild/cclog"
export CC="$W /usr/bin/clang" CXX="$W /usr/bin/clang++ -std=gnu++17" OBJCXX="$W /usr/bin/clang++ -std=gnu++17"
export CFLAGS="-O2 -g" CXXFLAGS="-O2 -g"
"$SRC/configure" -C --without-x --disable-shared --enable-silent-rules --disable-dependency-tracking \
  --prefix="$ROOT/vendor/inst-ref" 2>&1 | tee configure.out | tail -5
make -k -j18 2>&1 | tee make.out | grep -E 'Error|error:|\*\*\*' || true
echo "BUILD DONE"
