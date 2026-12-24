#!/opt/homebrew/bin/bash
# Run the unmodified upstream test suite in a build tree and summarise every test's result.
# usage: check.sh TREE   (vendor/build-base = native baseline, vendor/build-check = Blood binaries)
cd "$(dirname "$0")/../.."; T=$PWD/$1; export LC_ALL=C
unset MAKEFLAGS; find "$T" -name '*.trs' -delete
make -C "$T" -k -j${J:-12} check > "$T/check.out" 2>&1
find "$T" -name '*.trs' | sort | while read -r f; do
  printf '%s\t%s\n' "$(sed -n 's/^:test-result: \([A-Z]*\).*/\1/p' "$f" | sort | uniq | paste -sd, -)" "${f#$T/}"
done > "$T/check.tsv"
cut -f1 "$T/check.tsv" | sort | uniq -c; echo "CHECK DONE $1"
