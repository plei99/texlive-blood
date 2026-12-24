"""Whole-package linking: which C files make a program or library, where each global lives, and the
Blood packages that come out.

usage: link.py lib NAME ARCHIVE | app NAME PROGRAM [--main FN] | runtime
Paths are relative to vendor/build-ref. Everything is replayed from the compile log written by
tools/refbuild/cclog.
"""
import concurrent.futures as cf
import hashlib
import itertools
import json
import os
import pickle
import re
import struct
import subprocess
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import front  # noqa: E402
import irfront  # noqa: E402
import patches  # noqa: E402
from emit import BOOL, DOUBLE, Fn, INT, KEYWORDS, PTR, ULONG, Unstructured, X, bt, conv, decode_string, lit, strip, walk  # noqa: E402
from front import Err, VOID  # noqa: E402
from irfn import Clash, IrFn, TooDeep, edge_type  # noqa: E402

front.Unit.ir = False
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
REF = os.path.join(ROOT, 'vendor', 'build-ref')
CACHE = os.path.join(ROOT, 'build', 'c2b')
SEG = 0x300000000000
APP_SLOT = 0xF0
sys.setrecursionlimit(20000)


# ---- compile log ----------------------------------------------------------------------------------
class Log:
    def __init__(self):
        self.objs = {}      # absolute object path -> (cwd, args, source)
        self.links = {}     # absolute program path -> (cwd, args)
        for log in ('log.tsv', 'jitless.tsv'):
            with open(os.path.join(ROOT, 'vendor', 'cclog', log), errors='surrogateescape') as f:
                lines = f.readlines()
            for ln in lines:
                if 'conftest' in ln or ln.count('\t') < 2:
                    continue
                cwd, cc, *args = ln.rstrip('\n').split('\t')
                out = args[args.index('-o') + 1] if '-o' in args else None
                srcs = [a for a in args if re.search(r'\.(c|cc|cpp|cxx|C|mm|m|ll)$', a) and not a.startswith('-')]
                if '-c' in args and srcs:
                    src = srcs[-1]
                    if out is None:
                        out = os.path.splitext(os.path.basename(src))[0] + '.o'
                    keep, skip = [], False
                    for i, a in enumerate(args):
                        if skip:
                            skip = False
                        elif a in ('-o', '-MT', '-MF', '-MQ'):
                            skip = True
                        elif a in ('-c', '-g', '-MD', '-MP', '-MMD') or a == src or re.match(r'-O|-g|-W|-pipe|-f(PIC|no-common)', a):
                            pass
                        else:
                            keep.append(a)
                    self.objs[os.path.normpath(os.path.join(cwd, out))] = (cwd, keep, src)
                elif out and not out.endswith('.o'):
                    self.links[os.path.normpath(os.path.join(cwd, out))] = (cwd, args)
        self.by_base = {}
        for o in self.objs:
            self.by_base.setdefault(os.path.basename(o), []).append(o)

    def archive(self, path, exclude=()):
        """Compile records of an archive's members, matched by name and closest directory."""
        names = subprocess.run(['ar', 't', path], stdout=subprocess.PIPE, check=True).stdout.decode().split()
        out = []
        for m in dict.fromkeys(names):
            if not m.endswith(('.o', '.ao')) or m in exclude:
                continue
            c = self.by_base.get(m, [])
            if not c:
                raise Err('no compile record for %s in %s' % (m, path))
            d = os.path.dirname(os.path.abspath(path)).replace('/.libs', '')
            c = sorted(c, key=lambda o: (-len(os.path.commonpath([o, d])), len(o)))
            out += c[:names.count(m)]          # members from different directories may share a name
        return out

    def program(self, path):
        cwd, args = self.links[path]
        objs, libs = [], []
        for a in args:
            p = os.path.normpath(os.path.join(cwd, a))
            if a.endswith('.o'):
                objs.append(p)
            elif a.endswith('.a'):
                libs.append(p)
            elif a.endswith('.c'):
                objs.append(p[:-2] + '.o')
                self.objs.setdefault(p[:-2] + '.o', (cwd, [x for x in args if re.match(r'-[DI]', x)], a))
        return objs, libs


