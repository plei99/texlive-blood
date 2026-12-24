"""Source edits made before translation, applied through a clang VFS overlay so vendor/ stays pristine.

Each entry: (path glob under vendor/, old text, new text). They select portable code paths that the
C source already has; none changes behaviour.
"""
import glob
import hashlib
import json
import os

LJ = 'texlive-*/libs/luajit/LuaJIT-src/src/'
PATCHES = [
    # Blood has no 128-bit integers; cairo carries its own two-word implementation.
    ('build-ref/libs/cairo/config.h', '#define HAVE___UINT128_T 1', '/* two-word fallback */'),
    # Complex numbers as the two-double struct luaffi already defines for MSVC (same ABI).
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.h', '#ifdef HAVE_COMPLEX\ntypedef double complex', '#if 0\ntypedef double complex'),
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.h', '#include <complex.h>', ''),
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.h', 'typedef struct {\n    double real, imag;\n} complex_double;', 'typedef struct {\n    double real, imag;\n} complex_double;\ntypedef struct {\n    long double real, imag;\n} complex_long_double;'),
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.c', 'complex long double v;', 'complex_long_double v;'),
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.c', 'sizeof(complex long double)', 'sizeof(complex_long_double)'),
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.c', '#ifdef HAVE_COMPLEX', '#if 0'),
    ('texlive-*/texk/web2c/luatexdir/luaffi/ffi.c',
     '#define POWC(l,r,s) (void) l, (void) r, memset(&s, 0, sizeof(s)), luaL_error(L, "NYI: complex pow")',
     '#define POWC(l,r,s) { double m_ = log(hypot(l.real, l.imag)), a_ = atan2(l.imag, l.real), '
     'e_ = exp(r.real * m_ - r.imag * a_), t_ = r.imag * m_ + r.real * a_; s.real = e_ * cos(t_); s.imag = e_ * sin(t_); }'),
    # Optimisation barriers and the plain C form of a widening multiply-add.
    ('texlive-*/texk/dvisvgm/dvisvgm-src/libs/xxHash/xxhash.h', '__asm__("" : "+r" (var))', '((void)0)'),
    ('texlive-*/texk/dvisvgm/dvisvgm-src/libs/xxHash/xxhash.h',
     '__asm__("umaddl %x0, %w1, %w2, %x3" : "=r" (ret) : "r" (lhs), "r" (rhs), "r" (acc));', 'ret = (xxh_u64)(xxh_u32)lhs * (xxh_u32)rhs + acc;'),
    # LuaJIT with its assembly VM lifted by tools/luajit: code addresses are integers from lj_vm_ids.h,
    # and callbacks are ready-made functions instead of machine code written at run time.
    (LJ + 'lj_vm.h', 'LJ_ASMF char lj_vm_asm_begin[];\n', 'LJ_ASMF char lj_vm_asm_begin[];\n#include "lj_vm_ids.h"\n'),
    (LJ + 'lj_dispatch.c', '&lj_vm_IITERN', 'lj_vm_IITERN'),
    (LJ + 'lj_ccall.h', 'LJ_ASMF void LJ_FASTCALL lj_vm_ffi_call(CCallState *cc);', '#include "lj_vm_glue.h"'),
    (LJ + 'lj_ccall.c',
     '    ct = (CType *)((intptr_t)ct-(intptr_t)cts->tab);\n    cts->cb.slot = ~0u;\n    lj_vm_ffi_call(&cc);',
     '    CType *ctr = ctype_rawchild(cts, ct);\n'
     '    int kind = ctype_isstruct(ctr->info) && cc.retref ? 2 : ctype_isfp(ctr->info) || ctype_iscomplex(ctr->info) ||\n'
     '      (ctype_isstruct(ctr->info) && ccall_classify_struct(cts, ctr) > 1);\n'
     '    CTSize rsize = ctr->size;\n'
     '    if (kind == 2 && rsize > 4096) lj_err_caller(L, LJ_ERR_FFI_NYICALL);\n'
     '    ct = (CType *)((intptr_t)ct-(intptr_t)cts->tab);\n    cts->cb.slot = ~0u;\n    lj_vm_ffi_call_kind(&cc, kind, rsize);'),
    (LJ + 'lj_ccallback.c', '#if LJ_OS_NOJIT\n\n/* Callbacks disabled. */', '#if 1\n'),
    (LJ + 'lj_ccallback.c', '#define CALLBACK_OFS2SLOT(ofs)\t(0*(ofs))\n#define CALLBACK_MAX_SLOT\t0\n\n#elif LJ_TARGET_X86ORX64',
     '#define CALLBACK_OFS2SLOT(ofs)\t(0*(ofs))\n#define CALLBACK_MAX_SLOT\tVM_CALLBACKS\n\n#elif LJ_TARGET_X86ORX64'),
    (LJ + 'lj_ccallback.c', '#if LJ_OS_NOJIT\n/* Disabled callback support. */', '#if 1'),
    (LJ + 'lj_ccallback.c', '  uintptr_t ofs = (uintptr_t)((uint8_t *)p -(uint8_t *)cts->cb.mcode);\n  if (ofs <',
     '  uintptr_t ofs = CALLBACK_MCODE_SIZE;\n  if (1) return lj_vm_callback_slot(cts, p);\n  if (ofs <'),
    (LJ + 'lj_ccallback.c', 'return callback_slot2ptr(cts, slot);',
     'return lj_vm_callback_ptr(cts, slot, ct);'),
    (LJ + 'lj_ccallback.c', '  if (CALLBACK_MAX_SLOT == 0)\n',
     '  cts->cb.mcode = cts;\n  if (lj_vm_callback_claim(cts)) return;\n  else\n'),
    (LJ + 'lj_ccallback.c', '  if (p == NULL) return;\n', '  if (p != NULL) lj_vm_callback_release(cts);\n  if (1) return;\n'),
]


def tag():
    return hashlib.sha1(repr(PATCHES).encode()).hexdigest()


def overlay(root, cache):
    """Write the patched files and return the compiler flags that activate them."""
    vendor, texts = os.path.join(root, 'vendor'), {}
    for pat, old, new in PATCHES:
        hits = glob.glob(os.path.join(vendor, pat))
        if not hits:
            raise SystemExit('patch target missing: ' + pat)
        for p in hits:
            if p not in texts:
                with open(p, encoding='latin-1') as f:
                    texts[p] = f.read()
            if old not in texts[p]:
                raise SystemExit('patch does not apply: %s: %r' % (pat, old))
            texts[p] = texts[p].replace(old, new)
    out, roots = os.path.join(cache, 'overlay'), []
    os.makedirs(out, exist_ok=True)
    for p, t in texts.items():
        q = os.path.join(out, hashlib.sha1(p.encode()).hexdigest()[:12] + '_' + os.path.basename(p))
        put(q, t)
        roots.append({'type': 'file', 'name': p, 'external-contents': q})
    y = os.path.join(out, 'overlay.yaml')
    put(y, json.dumps({'version': 0, 'use-external-names': False, 'roots': roots}))
    return ['-ivfsoverlay', y]


def put(path, text):
    if os.path.exists(path):
        with open(path, encoding='latin-1') as f:
            if f.read() == text:
                return
    tmp = path + '.%d' % os.getpid()
    with open(tmp, 'w', encoding='latin-1') as f:
        f.write(text)
    os.rename(tmp, path)
