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

# Replace the assembly VM by its lifted form, and check that natively before anything is translated.
rm -rf vm; mkdir vm; cp "$ROOT"/tools/luajit/{glue.c,ffi.c,decls.c,lj_vm_glue.h} vm/
F=(-I. -Ivm -I"$ROOT/vendor/texlive-20260301-source/libs/luajit/LuaJIT-src/src" -DLUAJIT_ENABLE_LUA52COMPAT -DLUAI_HASHLIMIT=6 -DLUAJIT_DISABLE_JIT -O2)
clang "${F[@]}" -Xclang -disable-llvm-passes -emit-llvm -S vm/decls.c -o vm/decls.ll
python3 "$ROOT/tools/luajit/lift.py" lj_vm_asm.o vm/decls.ll lj_bcdef.h vm/lj_vm_run.ll vm/lj_vm_ids.h
OVERLAY=$(cd "$ROOT/tools/c2b" && python3 -c "import patches, sys; print(' '.join(patches.overlay(sys.argv[1], sys.argv[1] + '/build/c2b')))" "$ROOT")
# lj_vm_ids.h and lj_vm_glue.h are found through -I., so the logged command lines of the first pass still hold.
cp vm/lj_vm_ids.h vm/lj_vm_glue.h .
"$W" clang "${F[@]}" $OVERLAY -c vm/glue.c -o lj_vm_glue.o
"$W" clang "${F[@]}" $OVERLAY -c vm/ffi.c -o lj_vm_ffi.o
"$W" clang -O2 -c vm/lj_vm_run.ll -o lj_vm_run.o
mkdir -p vm/o; S="$ROOT/vendor/texlive-20260301-source/libs/luajit"
for f in "$S"/LuaJIT-src/src/{lj_,lib_,luajit}*.c "$S/lbitlib.c"; do
  clang "${F[@]}" $OVERLAY -w -c "$f" -o "vm/o/$(basename "$f" .c).o" &
done; wait
clang vm/o/*.o lj_vm_glue.o lj_vm_ffi.o lj_vm_run.o -o vm/luajit
vm/luajit -e 'assert(("x"):rep(3) == "xxx" and not pcall(error)) print("lifted VM runs")'
ar d .libs/libtexluajit.a lj_vm_asm.o
ar cr .libs/libtexluajit.a lj_vm_glue.o lj_vm_ffi.o lj_vm_run.o
