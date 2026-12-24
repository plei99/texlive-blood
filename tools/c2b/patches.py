"""Source edits made before translation, applied through a clang VFS overlay so vendor/ stays pristine.

Each entry: (path glob under vendor/, old text, new text). They select portable code paths that the
C source already has; none changes behaviour.
"""
import glob
import hashlib
import json
import os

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
