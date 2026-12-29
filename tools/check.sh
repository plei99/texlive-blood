#!/opt/homebrew/bin/bash
# Swap the hand-written programs (tools/make.py) into a clone of the native build tree and run upstream's own tests.
# Programs that BIN does not have stay native, and are not tested here.
# usage: check.sh [make-dir...]   e.g. check.sh texk/web2c ; the whole tree when no dir is given
# A binary that `make` relinks during the run would test the native program, so that is an error.
cd "$(dirname "$0")/.."; T=$PWD/vendor/build-check; export LC_ALL=C BIN=${BIN:-texlive-release/bin/new}
rm -rf "$T"; cp -Rc vendor/build-ref "$T"
install() { python3 - "$T" "$1" <<'P'
import filecmp, json, os, shutil, sys
sys.path.insert(0, 'tools/parity')
from run import RENAMED
tree, mode = sys.argv[1:]
progs = json.load(open('tools/programs.json')); n = bad = 0
for name, rel in progs.items():
    src, dst, ref = os.path.join(os.environ['BIN'], RENAMED.get(name, name)), os.path.join(tree, rel), os.path.join('vendor/build-ref', rel)
    if not os.path.exists(src):
        continue
    if mode == 'install':
        os.remove(dst); shutil.copy2(src, dst)
        st = os.stat(ref); os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns)); n += 1
    elif not filecmp.cmp(src, dst, shallow=False):
        print('REPLACED BY MAKE:', name); bad = 1
if mode == 'install': print(n, 'Blood binaries installed')
sys.exit(bad)
P
}
install install
for d in ${@:-.}; do make -C "$T/$d" -k -j${J:-12} check > "$T/$d/check.out" 2>&1 </dev/null; done
install verify || echo "RESULTS BELOW ARE NOT VALID"
find "$T" -name '*.trs' | sort | while read -r f; do
  printf '%s\t%s\n' "$(sed -n 's/^:test-result: \([A-Z]*\).*/\1/p' "$f" | sort | uniq | paste -sd, -)" "${f#$T/}"
done > "$T/check.tsv"
cut -f1 "$T/check.tsv" | sort | uniq -c
echo "differences from the native baseline:"
for d in ${@:-.}; do diff <(cut -f1,2 vendor/build-base/check.tsv | grep "${d#.}" | sort -k2) <(grep "${d#.}" "$T/check.tsv" | sort -k2); done
echo "CHECK DONE"
