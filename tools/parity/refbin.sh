#!/bin/bash
# Installs natively built programs that the official release here lacks into texlive-release/bin/ref, to compare with.
R=$(cd "$(dirname "$0")/../.." && pwd); O=$R/texlive-release/bin/ref; mkdir -p "$O"
for p in $(python3 -c "import json,sys; print(*json.load(open(sys.argv[1])))" "$R/tools/programs.json"); do
  [ -e "$R/texlive-release/bin/universal-darwin/$p" ] || [ -e "$O/$p" ] && continue
  f=$(find "$R/vendor/build-ref" -name "$p" -type f -perm +111 | grep -v '\.libs/\|\.dSYM' | head -1)
  l=$(find "$R/vendor/build-ref" -path "*/.libs/$p" -type f -perm +111 | head -1)
  f=${l:-$f}
  if [ -z "$f" ]; then echo "missing $p"; continue; fi
  if file -b "$f" | grep -q Mach-O; then cp "$f" "$O/$p" && strip "$O/$p" 2>/dev/null; else echo "not a program: $p ($f)"; fi
done
# built with xdvik, which the native build leaves out
[ -e "$O/xsqueeze" ] || clang -O2 -w "$R/vendor/texlive-20260301-source/texk/xdvik/squeeze/squeeze.c" -o "$O/xsqueeze"
ls "$O" | wc -l
