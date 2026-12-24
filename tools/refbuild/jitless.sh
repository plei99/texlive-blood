#!/opt/homebrew/bin/bash
# A second native build of LuaJIT without the JIT compiler. Its VM assembly, generated headers and C
# sources are what tools/c2b translates: Blood programs cannot emit machine code at run time.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
B="$ROOT/vendor/build-jitless/libs/luajit"
rm -rf "$ROOT/vendor/build-jitless"; mkdir -p "$B"
export CCLOG_FILE="$ROOT/vendor/cclog/jitless.tsv"; : > "$CCLOG_FILE"
W="$ROOT/tools/refbuild/cclog"
cd "$B"
CPPFLAGS="-DLUAJIT_DISABLE_JIT" CC="$W /usr/bin/clang" CXX="$W /usr/bin/clang++" CFLAGS="-O2 -g" \
  "$ROOT/vendor/texlive-20260301-source/libs/luajit/configure" --disable-shared --enable-native-texlive-build \
  --disable-dependency-tracking > configure.out
make -j12 > make.out 2>&1
grep -c . "$CCLOG_FILE"
