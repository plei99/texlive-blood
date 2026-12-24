#!/opt/homebrew/bin/bash
# Differential test of the translator: each C file must behave the same through clang and through Blood.
cd "$(dirname "$0")/../.."; export PATH="$PWD/.toolchain/bin:$PATH"; mkdir -p build/t; fail=0
for f in ${@:-tools/c2b/tests/*.c*}; do n=$(basename "$f"); n=t_${n%.*}; cc=clang; [[ $f == *.cpp ]] && cc="clang++ -std=c++17"
  $cc -w -O1 "$f" -o "build/t/$n.ref" || exit 1
  python3 tools/c2b/link.py file "$n" "$f" || { fail=1; continue; }
  python3 tools/build.py --app "$n" "$PWD/build/t/$n" > "build/t/$n.build" 2>&1 || { head -${LINES_MAX:-60} "build/t/$n.build"; echo "FAIL $n (build)"; fail=1; continue; }
  timeout 20 "build/t/$n.ref" > "build/t/$n.want" 2>&1; echo "exit $?" >> "build/t/$n.want"
  timeout 20 "build/t/$n" > "build/t/$n.got" 2>&1; echo "exit $?" >> "build/t/$n.got"
  if cmp -s "build/t/$n.want" "build/t/$n.got"; then echo "ok $n"; else echo "FAIL $n"; diff "build/t/$n.want" "build/t/$n.got" | head -20; fail=1; fi
  [ -n "$KEEP" ] || rm -rf "apps/$n" "build/c2b/$n.iface"
done; exit $fail