def nm(objs):
    """Global symbols of object files: {object: (defined, wanted)}."""
    out = {o: (set(), set()) for o in objs}
    if objs:
        cur = objs[0]
        txt = subprocess.run(['nm', '-g'] + objs, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode()
        for ln in txt.splitlines():
            if ln.endswith(':') and ln[:-1] in out:
                cur = ln[:-1]
                continue
            f = ln.split()
            if len(f) >= 2:
                out[cur][1 if f[-2] == 'U' else 0].add(f[-1])
    return out


def pull(objs, members):
    """The archive members a linker would add to `objs`."""
    have, table = nm(objs), nm(members)
    defined = set().union(*(d for d, _ in have.values()), set())
    wanted = set().union(*(w for _, w in have.values()), set())
    out, more = [], True
    while more:
        more = False
        for m in members:
            d, w = table[m]
            if m not in out and d & (wanted - defined):
                out.append(m)
                defined |= d
                wanted |= w
                more = True
    return out


# Sources that throw, catch or hold objects whose destructors must run when a callee throws. Everything
# else is C++ that never sees an exception and is lowered without landing pads.
THROWS = ('libs/teckit/', 'texk/dvisvgm/', 'texk/lcdf-typetools/', 'texk/xdvipsk/', 'tests/throw')
# graphite2 offers its byte-code interpreter with computed gotos or with calls; Blood has only the latter.
SWAP = {'direct_machine.cpp': 'call_machine.cpp'}


# C sources that pass structs by value to foreign functions, which only the IR route lowers.
C_AS_IR = ('xetexdir/XeTeX_mac.c', 'xetexdir/XeTeX_ext.c', 'vm/ffi.c')


def is_ast(src):
    return src.endswith('.c') and not src.endswith(C_AS_IR)


def load_unit(job):
    cwd, args, src = job
    src = os.path.join(os.path.dirname(src), SWAP.get(os.path.basename(src), os.path.basename(src)))
    with open(os.path.join(cwd, src), 'rb') as f:
        body = hashlib.sha1(f.read()).hexdigest()
    key = hashlib.sha1(json.dumps([cwd, args, src, body, front_tag(src)]).encode()).hexdigest()
    p = os.path.join(CACHE, 'units', key)
    if os.path.exists(p):
        with open(p, 'rb') as f:
            return pickle.load(f)
    here = '-fmacro-prefix-map=%s/vendor/=' % ROOT        # __FILE__ must not depend on the checkout
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if is_ast(src):
        u = front.parse_unit(cwd, args + [here] + patches.overlay(ROOT, CACHE), src)
    else:
        flags = [] if any(t in os.path.join(cwd, src) for t in THROWS) else ['-fno-exceptions']
        u = irfront.parse_ir_unit(cwd, args + [here] + flags, src, p + '.ll', patches.overlay(ROOT, CACHE))
        os.remove(p + '.ll')
    with open(p + '.tmp%d' % os.getpid(), 'wb') as f:
        pickle.dump(u, f, protocol=4)
    os.rename(p + '.tmp%d' % os.getpid(), p)
    return u


_tag = {}


def front_tag(src):
    m = front if is_ast(src) else irfront
    if m not in _tag:
        with open(m.__file__, 'rb') as f:
            _tag[m] = hashlib.sha1(f.read()).hexdigest() + patches.tag()
    return _tag[m]


def pretty_names(names):
    """Readable identifiers for mangled C++ names."""
    out = {}
    for n in names:                        # `switch.table._ZN...`, `foo.str.12`, `_ZL3fooPc.cold.1`
        m = re.match(r'([a-zA-Z.]+\.)(_Z\w+)', n)
        if m:
            out[n] = m.group(1) + pretty_names([m.group(2)])[m.group(2)]
    names = [n for n in names if n.startswith(('_Z', '__Z'))]
    if names:
        txt = subprocess.run(['c++filt', '-n'], input='\n'.join(names).encode(), stdout=subprocess.PIPE, check=True).stdout.decode()
        for n, d in zip(names, txt.split('\n')):
            kind = re.match(r'(vtable|typeinfo name|typeinfo|VTT|guard variable|construction vtable|virtual thunk|non-virtual thunk) (for|to) ', d)
            d = d[kind.end():] if kind else d
            d = d.replace('(anonymous namespace)', '').replace('operator()', 'operator_call').replace('operator->', 'operator_arrow')
            d = re.sub(r'operator([^\w\s]+)(?=[(<\s]|$)', lambda m: 'operator_' + '_'.join(OPS.get(c, 'x') for c in m.group(1)), d)
            d = d.split('::', 1)[1] if d.startswith('std::__1') else d
            depth, s = 0, ''
            for c in d:
                depth += (c in '(<[{') - (c in ')>]}')
                if depth == 0 and c not in ')>]}':
                    s += c
            s = re.sub(r'\b(const|&&?|\*)\s*$', '', s).strip()
            if ' ' in s and 'operator' not in s:
                s = s.split(' ')[-1]
            s = '_'.join(x for x in s.split('::')[-3:] if x and x != '__1')
            s = re.sub(r'\W+', '_', s).strip('_')[:56]
            out[n] = (re.sub(r'\W', '_', kind.group(1)) + '_' if kind else '') + (s or 'fn')
    return out


OPS = {'=': 'eq', '<': 'lt', '>': 'gt', '+': 'plus', '-': 'minus', '*': 'star', '/': 'div', '!': 'not', '&': 'and', '|': 'or', '^': 'xor',
       '[': 'at', ']': '', '%': 'mod', '~': 'compl', ',': 'comma'}


# ---- symbols --------------------------------------------------------------------------------------
class Sym:
    __slots__ = ('name', 'type', 'call', 'libc', 'unit', 'f', 'key', 'ir')

    def __init__(self, name, type, call, libc=False, unit=None, f=None, key=None, ir=False):
        self.name, self.type, self.call, self.libc, self.ir = name, type, call, libc, ir
        self.unit, self.f, self.key = unit, f, key


NORETURN = {'exit', '_exit', 'abort', 'longjmp', '_longjmp', '__assert_rtn', '__builtin_unreachable', 'uexit', 'usage', 'usagehelp'}


class Package:
    def __init__(self, ns, kind, slot, deps):
        self.ns, self.kind, self.base, self.deps = ns, kind, SEG + (slot << 32), deps
        self.units, self.funcs, self.vars = [], {}, {}
        self.reserved = {ns, 'c_main'} | {d['ns'] for d in deps}
        self.taken = set(KEYWORDS) | {ns, 'main', 'init'} | {d['ns'] for d in deps}
        self.strings, self.string_names = {}, {}
        self.statics = []
        self.consts = {}           # field constants
        self.fps, self.data_syms = {}, {}
        self.libc_used, self.ind_used = {}, {}
        self.libc_types, self.noreturn = {}, set(NORETURN)
        self.dispatched = []
        self.queue, self.done = [], {}
        self.errors = []
        self.blobs = {}
        self.lazy, self.lazy_vars, self.aliases, self.pretty = {}, {}, {}, {}      # C++ entities translated on demand
        self.ctors, self.structs, self.ext_names = [], {}, {}
        self.cxx, self.frameworks = False, []

    # ---- loading --------------------------------------------------------------------------------
    def add_units(self, units):
        self.units = units
        self.add_ir([u for u in units if u.ir])
        units = [u for u in units if not u.ir]
        for u in units:
            for name, p in u.protos.items():
                if name in self.libc_types:
                    continue
                try:
                    t = u.types.parse(p)
                except Err:
                    continue
                if t[2] is not None:
                    self.libc_types[name] = t
            for name, f in u.funcs.items():
                if f['noreturn']:
                    self.noreturn.add(name)
            for name, f in u.funcs.items():
                if not f['static'] and not (f['inline'] and self.header(f, u)):
                    if name in self.funcs and name == 'main' and self.kind == 'lib':     # test programs
                        continue
                    if name in self.funcs:
                        raise Err('%s is defined in both %s and %s' % (name, self.funcs[name].unit.path, u.path))
                    self.funcs[name] = Sym(name, u.types.parse(f['type']), self.global_name(name, u), unit=u, f=f, key=name)
        for u in units:
            for name, v in u.vars.items():
                if v['static'] or v['extern']:
                    continue
                old = self.vars.get(name)
                if old and old['init'] and v['init']:
                    raise Err('%s is initialised in both %s and %s' % (name, old['unit'].path, u.path))
                if old is None or (v['init'] and not old['init']) or (not old['init'] and '[]' in old['type']):
                    self.vars[name] = dict(v, unit=u, bname=old['bname'] if old else self.global_name(name, u))

    def add_ir(self, units):
        self.cxx = bool(units)
        self.pretty = pretty_names(list(dict.fromkeys(n for u in units for d in (u.funcs, u.vars, u.decls) for n in d)))
        for u in units:
            for a, v in u.alias.items():
                if v[0] == 'glob':
                    self.aliases[a] = v[1]
            for name, f in u.funcs.items():
                if f['link'] != 'available_externally' and not f['static']:
                    old = self.lazy.get(name)
                    if old is None or old[1]['lazy'] and not f['lazy']:
                        self.lazy[name] = (u, f)
            for name, v in u.vars.items():
                if not v['static'] and not v['extern']:
                    old = self.lazy_vars.get(name)
                    if old is None or old['lazy'] and not v['lazy']:
                        self.lazy_vars[name] = dict(v, unit=u)
        for name, (u, f) in self.lazy.items():         # a library offers everything it defines outright
            if self.kind == 'lib' and not f['lazy'] or name == 'main':
                self.ir_func(u, name)
        if self.kind == 'lib':
            for name, v in self.lazy_vars.items():
                if not v['lazy']:
                    self.ir_global(name)
        for u in units:
            for _, c in u.ctors:
                self.ctors.append((u, c))
        for u, c in self.ctors:
            self.ir_func(u, c)

    # ---- C++ entities ---------------------------------------------------------------------------
    def ir_type(self, u, f):
        ps = []
        for _, t, at in f['params']:
            ps += [edge_type(x, {}) for _, x in u.types.leaves(t)] if u.types.real(t)[0] in ('st', 'arr') else [edge_type(t, at)]
        r = f['ret']
        if r == ('void',):
            ret = VOID
        elif u.types.real(r)[0] in ('st', 'arr'):
            ret = ('struct', self.struct_ret([edge_type(x, {}) for _, x in u.types.leaves(r)]))
        else:
            ret = edge_type(r, f['rattrs'])
        return ('fn', ret, tuple(ps), f['variadic'])

    def ir_func(self, u, name):
        """The symbol of a function defined in some C++ unit, queued for translation on first use."""
        f = u.funcs.get(name)
        if f is not None and f['static']:
            key = (u.path, name)
        elif name in self.lazy:
            (u, f), key = self.lazy[name], name
        else:
            return None
        s = self.done.get(key)
        if s is None:
            s = Sym(name, self.ir_type(u, f), self.global_name(self.pretty.get(name, name), u), unit=u, f=f, key=key, ir=True)
            self.done[key] = s
            if not f['static']:
                self.funcs[name] = s
            self.queue.append(s)
        return s

    def ir_alias(self, u, name):
        while True:
            t = u.alias.get(name) or (name in self.aliases and name not in self.lazy and ('glob', self.aliases[name]))
            if not t or t[0] != 'glob':
                return name
            name = t[1]

    def ir_callee(self, fn, name):
        f = fn.u.funcs.get(name)
        if f is None or not f['static']:
            if name in self.funcs and not self.funcs[name].ir:
                fn.mentions.add(self.funcs[name].call)
                return self.funcs[name]
            if f is None or f['lazy'] or f['link'] == 'available_externally':
                for d in self.deps:
                    e = d['funcs'].get(name)
                    if e:
                        return Sym(name, e[1], d['ns'] + '.' + e[0], ir=e[2])
        s = self.ir_func(fn.u, name)
        if s:
            fn.mentions.add(s.call)
        return s or Sym(name, None, None, libc=True)

    def ir_global(self, name):
        if name not in self.vars:
            v = self.lazy_vars[name]
            self.vars[name] = dict(v, bname=self.global_name(self.pretty.get(name, name), v['unit']))
        return self.vars[name]['bname']

    def ir_const(self, fn, ty, v):
        x = self.ir_value(fn, ty, v)
        if v[0] == 'glob':
            fn.mentions.update(re.findall(r'\w+', x.s))
        return x

    def ir_value(self, fn, ty, v):
        k = v[0]
        if k == 'glob':
            u, name = fn.u, self.ir_alias(fn.u, v[1])
            if name in u.funcs or name in u.decls:
                s = self.ir_callee(fn, name)
                return self.fp_slot(s, name)
            if name == '__dso_handle':
                return lit(0, PTR)
            g = u.vars.get(name)
            if g is not None and g['static'] and g['cstr'] and g['align'] == 1 and name.startswith('.str'):
                return X(self.text(g['init'][1], 1), 100, PTR)
            if g is not None and g['static']:
                if 'bname' not in g:
                    g['bname'] = self.global_name(self.pretty.get(name, name.replace('.', '_')), u)
                    self.statics.append(dict(g, unit=u))
                return X(g['bname'], 100, PTR)
            if g is None or g['extern'] or g['lazy']:
                for d in self.deps:
                    if name in d['vars']:
                        return X(d['ns'] + '.' + d['vars'][name], 100, PTR)
            if name in self.vars:
                return X(self.vars[name]['bname'], 100, PTR)
            if name in self.lazy_vars:
                return X(self.ir_global(name), 100, PTR)
            if name not in self.data_syms:
                self.data_syms[name] = self.unique('dp_' + self.pretty.get(name, name.strip('_')))
            return X('rt.rd_u64(%s)' % self.data_syms[name], 100, PTR)
        if k == 'gep':
            return fn.gep(fn.val(*v[2][0]), v[1], [(t, fn.val(t, x)) for t, x in v[2][1:]])
        if k == 'cast':
            return fn.cast({'op': v[1], 'from': v[2], 'a': v[3], 'ty': v[4]})
        if k == 'bin':
            return fn.binary({'op': v[1], 'ty': v[2], 'a': v[3], 'b': v[4]})
        raise Err('IR: constant ' + k)

    def struct_ret(self, ts, big=False):
        """A C struct passed back by value; `big` ones exist only to meet foreign code."""
        n = 'B%d' % (8 * len(ts)) if big else 'R_' + '_'.join(bt(t) for t in ts)
        self.structs[n] = [bt(t) for t in ts]
        return n

    def ext(self, name, ret, ps, rest=()):
        """Bind a foreign function with the signature the C++ side uses."""
        ret = ('ptr', VOID) if ret[0] == 'ptr' else ret
        sig = (ret, tuple(('ptr', VOID) if x[0] == 'ptr' else x for x in ps), tuple(('ptr', VOID) if x[0] == 'ptr' else x for x in rest), name)
        n = self.pretty.get(name, name.strip('_'))
        op = 'x_%s_%s' % (n, hashlib.sha1(repr(sig).encode()).hexdigest()[:4])
        self.libc_used[op] = sig
        return op

    def rec_size(self, sym, t):
        return t[2] if t[1] == 'ext' else sym.unit.types.size(t)

    def fill_ir(self, img, off, t, v, fn):
        ty, k = fn.ty, v[0]
        if k == 'zero':
            return
        if k == 'str':
            img.put(off, v[1])
        elif k == 'agg':
            r = ty.real(t)
            es = ty.size(r[2]) if r[0] == 'arr' else 0
            for i, (et, e) in enumerate(v[1]):
                self.fill_ir(img, off + (i * es if es else ty.offset(r, i)[0]), et, e, fn)
        elif k == 'int':
            n = ty.size(t)
            img.put(off, (v[1] & ((1 << 8 * n) - 1)).to_bytes(n, 'little'))
        elif k == 'fp':
            img.put(off, struct.pack('<f', v[1]) if t == ('float',) else struct.pack('<Q', v[2]) if v[2] is not None else struct.pack('<d', v[1]))
        else:
            x = fn.val(t, v)
            if x.lit is not None:
                n = ty.size(t)
                img.put(off, int(x.lit).to_bytes(n, 'little'))
            else:
                img.rel.append((off, x.s) if bt(x.t) == 'u64' else (off, x.s, bt(x.t)))

    def header(self, f, u):
        return f['pos'] and f['pos'][0] and not u.path.endswith(os.path.basename(f['pos'][0]))

    def global_name(self, name, u):
        n = re.sub(r'\W', '_', name)
        if len(n) > 80:
            n = n[:70] + '_' + hashlib.sha1(name.encode()).hexdigest()[:6]
        if n == 'main':
            n = 'c_main'
        if n.startswith('_') or n[0].isdigit():
            n = 'u' + n
        if n in self.taken:
            stem = re.sub(r'\W', '_', os.path.splitext(os.path.basename(u.path))[0])
            n = n + '__' + stem if name != 'main' else n
        base, i = n, 2
        while n in self.taken:
            n, i = '%s_%d' % (base, i), i + 1
        self.taken.add(n)
        return n

    # ---- the interface Fn uses ------------------------------------------------------------------
    def func(self, fn, name):
        u = fn.u
        f = u.funcs.get(name)
        if f is not None and (f['static'] or name not in self.funcs):
            head = self.header(f, u)
            key = ('inline', name, f['pos'][:2]) if head else (u.path, name)
            s = self.done.get(key)
            if s is None:
                s = Sym(name, u.types.parse(f['type']), self.global_name(name, u), unit=u, f=f, key=key)
                self.done[key] = s
                self.queue.append(s)
            return s
        s = self.funcs.get(name) or name in self.lazy and self.ir_func(self.lazy[name][0], name)
        if s:
            return s
        for d in self.deps:
            e = d['funcs'].get(name)
            if e:
                return Sym(name, e[1], d['ns'] + '.' + e[0], ir=e[2])
        t = self.libc_types.get(name)
        if t is None:
            t = u.types.parse(u.protos[name])
            if t[2] is None:
                raise Err('no prototype for external function %s' % name)
        return Sym(name, t, self.libc(name, t) if not t[3] else None, libc=True)

    def libc(self, name, t):
        self.libc_used.setdefault(name, (t[1], t[2], ()))
        return 'rt.C.%s' % self.libc_name(name)

    def libc_name(self, name):
        n = 'u' + name if name.startswith('_') else name
        return n + '_' if n in KEYWORDS else n

    def libc_var(self, name, t, rest):
        ts = tuple(('ptr', VOID) if x[0] == 'ptr' else x for x in rest)
        op = '%s_%s' % (self.libc_name(name), '_'.join(bt(x) for x in ts) or 'fixed')
        self.libc_used.setdefault(op, (t[1], t[2], ts, name))
        return 'rt.C.%s' % op

    def indirect(self, ret, ps):
        sig = ['v' if ret[0] in ('void', 'rec') else ret[1] if ret[0] == 'struct' else bt(ret)] + [bt(p) for p in ps]
        op = '_'.join(sig)
        if len(op) > 100:                   # u64_i64x8_f64x8
            op = '_'.join(k if n == 1 else '%sx%d' % (k, n) for k, n in ((k, len(list(g))) for k, g in itertools.groupby(sig)))
        self.ind_used[op] = sig
        return op

    def func_ptr(self, fn, name, t):
        s = self.func(fn, name) if not self.is_libc_variadic(fn, name) else Sym(name, t, None, libc=True)
        return self.fp_slot(s, name)

    def fp_slot(self, s, name):
        k = s.key or s.name
        if k not in self.fps:
            n = 'fp_' + (re.sub(r'\W', '_', s.call.split('.')[-1]) if s.call else self.pretty.get(name, name))
            self.fps[k] = (self.unique(n) if s.ir or self.cxx else n, s)
        return X('rt.rd_u64(%s)' % self.fps[k][0], 100, ('ptr', s.type or VOID))

    def is_libc_variadic(self, fn, name):
        if name in fn.u.funcs or name in self.funcs or name in self.lazy or any(name in d['funcs'] for d in self.deps):
            return False
        t = self.libc_types.get(name)
        return bool(t and t[3])

    def var(self, fn, ref, t):
        name = ref['name']
        v = fn.u.vars.get(name)
        if v is not None and v['static']:
            if 'bname' not in v:
                v['bname'] = self.global_name(name, fn.u)
                self.statics.append(dict(v, unit=fn.u))
            return X(v['bname'], 100, PTR)
        g = self.vars.get(name)
        if g:
            return X(g['bname'], 100, PTR)
        if name in self.lazy_vars:
            return X(self.ir_global(name), 100, PTR)
        for d in self.deps:
            e = d['vars'].get(name)
            if e:
                return X(d['ns'] + '.' + e, 100, PTR)
        if v is None:
            raise Err('local %s used before its declaration was translated' % name)
        self.data_syms[name] = 'dp_' + name.strip('_')
        return X('rt.rd_u64(%s)' % self.data_syms[name], 100, PTR)

    def local_static(self, fn, d, t, init):
        n = self.global_name('%s__%s' % (fn.bname, d['name']), fn.u)
        self.statics.append({'name': d['name'], 'type': d['type'], 'init': init, 'unit': fn.u, 'bname': n, 'fn': fn})
        return n

    def const_blob(self, fn, t, n):
        """A constant initialiser as static data; 0 when it is all zero, None when not constant."""
        for x in walk(n):
            if x['kind'] in ('CallExpr', 'BinaryOperator', 'ConditionalOperator', 'MemberExpr', 'UnaryOperator', 'ArraySubscriptExpr',
                             'CompoundLiteralExpr') or x['kind'] == 'DeclRefExpr' and x['ref']['kind'] in ('VarDecl', 'ParmVarDecl', 'FunctionDecl') \
                    or x['kind'] == 'ImplicitCastExpr' and x['castKind'] == 'LValueToRValue':
                return None
        size = fn.ty.size(t)
        img = Image(size)
        self.fill(img, 0, t, n, fn)
        if not any(img.data) and not img.rel:
            return 0
        key = (bytes(img.data), tuple(img.rel))
        if key not in self.blobs:
            b = self.global_name(fn.bname + '__init', fn.u)
            self.blobs[key] = b
            self.statics.append({'name': b, 'type': None, 'image': img, 'bname': b, 'unit': fn.u, 'align': 16})
        return self.blobs[key]

    def string(self, value, t):
        pre, units = decode_string(value)
        w = {'': 1, 'u8': 1, 'u': 2}.get(pre, 4)
        n = t[2] if t[0] == 'arr' and isinstance(t[2], int) else len(units) + 1
        data = b''.join(int(c).to_bytes(w, 'little') for c in units)
        data = (data + b'\0' * (n * w))[:max(n * w, w)]
        return self.text(data, w)

    def text(self, data, w):
        key = (data, w)
        if key not in self.strings:
            slug = re.sub(r'[^A-Za-z0-9]+', '_', bytes(c for c in data if c < 128 and c).decode())[:32].strip('_').lower()
            self.strings[key] = self.unique('s_' + (slug or 'str'))
        return self.strings[key]

    def unique(self, n):
        base, i = n, 2
        while n in self.taken:
            n, i = '%s_%d' % (base, i), i + 1
        self.taken.add(n)
        return n

    def field(self, u, rid, i, off):
        r = u.types.record(rid)
        f = r['fields'][i]
        if not f['name']:
            return None
        owner = r['name'] or self.anon(u, rid)
        k = '%s__%s' % (owner.strip('_') or 'rec', f['name'].strip('_') or 'f')
        n = k
        j = 2
        while self.consts.setdefault(n, off) != off:
            n, j = '%s_%d' % (k, j), j + 1
        self.taken.add(n)
        return n

    def anon(self, u, rid):
        """Name an anonymous record after the field that holds it."""
        cache = u.types.__dict__.setdefault('anon', {})
        if rid not in cache:
            cache[rid] = 'anon'
            for r2 in u.types.records.values():
                for f in r2['fields']:
                    try:
                        t = u.types.parse(f['type'])
                    except Err:
                        continue
                    while t[0] == 'arr':
                        t = t[1]
                    if t == ('rec', rid):
                        cache[rid] = '%s_%s' % ((r2['name'] or 'anon').strip('_'), f['name'].strip('_') or 'u')
        return cache[rid]

    def record_items(self, ty, t, n):
        lay = ty.layout(t[1])
        rec = ty.record(t[1])
        if rec['kind'] == 'union':
            i = ty.fields[n['field']][1] if 'field' in n else 0
            return [(lay['fields'][i], c) for c in n.get('inner', [])[:1]]
        named = [f for f, r in zip(lay['fields'], rec['fields']) if not (r['name'] == '' and r.get('width') is not None)]
        if len(named) < len(n.get('inner', [])):
            raise Err('%d initialisers for %d fields of %s' % (len(n['inner']), len(named), rec['name']))
        return list(zip(named, n.get('inner', [])))

    def note_dispatch(self, fn):
        self.dispatched.append(fn.bname)

    # ---- translation ----------------------------------------------------------------------------
    def translate(self):
        """Translate every external function and whatever they reach; returns file -> lines."""
        files = {}
        self.queue = [s for s in self.funcs.values() if not s.ir] + self.queue
        self.items = []
        i = 0
        while True:
            if i == len(self.queue):
                self.evaluate()            # initialisers can reach functions nothing else mentions
                if i == len(self.queue):
                    break
            s = self.queue[i]
            i += 1
            try:
                lines = self.one(s)
            except (Err, KeyError, IndexError, TypeError, RecursionError, AttributeError, ValueError) as e:
                where = traceback.extract_tb(e.__traceback__)[-1]
                self.errors.append('%s: %s: %s (%s:%d)' % (os.path.basename(s.unit.path), s.name, repr(e), os.path.basename(where.filename), where.lineno))
                continue
            stem = re.sub(r'\W', '_', os.path.splitext(os.path.basename(s.unit.path))[0]).lower()
            files.setdefault(stem, []).append(lines)
        used = set()
        for fs in files.values():
            for f in fs:
                for ln in f:
                    used.update(re.findall(r'\b[df]p_\w+', ln))
        for i in self.items:
            for r in i[2].rel:
                used.update(re.findall(r'\b[df]p_\w+', r[1]))
        self.data_syms = {k: n for k, n in self.data_syms.items() if n in used}
        self.fps = {k: v for k, v in self.fps.items() if v[0] in used}
        return files

    def one(self, s):
        forced = set()
        mode, avoid = (), set()
        while s.ir:
            try:
                return IrFn(self, s.unit, s.f, s.call, mode, avoid).translate()
            except Clash as e:
                avoid |= e.args[0]
            except TooDeep as e:
                if e.args[0] in mode:
                    raise Err('function too large')
                mode += (e.args[0],)
        while True:
            try:
                return Fn(self, s.unit, s.f, s.call, forced).translate()
            except Unstructured as e:
                T = e.args[0]
                if T[0] != 'lab' or T[1] in forced:
                    raise Err('unstructured jump %r' % (T,))
                forced.add(T[1])

    # ---- data -----------------------------------------------------------------------------------
    def fill(self, img, off, t, n, fn, bits=None):
        ty = fn.ty
        while n['kind'] in ('ParenExpr', 'ConstantExpr') or (n['kind'] == 'CompoundLiteralExpr' and t[0] != 'ptr') \
                or (n['kind'] == 'ImplicitCastExpr' and n['castKind'] == 'NoOp'):
            n = n['inner'][0]
        k = n['kind']
        if k == 'ImplicitValueInitExpr':
            return
        if t[0] == 'arr':
            es = ty.size(t[1])
            if k == 'StringLiteral':
                pre, units = decode_string(n['value'])
                for i, c in enumerate(units[:t[2] if t[2] is not None else None]):
                    img.put(off + i * es, int(c).to_bytes(es, 'little'))
                return
            if k == 'InitListExpr':
                el = Fn.elems(n)
                if len(el) == 1 and el[0]['kind'] == 'StringLiteral' and t[1][0] == 'int':
                    return self.fill(img, off, t, el[0], fn)
                for i, c in enumerate(el):
                    self.fill(img, off + i * es, t[1], c, fn)
                return
        if t[0] == 'rec' and k == 'InitListExpr':
            for (o, ft, b), c in self.record_items(ty, t, n):
                self.fill(img, off + o, ft, c, fn, b)
            return
        if k == 'InitListExpr':
            if n.get('inner'):
                self.fill(img, off, t, n['inner'][0], fn, bits)
            return
        if k == 'CompoundLiteralExpr' or (k == 'ImplicitCastExpr' and n['castKind'] == 'ArrayToPointerDecay' and strip(n['inner'][0])['kind'] == 'CompoundLiteralExpr'):
            c = strip(n['inner'][0]) if k == 'ImplicitCastExpr' else n
            ct = ty.parse(c['type'])
            b = self.global_name('literal', fn.u)
            self.statics.append({'name': b, 'type': c['type'], 'init': c['inner'][0], 'unit': fn.u, 'bname': b, 'fn': fn})
            img.rel.append((off, b))
            return
        v = conv(fn.rv(n), t)
        if v.lit is not None:
            if bits:
                size = ty.size(t)
                old = int.from_bytes(img.data[off:off + size], 'little')
                m = ((1 << bits[1]) - 1) << bits[0]
                img.put(off, (old & ~m | (int(v.lit) << bits[0]) & m).to_bytes(size, 'little'))
            elif t[0] == 'flt':
                img.put(off, struct.pack('<f' if t[1] == 32 else '<d', v.lit))
            else:
                size = ty.size(t)
                img.put(off, (int(v.lit) & ((1 << size * 8) - 1)).to_bytes(size, 'little'))
        else:
            img.rel.append((off, v.s) if bt(t) == 'u64' else (off, v.s, bt(t)))

    def evaluate(self):
        """Build the initial image of every variable not seen yet."""
        while True:                        # filling initialisers may create more statics
            todo = [v for v in list(self.vars.values()) + self.statics if 'placed' not in v]
            if not todo:
                return
            for v in todo:
                v['placed'] = True
                if 'image' in v:
                    self.items.append((v['bname'], v['align'], v['image'], None))
                    continue
                u = v['unit']
                try:
                    if u.ir:
                        size, align = u.types.size_align(v['type'])
                        img = Image(size)
                        objc = re.match(r'OBJC_(SELECTOR|CLASSLIST)_REFERENCES_', v['name'])
                        if objc:           # dyld would fill these in
                            t = v['init'][1]
                            t = u.vars[t]['init'][1] if objc.group(1) == 'SELECTOR' else t[len('OBJC_CLASS_$_'):].encode() + b'\0'
                            op = self.ext({'SELECTOR': 'sel_registerName', 'CLASSLIST': 'objc_getClass'}[objc.group(1)], PTR, (PTR,))
                            img.rel.append((0, 'rt.adr(rt.C.%s(rt.p(%s)))' % (op, self.text(t, 1))))
                        else:
                            self.fill_ir(img, 0, v['type'], v['init'], IrFn(self, u, None, ''))
                        self.items.append((v['bname'], max(align, v['align']), img, None))
                        continue
                except (Err, KeyError, IndexError, TypeError, ValueError) as e:
                    self.errors.append('%s: data %s: %r' % (os.path.basename(u.path), v['name'], e))
                    continue
                fn = v.get('fn') or StaticFn(self, u, v['name'])
                try:
                    t = self.complete(u.types.parse(v['type']), v['init'])
                    size, align = u.types.size_align(t)
                    img = Image(size)
                    if v['init']:
                        self.fill(img, 0, t, v['init'], fn)
                except (Err, KeyError, IndexError, TypeError, ValueError) as e:
                    where = traceback.extract_tb(e.__traceback__)[-1]
                    self.errors.append('%s: data %s: %r (%s:%d)' % (os.path.basename(u.path), v['name'], e, os.path.basename(where.filename), where.lineno))
                    continue
                self.items.append((v['bname'], max(align, 8 if size >= 8 else align), img, v['type']))

    def place(self):
        """Assign every address. Returns (constants, image bytes, runtime stores, segment size)."""
        items = self.items
        addr, at = {}, self.base + 64
        names = []
        for (data, w), n in self.strings.items():
            at = (at + w - 1) // w * w
            addr[n] = at
            names.append((n, at, data))
            at += len(data)
        order = sorted(items, key=lambda i: (not any(i[2].data) and not i[2].rel, i[0]))
        for n, align, img, _ in order:
            if img.live() or True:
                at = (at + align - 1) // align * align
                addr[n] = at
                at += max(len(img.data), 1)
        at = (at + 7) // 8 * 8
        for n, _ in self.fps.values():
            addr[n] = at
            at += 8
        for n in self.data_syms.values():
            addr[n] = at
            at += 8
        end = 0
        image = bytearray()

        def put(a, b):
            o = a - self.base
            if len(image) < o + len(b):
                image.extend(b'\0' * (o + len(b) - len(image)))
            image[o:o + len(b)] = b
        for n, a, data in names:
            put(a, data)
        stores = []
        for n, _, img, _ in order:
            a = addr[n]
            if any(img.data):
                put(a, bytes(img.data))
            for r in img.rel:
                v = self.resolve(r[1], addr) if len(r) == 2 else None
                if v is not None:
                    put(a + r[0], struct.pack('<Q', v & (1 << 64) - 1))
                else:
                    stores.append('rt.wr_%s(%s + %d, %s)' % (r[2] if len(r) > 2 else 'u64', n, r[0], r[1]))
        seg = (at - self.base + 0x3fff) // 0x4000 * 0x4000
        return addr, names, [(n, i[3], i[2]) for i in order for n in [i[0]]], bytes(image), stores, seg

    def resolve(self, s, addr):
        """Value of a relocation such as `mem + 16` or `kpathsea.foo`, if it is link-time constant."""
        m = re.match(r'([\w.]+)((?: [+-] \w+)*)$', s)
        if not m:
            return None
        v = self.address(m.group(1), addr)
        if v is None:
            return None
        for sign, k in re.findall(r' ([+-]) (\w+)', m.group(2)):
            k = int(k) if k.isdigit() else self.consts.get(k)
            if k is None:
                return None
            v += k if sign == '+' else -k
        return v

    def address(self, n, addr):
        if n in addr:
            return addr[n]
        if '.' in n:
            ns, x = n.split('.', 1)
            for d in self.deps:
                if d['ns'] == ns:
                    return d['addr'].get(x)
        return None

    @staticmethod
    def complete(t, init):
        if t[0] == 'arr' and t[2] is None and init:
            n = init
            while n['kind'] in ('ParenExpr', 'ConstantExpr'):
                n = n['inner'][0]
            if n['kind'] == 'StringLiteral':
                return ('arr', t[1], len(decode_string(n['value'])[1]) + 1)
            return ('arr', t[1], len(Fn.elems(n)))
        return t


class Image:
    def __init__(self, size):
        self.data, self.rel = bytearray(size), []

    def put(self, off, b):
        self.data[off:off + len(b)] = b

    def live(self):
        return any(self.data) or self.rel


class StaticFn(Fn):
    """Evaluates file-scope initialisers with the ordinary expression translator."""

    def __init__(self, world, unit, name):
        body = {'kind': 'CompoundStmt', 'inner': []}
        super().__init__(world, unit, {'name': name, 'body': body, 'params': []}, name)


# ---- output ---------------------------------------------------------------------------------------
ESC = {10: '\\n', 9: '\\t', 13: '\\r', 34: '\\"', 92: '\\\\', 0: '\\0'}


def byte_lit(b):
    out = []
    for c in b:
        out.append(chr(c) if 32 <= c < 127 and c not in (34, 92) else '\\x%02x' % c)
    return ''.join(out)


def comment(b, n=100):
    s = ''.join(chr(c) if 32 <= c < 127 else {10: '\\n', 9: '\\t', 0: ''}.get(c, '?') for c in b)
    return s[:n] + ('...' if len(s) > n else '')


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        with open(path) as f:
            if f.read() == text:
                return
    with open(path, 'w') as f:
        f.write(text)


def c_entry(s):
    """Parameter and return types, by value, of a translated function as C sees it."""
    t = s.type
    ps = [bt(x) for x in (t[2] or ())]
    if t[1][0] == 'rec':
        ps = ['u64'] + ps
    if t[3]:
        ps.append('u64')
    return ps, 'v' if t[1][0] in ('void', 'rec') else t[1][1] if t[1][0] == 'struct' else bt(t[1])


def direct_calls(p):
    """Functions of matching type that an indirect call in this package may reach: op -> [(id, slot, call)].
    A C entry point costs several thread-local lookups, so such calls look the function up instead."""
    ops, n = {}, (p.base >> 32 & 0xff) + 1 << 16
    for op, sig in p.ind_used.items():
        ops[tuple(sig)] = op
    out = {}
    for f, s in p.fps.values():
        if not s.libc and s.call and not (s.ir and s.f and any('fpos' in str(a.get('sret')) for _, _, a in s.f['params'])):
            ps, r = c_entry(s)
            if (r, *ps) in ops:
                out.setdefault(ops[(r, *ps)], []).append((f, s.call))
    for op in sorted(out):
        for i, x in enumerate(out[op]):
            out[op][i] = (n + i, *x)
        n += len(out[op])
    return out


def emit_package(p, files, outdir):
    addr, names, datas, image, stores, seg = p.place()
    direct = direct_calls(p)
    ids = {f: i for v in direct.values() for i, f, _ in v}

    def local(line):
        return re.sub(r'\brt\.I\.(\w+)\(', lambda m: ('call_%s(' if m.group(1) in direct else 'rt.I.%s(') % m.group(1), line)
    ns = p.ns
    if os.path.isdir(outdir):
        for f in os.listdir(outdir):
            if f.endswith('.blood') and f != 'package.blood':
                os.remove(os.path.join(outdir, f))
    for stem, fns in files.items():
        write(os.path.join(outdir, stem + '.blood'), 'namespace %s;\n\n' % ns + local('\n\n'.join('\n'.join(f) for f in fns)) + '\n')
    L = ['namespace %s;' % ns, '', '// String literals.']
    for n, a, data in names:
        L.append('pub const %s: u64 = %#x // "%s"' % (n, a, comment(data)))
    write(os.path.join(outdir, 'strings_.blood'), '\n'.join(L) + '\n')
    L = ['namespace %s;' % ns, '', '// Offsets of record fields.']
    for n, off in sorted(p.consts.items()):
        L.append('pub const %s: u64 = %d' % (n, off))
    L += ['', '// Addresses of global variables.']
    for n, t, img in datas:
        L.append('pub const %s: u64 = %#x // %s' % (n, addr[n], re.sub(r' at [^()]*', '', t or 'initial value')))
    L += ['', '// Slots holding the C addresses of functions and foreign data; filled by `init`.']
    for n in [x[0] for x in p.fps.values()] + list(p.data_syms.values()):
        L.append('pub const %s: u64 = %#x' % (n, addr[n]))
    write(os.path.join(outdir, 'globals_.blood'), '\n'.join(L) + '\n')
    # Callbacks, data and init.
    L = ['namespace %s;' % ns, '']
    syms, fills, cbs = [], [], []
    symbols = []
    for k, (n, s) in p.fps.items():
        if s.libc:
            csym = s.name
        else:
            csym = 'tl_%s_%s' % (ns, n[3:])
            t, (ps, _) = s.type, c_entry(s)
            args = ['a%d' % i for i in range(len(ps))]
            ret = '' if t[1][0] in ('void', 'rec') else ' -> rt.' + t[1][1] if t[1][0] == 'struct' else ' -> ' + bt(t[1])
            x8 = next((s.unit.types.size(a['sret']) for _, _, a in s.f['params'] if 'fpos' in str(a.get('sret'))), 0) if s.ir and s.f else 0
            if x8:                          # called by libc++, which wants the result where x8 points
                b = 'rt.' + p.struct_ret([ULONG] * (x8 // 8), True)
                fr = (x8 + 15) // 16 * 16
                cbs.append('@c_fn("%s")\nfn cb_%s(%s) -> %s {\n    provide { std.Unsafe } { provide { rt.Boot } { provide { rt.C } { provide { rt.I } {\n        let fp_: u64 = rt.enter(%d)\n        %s(%s)\n        let r: %s = rt.get_%s(fp_)\n        rt.leave(fp_, %d)\n        r\n    } } } }\n}' % (
                    csym, n[3:], ', '.join('%s: %s' % x for x in list(zip(args, ps))[1:]), b, fr, s.call, ', '.join(['fp_'] + args[1:]), b, b[3:].lower(), fr))
                symbols.append(csym)
                syms.append('    @c_symbol("%s") fn %s() -> std.ffi.CFn<u64>;' % (csym, n))
                fills.append('    rt.wr_u64(%s, Syms.%s().raw())' % (n, n))
                continue
            cbs.append('@c_fn("%s")\nfn cb_%s(%s)%s {\n    provide { std.Unsafe } { provide { rt.Boot } { provide { rt.C } { provide { rt.I } { %s(%s) } } } }\n}' % (
                csym, n[3:], ', '.join('%s: %s' % x for x in zip(args, ps)), ret, s.call, ', '.join(args)))
        symbols.append(csym)
        syms.append('    @c_symbol("%s") fn %s() -> std.ffi.CFn<u64>;' % (csym, n))
        fills.append(('    rt.name_fn(%s, Syms.%s().raw(), %#x)' % (n, n, ids[n])) if n in ids else '    rt.wr_u64(%s, Syms.%s().raw())' % (n, n))
    for c, n in p.data_syms.items():
        symbols.append(c)
        syms.append('    @c_symbol("%s") fn %s() -> std.ffi.CFn<u64>;' % (c, n))
        fills.append('    rt.wr_u64(%s, Syms.%s().raw())' % (n, n))
    has = bool(syms)
    if has:
        L += ['/// C addresses this package hands out or reads.', 'pub shareable extern service Syms {'] + syms + ['}', '']
    L += cbs + ['']
    for op, fs in sorted(direct.items()):
        sig = p.ind_used[op]
        ps = ['a%d' % i for i in range(len(sig) - 1)]
        L += ['/// A call through a C function pointer: straight to the functions this package knows, else by address.',
              '@inline(never) fn call_%s(%s)%s needs { rt.M } {' % (
                  op, ', '.join(['fp: u64'] + ['%s: %s' % x for x in zip(ps, sig[1:])]),
                  '' if sig[0] == 'v' else ' -> ' + ('rt.' if sig[0][0] in 'RB' else '') + sig[0]), '    match rt.fn_id(fp) {']
        L += ['        %#xu32 => %s(%s)' % (i, call, ', '.join(ps)) for i, _, call in fs]
        L += ['        _ => rt.I.%s(%s)' % (op, ', '.join(['fp'] + ps)), '    }', '}', '']
    CH = 32768
    chunks = [image[i:i + CH] for i in range(0, len(image), CH)]
    for i, c in enumerate(chunks):
        L.append('const DATA_%d: [u8; %d] = b"%s"' % (i, len(c), byte_lit(c)))
    L += ['', '/// Map this package\'s globals and give them their initial values.',
          'pub fn init() needs { rt.M%s } {' % (', Syms' if has else '')]
    if seg:
        L.append('    rt.map_segment(%#x, %#x)' % (p.base, seg))
    for i, c in enumerate(chunks):
        if any(c):
            L.append('    rt.load_data(%#x, DATA_%d)' % (p.base + i * CH, i))
    L += fills
    for i in range(0, len(stores), 200):
        L.append('    init_pointers_%d()' % (i // 200))
    L += ['    %s()' % p.ir_func(u, c).call for u, c in p.ctors]
    L.append('}')
    for i in range(0, len(stores), 200):
        L += ['', 'fn init_pointers_%d() needs { rt.M } {' % (i // 200)] + ['    ' + s for s in stores[i:i + 200]] + ['}']
    write(os.path.join(outdir, 'data_.blood'), '\n'.join(L) + '\n')
    alldeps = p.deps
    if p.kind == 'app':
        L = ['namespace %s;' % ns, '', 'pub fn main() -> u8 {',
             '    provide { std.Unsafe } { provide { rt.Boot } { provide { rt.C } { provide { rt.I } {', '        rt.boot()']
        for d in alldeps:
            L.append('        provide { %s.Syms } { %s.init() }' % (d['ns'], d['ns']) if d['syms'] else '        %s.init()' % d['ns'])
        L.append('        provide { Syms } { init() }' if has else '        init()')
        m = p.funcs['main']
        n = len(m.type[2] or ())
        a = ['rt.argc()', 'rt.argv()', 'rt.environ()'][:n]
        if m.ir and a:
            a[0] += '.to_u32()'
        L.append((('        rt.quit(rt.checked(c_main(%s)))'.replace('))', ').to_i32())' if m.ir else '))', 1) if p.cxx else '        rt.quit(c_main(%s))') if m.type[1] != VOID else '        c_main(%s)\n        rt.quit(0)') % ', '.join(a))
        L += ['    } } } }', '    0', '}']
        write(os.path.join(outdir, 'main_.blood'), '\n'.join(L) + '\n')
    dep = ''.join('        Dep { name: "%s", allow_ffi: true }\n' % n for n in ['rt'] + [d['ns'] for d in alldeps])
    cbn = sorted({c for c in symbols if c.startswith('tl_')})
    write(os.path.join(outdir, 'package.blood'), 'Package {\n    name: "%s"\n%s    deps: [\n%s    ]\n    ffi: Ffi { symbols: [%s]%s }\n}\n' % (
        ns, '    entry: "%s.main"\n' % ns if p.kind == 'app' else '', dep,
        ', '.join(['"@indirect"'] + (['"tl_%s_*"' % ns] if cbn else []) + ['"%s"' % c for c in symbols if not c.startswith('tl_')]),
        '\n        macos: Link { libs: ["c++"]%s }' % (', frameworks: [%s]' % ', '.join('"%s"' % f for f in p.frameworks) if p.frameworks else '') if p.cxx else ''))
    iface = {'ns': ns, 'funcs': {n: (s.call, plain(s.type, s.unit), s.ir) for n, s in p.funcs.items()}, 'structs': p.structs,
             'vars': {n: v['bname'] for n, v in p.vars.items()}, 'addr': addr, 'syms': has,
             'libc': p.libc_used, 'ind': p.ind_used, 'deps': [d['ns'] for d in p.deps], 'noreturn': p.noreturn}
    with open(os.path.join(CACHE, ns + '.iface'), 'wb') as f:
        pickle.dump(iface, f)
    return iface


def plain(t, u):
    """Function types cross packages; record identities do not, so keep only the sizes."""
    if t[0] == 'fn':
        return ('fn', plain(t[1], u), None if t[2] is None else tuple(plain(x, u) for x in t[2]), t[3])
    if t[0] == 'rec':
        try:
            return ('rec', 'ext', u.types.size(t))
        except Err:
            return ('rec', 'ext', 0)
    if t[0] == 'ptr':
        return PTR
    return t


def in_system(sym, libs=[]):
    """Whether macOS defines `sym`. Dead calls in a few libraries name functions nothing defines."""
    if not libs:
        import ctypes
        fw = '/System/Library/Frameworks/%s.framework/%s'
        libs += [ctypes.CDLL(x) for x in [None, '/usr/lib/libc++.1.dylib', '/usr/lib/libobjc.A.dylib'] + [
            fw % (f, f) for f in ('CoreFoundation', 'CoreGraphics', 'CoreText', 'ApplicationServices', 'AppKit')]]
    return any(hasattr(x, sym) for x in libs)


def emit_runtime():
    """Union of the libc functions and indirect signatures used by every translated package."""
    libc, ind, structs = {}, {}, {'R_u64_u64': ['u64', 'u64']}
    for f in sorted(os.listdir(CACHE)):
        if f.endswith('.iface'):
            with open(os.path.join(CACHE, f), 'rb') as h:
                i = pickle.load(h)
            for k, v in i['libc'].items():
                libc.setdefault(k, v)
            ind.update(i['ind'])
            structs.update(i.get('structs', {}))
    L = ['/// Generated by tools/c2b: the libc surface and call signatures used by translated packages.', 'namespace rt;', '',
         'pub shareable extern service C {']
    names = set()
    libc.setdefault('getpid', (INT, (), ()))
    ind.setdefault('v', ['v'])
    ind.update({'v_u64': ['v', 'u64'], 'u8_u64_u64_u64': ['u8', 'u64', 'u64', 'u64']})      # what cxx.blood calls
    for n, t in (('malloc', (PTR, (ULONG,), ())), ('free', (VOID, (PTR,), ())), ('memmove', (PTR, (PTR, PTR, ULONG), ()))):
        libc.setdefault(n, t)
    for k, v in sorted(libc.items()):
        sym = v[3] if len(v) > 3 else k
        if not in_system(sym):
            sym = 'abort'
        names.add(sym)
        fn = k if len(v) > 3 else ('u' + k if k.startswith('_') else k) + ('_' if k in KEYWORDS else '')
        def ct(t):
            return 'Option<std.ffi.MutPtr<u8>>' if t[0] == 'ptr' else bt(t)
        ps = ['a%d: %s' % (i, ct(t)) for i, t in enumerate(v[1] or ())]
        vs = ['v%d: %s' % (i, ct(t)) for i, t in enumerate(v[2])]
        if vs:
            vs[0] = '...' + vs[0]
        ret = '' if v[0][0] in ('void', 'rec') else ' -> ' + (v[0][1] if v[0][0] == 'struct' else ct(v[0]))
        L.append('    fn %s(%s)%s = "%s";' % (fn, ', '.join(ps + vs), ret, sym))
    L += ['}', '', 'pub shareable extern service I {']
    for op, sig in sorted(ind.items()):
        ps = ['fp: u64'] + ['a%d: %s' % (i, t) for i, t in enumerate(sig[1:])]
        L.append('    @indirect fn %s(%s)%s;' % (op, ', '.join(ps), '' if sig[0] == 'v' else ' -> ' + sig[0]))
    L += ['}', '', 'pub bundle M = { std.Unsafe, Boot, C, I }']
    for n, fs in sorted(structs.items()):
        big = n[0] == 'B'
        # Classes with constructors come back through x8 whatever their size; C structs only above 16 bytes.
        body = 'w: [u64; %d]' % max(len(fs), 3) if big else ', '.join('f%d: %s' % x for x in enumerate(fs))
        L += ['', '@repr(C) @derive(Copy) pub struct %s { %s }' % (n, body)]
        if big:
            put = 'std.ffi.MutPtr.from_raw<%s>(p).write(v)' % n if len(fs) > 2 else '; '.join('wr_u64(p + %d, v.w[%d])' % (8 * i, i) for i in range(len(fs)))
            L += ['pub fn put_%s(p: u64, v: %s) needs { std.Unsafe } { %s }' % (n.lower(), n, put),
                  'pub fn get_%s(p: u64) -> %s needs { std.Unsafe } { std.ffi.MutPtr.from_raw<%s>(p).read() }' % (n.lower(), n, n)]
    write(os.path.join(ROOT, 'pkg', 'rt', 'm.blood'), '\n'.join(L) + '\n')
    base = {'mmap', 'memcpy', 'memset', 'exit', 'abort', '_NSGetArgc', '_NSGetArgv', '_NSGetEnviron', '@indirect'} | names
    write(os.path.join(ROOT, 'pkg', 'rt', 'package.blood'),
          'Package {\n    name: "rt"\n    ffi: Ffi {\n        symbols: [%s]\n    }\n}\n' % ', '.join('"%s"' % n for n in sorted(base)))


LIBS = json.load(open(os.path.join(ROOT, 'tools', 'c2b', 'libs.json')))


def build(ns, kind, objs, deps, outdir, exclude=(), frameworks=()):
    log = LOG
    jobs = [log.objs[o] for o in objs if os.path.basename(o) not in exclude]
    with cf.ProcessPoolExecutor(18) as ex:
        units = list(ex.map(load_unit, jobs))
    slot = APP_SLOT if kind == 'app' else LIBS[ns]['slot']
    p = Package(ns, kind, slot, deps)
    p.frameworks = list(frameworks)
    p.add_units(units)
    files = p.translate()
    iface = emit_package(p, files, outdir)
    n = sum(len(f) for fs in files.values() for f in fs)
    print('%s: %d files, %d functions, %d lines, %d dispatch loops%s' % (
        ns, len(units), sum(len(x) for x in files.values()), n, len(p.dispatched), ' (' + ', '.join(p.dispatched[:8]) + ')' if p.dispatched else ''))
    for e in p.errors:
        print('  ERROR', e)
    return iface, p.errors


def iface(ns):
    with open(os.path.join(CACHE, ns + '.iface'), 'rb') as f:
        return pickle.load(f)


def main(argv):
    global LOG
    quiet = '--no-runtime' in argv
    argv = [a for a in argv if a != '--no-runtime']
    os.makedirs(CACHE, exist_ok=True)
    if argv[0] == 'runtime':
        return emit_runtime()
    if argv[0] == 'file':                  # translator self-tests: one C file, no libraries
        units = [load_unit((ROOT, ['-std=c++17'] if argv[2].endswith('.cpp') else [], argv[2]))]
        LOG = None
        p = Package(argv[1], 'app', APP_SLOT, [])
        p.add_units(units)
        emit_package(p, p.translate(), os.path.join(ROOT, 'apps', argv[1]))
        print('\n'.join(p.errors))
        emit_runtime()
        return 1 if p.errors else 0
    LOG = Log()
    if argv[0] == 'lib':
        ns = argv[1]
        spec = LIBS[ns]
        if spec.get('hand'):               # written by hand: only its interface is needed here
            with open(os.path.join(CACHE, ns + '.iface'), 'wb') as f:
                pickle.dump({'ns': ns, 'funcs': {}, 'vars': spec['vars'], 'addr': {}, 'syms': True, 'libc': {}, 'ind': {}, 'deps': [], 'noreturn': set(), 'structs': {}}, f)
            return 0
        deps = [iface(d) for d in spec.get('deps', [])]
        objs = LOG.archive(os.path.join(REF, spec.get('source', spec['archive'])), spec.get('exclude', ()))
        _, errs = build(ns, 'lib', objs, deps, os.path.join(ROOT, 'pkg', ns), spec.get('exclude', ()))
    else:
        ns, prog = argv[1], os.path.join(REF, argv[2])
        objs, libs = LOG.program(prog)
        by_arch = {os.path.join(REF, s['archive']): n for n, s in LIBS.items()}
        want = []
        inline = [m for a in libs if LIBS.get(by_arch.get(a), {}).get('inline') for m in LOG.archive(a, LIBS[by_arch[a]].get('exclude', ()))]
        if inline:                     # archives that call back into the program
            extra = pull([o for o in objs if o in LOG.objs], list(dict.fromkeys(inline)))
            objs = objs + [m for m in extra if m not in objs]

        def need(n):
            for d in LIBS[n].get('deps', []):
                need(d)
            if n not in want and not LIBS[n].get('inline'):
                want.append(n)
        for a in libs:
            if a not in by_arch:
                raise SystemExit('%s: unknown archive %s' % (ns, os.path.relpath(a, REF)))
            need(by_arch[a])
        _, errs = build(ns, 'app', objs, [iface(n) for n in want], os.path.join(ROOT, 'apps', ns),
                        frameworks=[b for a, b in zip(LOG.links[prog][1], LOG.links[prog][1][1:]) if a == '-framework'])
    if not quiet:
        emit_runtime()
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
