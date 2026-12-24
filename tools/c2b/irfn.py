"""Blood back end for LLVM IR functions (see irfront.py).

Control flow is rebuilt from the dominator tree: a block with one predecessor is written where the
branch to it stands, a merge block follows the region that reaches it, and a loop header opens a
`while true`. Whatever cannot fall through leaves its region with the same `break`/`jmp` scheme the
C back end uses. Functions that resist (irreducible or very deeply nested) become a block dispatch loop.
"""
import re

from emit import DOUBLE, Fn, Frame, INT, KEYWORDS, PTR, SIZE_COPY, UINT, ULONG, X, bt, ccall, conv, flit, impure, lit, zero
from front import Err, VOID
from irfront import blocks_of

I1 = ('i1',)
T1 = ('i', 1)
MAX_INLINE = 150
MAX_LETS = 330                # Blood nests one resolver level per `let`; larger functions use arrays
MAX_IND = 46


def components(nodes, succ):
    """Strongly connected components that contain a cycle (Tarjan, iterative)."""
    index, low, on, st, out = {}, {}, set(), [], []
    for root in sorted(nodes):
        if root in index:
            continue
        work = [(root, iter(succ[root]))]
        index[root] = low[root] = len(index)
        st.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in nodes:
                    continue
                if w not in index:
                    index[w] = low[w] = len(index)
                    st.append(w)
                    on.add(w)
                    work.append((w, iter(succ[w])))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    c = set()
                    while True:
                        w = st.pop()
                        on.discard(w)
                        c.add(w)
                        if w == v:
                            break
                    if len(c) > 1 or v in succ[v]:
                        out.append(c)
    return out


SIMPLE = re.compile(r'[\w.]+$|r\w+_\[\d+\]$')


class TooDeep(Exception):
    pass


def vt(t):
    """The type a scalar IR value has in Blood: integers are unsigned."""
    k = t[0]
    if k == 'i':
        if t[1] == 1:
            return I1
        n = 8
        while n < t[1]:
            n *= 2
        if n > 64:
            raise Err('IR: %d-bit integer' % t[1])
        return ('int', n, False)
    if k == 'ptr':
        return PTR
    if k == 'float':
        return ('flt', 32)
    if k == 'double':
        return ('flt', 64)
    raise Err('IR: scalar %r' % (t,))


def signed(t):
    return ('int', t[1], True)


def edge_type(t, attrs):
    """Type at a function boundary, where narrow integers follow the C ABI's extension rules."""
    r = vt(t)
    if r == I1:
        return ('bool',)
    return signed(r) if 'signext' in attrs and r[0] == 'int' else r


def to_i1(x):
    if x.t == I1:
        return x
    if x.lit is not None:
        return X('true' if x.lit else 'false', 100, I1, int(bool(x.lit)))
    m = re.match(r'\(if (.*) \{ 1u8 \} else \{ 0u8 \}\)$', x.s)
    if m and '{' not in m.group(1):
        return X('(' + m.group(1) + ')', 100, I1)
    return X('%s != 0' % x.at(37), 36, I1)


def cv(x, to):
    """Like `conv`, for values that may be Blood booleans."""
    if x.t == I1 and to != I1:
        if x.lit is not None:
            return lit(x.lit, to)
        return X('(if %s { %s } else { %s })' % (x.s, lit(1, to).s, lit(0, to).s), 100, to)
    if to == I1:
        return to_i1(x)
    return conv(x, to)


class XP(X):
    """An address remembered as base + constant, so that chains of offsets fold."""
    __slots__ = ('base', 'k')

    def __init__(self, base, k):
        k = (k + (1 << 63)) % (1 << 64) - (1 << 63)
        self.base, self.k = base, k
        if base.lit is not None:
            x = lit(base.lit + k, PTR)
            super().__init__(x.s, x.p, PTR, x.lit)
        elif k == 0:
            super().__init__(base.s, base.p, PTR)
        else:
            super().__init__('%s %s %d' % (base.at(70), '+' if k > 0 else '-', abs(k)), 70, PTR)


def plus(x, k):
    return XP(x.base, x.k + k) if isinstance(x, XP) else XP(x, k)


FCMP = {'oeq': '==', 'ogt': '>', 'oge': '>=', 'olt': '<', 'ole': '<=', 'une': '!='}
FNEG = {'ult': '>=', 'ule': '>', 'ugt': '<=', 'uge': '<'}
ICMP = {'eq': '==', 'ne': '!=', 'gt': '>', 'ge': '>=', 'lt': '<', 'le': '<='}
IOP = {'add': '+', 'sub': '-', 'mul': '*', 'udiv': '/', 'sdiv': '/', 'urem': '%', 'srem': '%', 'shl': '<<', 'lshr': '>>', 'ashr': '>>',
       'and': '&', 'or': '|', 'xor': '^', 'fadd': '+', 'fsub': '-', 'fmul': '*', 'fdiv': '/'}
PURE_OPS = set(IOP) | {'frem', 'fneg', 'freeze', 'icmp', 'fcmp', 'select', 'getelementptr', 'extractvalue', 'insertvalue', 'load', 'phi', 'alloca'} | {
    'trunc', 'zext', 'sext', 'fptrunc', 'fpext', 'fptoui', 'fptosi', 'uitofp', 'sitofp', 'ptrtoint', 'inttoptr', 'bitcast', 'addrspacecast'}
PURE_LLVM = re.compile(r'llvm\.(bswap|smax|smin|umax|umin|fmuladd|fma|ctpop|usub\.sat|uadd\.sat|fabs|floor|ceil|trunc|sqrt|fshl|fshr|ctlz|cttz|abs|ucmp|scmp|'
                       r'copysign|umul\.with|uadd\.with|sadd\.with|usub\.with|ssub\.with|smul\.with|is\.fpclass|eh\.typeid|expect|is\.constant|objectsize|maxnum|minnum|bitreverse)\b')
LIBM = {'llvm.exp10.f64': '__exp10', 'llvm.lround.i64.f64': 'lround', 'llvm.ldexp.f64.i32': 'ldexp', 'llvm.modf.f64': 'modf'}
NOTHING = re.compile(r'llvm\.(lifetime|assume|experimental\.noalias|va_end|prefetch|dbg|donothing|stackrestore|invariant)')


class Clash(Exception):
    """A local took the name of a function or global that its own body mentions."""


class IrFn(Fn):
    def __init__(self, world, unit, f, bname, mode=(), avoid=()):
        super().__init__(world, unit, f, bname)
        self.names |= set(avoid)
        self.avoid, self.mentions = set(avoid), set()
        self.mode = mode
        self.vals = {}
        self.arrays = {}
        self.pending = {}           # folded loads that a later write would invalidate
        self.dry = False
        self.eh = unit.exceptions
        self.regs, self.reg_word, self.held = {}, None, []      # allocas kept as variables; folded values that mention them

    # ---- values -------------------------------------------------------------------------------
    def leaves(self, t):
        return self.ty.leaves(t)

    def agg(self, t):
        return self.ty.real(t)[0] in ('st', 'arr')

    def val(self, ty, v):
        """X of a scalar operand, or the list of its leaves for an aggregate."""
        k = v[0]
        if k == 'loc':
            return self.vals[v[1]]
        if self.agg(ty):
            ls = self.leaves(ty)
            if k == 'zero':
                return [self.val(t, ('zero',)) for _, t in ls]
            if k == 'agg':
                out = []
                for et, e in v[1]:
                    x = self.val(et, e)
                    out += x if isinstance(x, list) else [x]
                return out
            raise Err('IR: aggregate constant')
        t = vt(ty)
        if k == 'zero':
            return X('false', 100, I1, 0) if t == I1 else lit(0, t)
        if k == 'int':
            if t == I1:
                return X('true' if v[1] & 1 else 'false', 100, I1, v[1] & 1)
            return lit(v[1] & ((1 << ty[1]) - 1), t)
        if k == 'fp':
            if v[1] != v[1]:
                return X('std.f64.from_bits(%#x)%s' % (v[2], '' if t[1] == 64 else '.to_f32()'), 100, t)
            return flit(v[1], t)
        return self.w.ir_const(self, ty, v)

    def atom(self, x, hint='x'):
        """A spelling that may be repeated."""
        return x if x.lit is not None or SIMPLE.match(x.s) else self.let(hint, x)

    def let(self, hint, x):
        if self.big and not self.regs:
            h = self.slot(x.t)
            self.line('%s = %s' % (h.s, x.s))
            return h
        n = self.fresh(hint)
        self.line('let %s: %s = %s' % (n, bt(x.t), x.s))
        self.lets += not self.regs           # those sit in the scopes of single handlers
        self.near.add(n)
        return X(n, 100, x.t)

    def slot(self, t):
        a = self.arrays.setdefault(bt(t), [t, 0])
        a[1] += 1
        return X('r%s_[%d]' % (bt(t), a[1] - 1), 100, t)

    def bind(self, name, x, load=False):
        """Give the result of an instruction a home: folded into its only use, or a variable."""
        uses = self.uses.get(name, 0)
        if isinstance(x, list):
            if name in self.cross:
                homes = self.hoist_value(name, [y.t for y in x])
                self.copies(list(zip(homes, x)))
                self.vals[name] = homes
            else:
                self.vals[name] = [self.atom(y, self.pretty(name)) for y in x]
            return
        if self.reg_word and x.lit is None and self.reg_word.search(x.s):
            if name in self.cross or name in self.phi_used:
                h = self.hoist_value(name, [x.t])[0]
                self.line('%s = %s' % (h.s, x.s))
                self.vals[name] = h
                return
            self.held.append(name)
        simple = x.lit is not None or (SIMPLE.match(x.s) and not load)
        away = name in self.cross and x.lit is None and not self.near.isdisjoint(re.findall(r'[A-Za-z_]\w*', x.s))
        if (simple or isinstance(x, XP) and SIMPLE.match(x.base.s) and not load) and not away:
            self.vals[name] = x               # SSA dominance makes repeating `base + constant` safe
            return
        if uses == 1 and name not in self.cross and name not in self.phi_used and len(x.s) < MAX_INLINE:
            self.vals[name] = x
            if load or any(self.vals.get(n) is not None and n in self.pending for n in self.last_ops):
                self.pending[name] = True
            return
        if name in self.cross:
            h = self.hoist_value(name, [x.t])[0]
            self.line('%s = %s' % (h.s, x.bare() if x.t != I1 else x.s))
            self.vals[name] = h
        else:
            self.vals[name] = self.let(self.pretty(name), x)

    def pretty(self, name):
        n = name[1:].strip('"')
        n = re.sub(r'(\.i|\.i\d+|\.\d+|\d+)+$', '', n) if not n.isdigit() else 't' + n
        n = re.sub(r'\W+', '_', n).strip('_')[:28]
        return n if n and not n[0].isdigit() else 'v' + n

    def hoist_value(self, name, ts):
        """Function-level variables for a value used away from its block."""
        if name not in self.homes:
            out = []
            for t in ts:
                if self.big:
                    out.append(self.slot(t))
                else:
                    n = self.fresh(self.pretty(name))
                    self.hoisted.append((n, t))
                    out.append(X(n, 100, t))
            self.homes[name] = out
        return self.homes[name]

    def flush(self):
        """Read every folded load now: something is about to write memory."""
        for name in list(self.pending):
            x = self.vals[name]
            if name not in self.consumed:
                self.vals[name] = self.let(self.pretty(name), x)
        self.pending.clear()

    def find_registers(self):
        cand = {d['def']: d for b in self.order for d in self.blocks[b] if d['op'] == 'alloca' and not self.agg(d['elem'])}
        for b in self.order:
            for d in self.blocks[b]:
                for o in self.operands({k: v for k, v in d.items() if k != 'p'} if d['op'] in ('load', 'store') else d):
                    cand.pop(o, None)
        for name, d in cand.items():
            n = self.fresh(self.pretty(name))
            t = vt(d['elem'])
            self.regs[name] = X(n, 100, t)
            self.hoisted.append((n, t))
        if self.regs:
            self.reg_word = re.compile(r'(?<![\w.])(%s)(?!\w)' % '|'.join(x.s for x in self.regs.values()))

    def set_register(self, h, x):
        """Assign to a variable after saving every folded value that still needs the old one."""
        word = re.compile(r'(?<![\w.])%s(?!\w)' % h.s)
        keep = []
        for name in self.held:
            y = self.vals[name]
            if self.left[name] <= 0:
                continue
            if word.search(y.s):
                self.vals[name] = self.let(self.pretty(name), y)
                self.pending.pop(name, None)
            else:
                keep.append(name)
        self.held = keep
        if x.s != h.s:
            self.line('%s = %s' % (h.s, x.bare() if x.t != I1 else x.s))

    # ---- analysis -----------------------------------------------------------------------------
    @staticmethod
    def graph(entry, succ):
        """Reverse post-order, its numbering, predecessors and immediate dominators."""
        order, seen, st = [], {entry}, [(entry, iter(succ[entry]))]
        while st:
            b, it = st[-1]
            for s in it:
                if s not in seen:
                    seen.add(s)
                    st.append((s, iter(succ[s])))
                    break
            else:
                order.append(b)
                st.pop()
        order.reverse()
        num = {b: i for i, b in enumerate(order)}
        preds = {b: [] for b in order}
        for b in order:
            for s in succ[b]:
                preds[s].append(b)
        idom = {entry: entry}
        change = True
        while change:
            change = False
            for b in order[1:]:
                n = None
                for p in preds[b]:
                    if p in idom:
                        if n is None:
                            n = p
                        else:
                            a, c = p, n
                            while a != c:
                                while num[a] > num[c]:
                                    a = idom[a]
                                while num[c] > num[a]:
                                    c = idom[c]
                            n = a
                if idom.get(b) != n:
                    idom[b] = n
                    change = True
        return order, num, preds, idom

    @staticmethod
    def dominates(num, idom):
        def dom(a, b):
            while num[b] > num[a]:
                b = idom[b]
            return a == b
        return dom

    def single_entries(self, blocks, succ, nodes, entry):
        """Give every cycle with several entries one selector block that all of them go through."""
        work = [nodes]
        while work:
            part = work.pop()
            for scc in components(part, succ):
                heads = sorted({s for b in succ for s in succ[b] if s in scc and b not in scc} | ({entry} & scc))
                if len(heads) == 1:
                    work.append(scc - set(heads))
                    continue
                sel = '%%sel.%d' % len(self.selectors)
                self.selectors[sel] = 'pc%d_' % len(self.selectors)
                self.hoisted.append((self.selectors[sel], INT))
                for b in list(succ):
                    if any(s in heads for s in succ[b]):
                        for k, h in enumerate(heads):
                            if h in succ[b]:
                                self.redirect[b, h] = (sel, k)
                        succ[b] = list(dict.fromkeys(sel if s in heads else s for s in succ[b]))
                succ[sel] = heads
                blocks[sel] = [{'op': 'selector', 'to': heads, 'def': None}]
                work.append(scc)

    def analyse_cfg(self):
        blocks = blocks_of(self.f, self.u)
        entry = next(iter(blocks))
        succ = {b: list(dict.fromkeys(ins[-1]['to'])) for b, ins in blocks.items()}
        self.redirect, self.selectors = {}, {}
        order, num, preds, idom = self.graph(entry, succ)
        self.edges_to = succ
        dom = self.dominates(num, idom)
        if any(num[s] <= num[b] and not dom(s, b) for b in order for s in succ[b]):
            succ = {b: list(succ[b]) for b in order}
            self.single_entries(blocks, succ, set(order), entry)
            order, num, preds, idom = self.graph(entry, succ)
            dom = self.dominates(num, idom)
        loops = {}
        for b in order:
            for s in succ[b]:
                if num[s] <= num[b]:
                    if not dom(s, b):
                        raise Err('IR: irreducible flow left over')
                    loops.setdefault(s, set([s])).add(b)
        for h, body in loops.items():
            todo = [b for b in body if b != h]
            while todo:
                for p in preds[todo.pop()]:
                    if p not in body:
                        body.add(p)
                        todo.append(p)
        self.blocks, self.order, self.num, self.succ, self.preds, self.loops, self.entry = blocks, order, num, succ, preds, loops, entry
        # Where each block goes.
        self.ins, self.outs, self.inline_ok = {}, {}, set()
        fwd = {b: [p for p in preds[b] if num[p] < num[b]] for b in order}
        for b in order[1:]:
            a, inl = idom[b], len(fwd[b]) == 1 and b not in self.selectors
            if 'dispatch' in self.mode:
                if len(preds[b]) == 1 and b not in self.selectors and 'flat' not in self.mode:
                    self.inline_ok.add(b)
                continue
            around = [h for h, body in loops.items() if a in body and b not in body]
            if around:
                h = min(around, key=lambda h: num[h])
                self.outs.setdefault(h, []).append(b)
            elif inl:
                self.inline_ok.add(b)
            else:
                self.ins.setdefault(a, []).append(b)
        for d in (self.ins, self.outs):
            for v in d.values():
                v.sort(key=lambda b: num[b])

    def operands(self, d):
        out = []

        def add(v):
            if isinstance(v, tuple) and v:
                if v[0] == 'loc':
                    out.append(v[1])
                elif v[0] == 'agg':
                    for _, e in v[1]:
                        add(e)
        for k in ('a', 'b', 'c', 'p', 'v', 'fn'):
            if k in d:
                add(d[k])
        for a in d.get('args', ()):
            add(a[1])
        if d.get('n'):
            add(d['n'][1])
        return out

    def analyse_uses(self):
        live = [d for b in self.order for d in self.blocks[b]]
        where = {d['def']: b for b in self.order for d in self.blocks[b] if d['def']}
        need, defs = set(), {d['def']: d for d in live if d['def']}

        def pure(d):
            return d['op'] in PURE_OPS or d['op'] == 'call' and d['fn'][0] == 'glob' and PURE_LLVM.match(d['fn'][1])
        todo = [d for d in live if not pure(d)]
        while todo:                                     # liveness through pure instructions
            d = todo.pop()
            for o in self.operands(d) + [v[1] for v, _ in d.get('in', ()) if v[0] == 'loc']:
                if o in defs and o not in need:
                    need.add(o)
                    todo.append(defs[o]) if pure(defs[o]) else None
        self.uses, self.cross, self.phi_used = {}, set(), set()
        self.dead = {n for n, d in defs.items() if pure(d) and n not in need}
        for b in self.order:
            for d in self.blocks[b]:
                if d['def'] in self.dead:
                    continue
                if d['op'] == 'phi':
                    self.cross.add(d['def'])
                    for v, p in d['in']:
                        if v[0] == 'loc' and p in self.num:
                            self.uses[v[1]] = self.uses.get(v[1], 0) + 1
                            self.phi_used.add(v[1])
                            if where.get(v[1], b) != p:
                                self.cross.add(v[1])
                    continue
                for o in self.operands(d):
                    self.uses[o] = self.uses.get(o, 0) + 1
                    if where.get(o, b) != b:
                        self.cross.add(o)

    # ---- function shell -----------------------------------------------------------------------
    def translate(self):
        try:
            self.analyse_cfg()
        except KeyError as e:
            raise Err('IR: block %s' % e)
        self.analyse_uses()
        dispatch = 'dispatch' in self.mode
        self.big = 'big' in self.mode
        self.homes, self.lets, self.last_ops, self.consumed, self.near = {}, 0, (), set(), set()
        f = self.f
        params = []
        self.ret = f['ret']
        self.ret_agg = self.ret != VOID and self.agg(self.ret)
        pre = []
        for nm, t, at in f['params']:
            hint = self.pretty(nm) if not nm[1:].isdigit() else 'arg' + nm[1:]
            if self.agg(t):
                xs = []
                for _, lt in self.leaves(t):
                    n = self.fresh(hint)
                    params.append('%s: %s' % (n, bt(edge_type(lt, {}))))
                    xs.append(X(n, 100, vt(lt)))
                self.vals[nm] = xs
                continue
            et = edge_type(t, at)
            n = self.fresh(hint)
            params.append('%s: %s' % (n, bt(et)))
            x = X(n, 100, et)
            if et != vt(t):
                m = self.fresh(hint)
                pre.append('let %s: %s = %s' % (m, bt(vt(t)), cv(x, vt(t)).s))
                x = X(m, 100, vt(t))
            self.vals[nm] = x
        if f['variadic']:
            params.append('va_: u64')
        for s in pre:
            self.line(s)
        head = len(self.out)
        if getattr(self.u, 'registers', False):
            self.find_registers()
        self.left = dict(self.uses)
        for b in self.order:                 # frame slots first: phi copies may mention them
            for d in self.blocks[b]:
                if d['def'] in self.regs:
                    self.vals[d['def']] = None
                elif d['op'] == 'alloca' and d['def'] not in self.dead and self.fixed_alloca(d):
                    size, al = self.ty.size_align(d['elem'])
                    n = d['n'][1][1] if d['n'] else 1
                    self.vals[d['def']] = XP(X('fp_', 100, PTR), self.reserve(size * n, min(max(al, d['align']), 16)))
                elif d['op'] == 'phi' and d['def'] not in self.dead:
                    self.vals[d['def']] = self.home_phi(d)
        if dispatch:
            self.emit_blocks()
        else:
            self.dry, keep = True, len(self.out)
            self.tree(self.entry, frozenset())
            self.dry = False
            del self.out[keep:]
            self.frames, self.jids, self.uses_jmp = [], {}, False
            self.tree(self.entry, frozenset())
        n = (self.frame_size + 15) // 16 * 16
        need = n > 0 or self.uses_alloca
        rt_ = self.ret_text()
        prologue = []
        if need:
            prologue.append('    let fp_: u64 = rt.enter(%d)' % n)
        if self.uses_jmp:
            prologue.append('    let jmp: i32 = 0')
        for name, t in self.hoisted:
            prologue.append('    let %s: %s = %s' % (name, bt(t), zero(t)))
        for b, (t, count) in self.arrays.items():
            prologue.append('    let r%s_: [%s; %d] = [%s; %d]' % (b, b, count, zero(t), count))
        if len(self.hoisted) + self.lets > MAX_LETS:
            raise TooDeep('big')
        clash = (self.names - self.avoid) & self.mentions
        if clash:
            raise Clash(clash)
        final = []
        for ln in prologue + self.out:
            if '\x01' in ln:
                if need:
                    final.append(ln.replace('\x01', 'rt.leave(fp_, %d)' % n))
                continue
            final.append(ln)
        if self.ret != VOID and not final[-1].startswith('    return'):
            final.append('    return ' + self.ret_zero())
        sig = 'pub fn %s(%s)%s needs { rt.M }' % (self.bname, ', '.join(params), rt_)
        return ['@overflow(wrap)', sig + ' {'] + final + ['}']

    def fixed_alloca(self, d):
        return not d['n'] or d['n'][1][0] == 'int'

    def ret_leaves(self):
        return [edge_type(t, {}) for _, t in self.leaves(self.ret)]

    def ret_text(self):
        if self.ret == VOID:
            return ''
        if self.ret_agg:
            return ' -> rt.' + self.w.struct_ret(self.ret_leaves())
        return ' -> ' + bt(edge_type(self.ret, self.f['rattrs']))

    def ret_zero(self):
        if self.ret_agg:
            ts = self.ret_leaves()
            return 'rt.%s { %s }' % (self.w.struct_ret(ts), ', '.join('f%d: %s' % (i, zero(t)) for i, t in enumerate(ts)))
        return zero(edge_type(self.ret, {}))

    def home_phi(self, d):
        ts = [vt(t) for _, t in self.leaves(d['ty'])] if self.agg(d['ty']) else [vt(d['ty'])]
        hs = self.hoist_value(d['def'], ts)
        return hs if self.agg(d['ty']) else hs[0]

    # ---- control flow -------------------------------------------------------------------------
    def jump(self, T, ft, pending=False):
        """Returns whether control falls through to `T`."""
        if T in ft:
            if pending:
                self.line('jmp = 0')
            return True
        if self.dispatching:
            self.line('pc_ = %d' % self.pcs[T])
            self.line('continue')
            return False
        if self.dry and not any(T in f.brk or T in f.cont for f in self.frames):
            self.wrap.add(T)
            return False
        super().jump(T, ft, pending)
        return False

    dispatching = False

    def nest(self, core, ys, ft):
        if not ys:
            return core(ft)
        y = ys[-1]
        T = frozenset([y])
        if y in self.wrap:
            self.once(Frame(brk=T), lambda: self.nest(core, ys[:-1], T), T)
        else:
            self.nest(core, ys[:-1], T)
        return self.tree(y, ft)

    def tree(self, b, ft):
        if self.ind > MAX_IND:
            raise TooDeep('flat' if self.dispatching else 'dispatch')

        def core(ft2):
            if b not in self.loops:
                return self.nest(lambda f3: self.body(b, f3), self.ins.get(b, []), ft2)
            self.line('while true {')
            self.ind += 1
            fr = Frame(brk=ft2, cont=[b])
            self.frames.append(fr)
            self.nest(lambda f3: self.body(b, f3), self.ins.get(b, []), frozenset([b]))
            self.frames.pop()
            self.ind -= 1
            self.line('}')
            self.after(fr, ft2)
            return True
        return self.nest(core, self.outs.get(b, []), ft)

    def body(self, b, ft):
        ins = self.blocks[b]
        if not self.dry:
            for d in ins[:-1]:
                self.inst(d)
        return self.term(b, ins[-1], ft)

    def edge(self, b, s, ft):
        if not self.dry:
            pairs = []
            for d in self.blocks[s]:
                if d['op'] != 'phi':
                    break
                if d['def'] in self.dead:
                    continue
                v = next((v for v, p in d['in'] if p == b), None)
                if v is None:              # coming from a selector, which leaves the copies to its callers
                    break
                to, x = self.homes[d['def']], self.val(d['ty'], v)
                if v != ('zero',) or True:
                    pairs += list(zip(to, x if isinstance(x, list) else [x]))
            self.copies(pairs)
        if (b, s) in self.redirect:
            s, k = self.redirect[b, s]
            self.line('%s = %d' % (self.selectors[s], k))
        if s in self.inline_ok and self.num[s] > self.num[b]:       # a back edge never re-enters its header
            return self.tree(s, ft)
        return self.jump(s, ft)

    def copies(self, pairs):
        """Assign in parallel."""
        pairs = [(a, x) for a, x in pairs if a.s != x.s]
        done = []
        for i, (a, x) in enumerate(pairs):
            word = re.compile(r'(?<![\w.])%s(?![\w])' % re.escape(a.s))
            if any(word.search(y.s) for _, y in pairs[i + 1:]):
                done.append((a, self.let('next', x)))
            else:
                done.append((a, x))
        # Values that were read into temporaries are written last, after everything that reads the old ones.
        for late in (False, True):
            for (a, x), (_, orig) in zip(done, pairs):
                if (x is not orig) == late:
                    self.line('%s = %s' % (a.s, x.bare() if x.t != I1 else x.s))

    def weight(self, b, s):
        if s not in self.inline_ok or self.num[s] <= self.num[b]:
            return 0
        if s not in self.sizes:
            self.sizes[s] = 1 + sum(self.weight(s, x) for x in self.succ[s])
        return self.sizes[s]

    sizes = None

    def two_way(self, b, c, A, B, ft):
        if self.sizes is None:
            self.sizes = {}
        if self.weight(b, B) < self.weight(b, A):
            A, B, c = B, A, self.negate(c)
        i0 = len(self.out)
        self.line('if %s {' % c.s)
        self.ind += 1
        r = self.edge(b, A, ft)
        self.ind -= 1
        if not r:
            self.line('}')
            return self.edge(b, B, ft)
        if len(self.out) == i0 + 1 and not self.dry:
            self.out.pop()
            self.line('if %s {' % self.negate(c).s)
            i1 = i0
        else:
            i1 = len(self.out)
            self.line('} else {')
        self.ind += 1
        self.edge(b, B, ft)
        self.ind -= 1
        if len(self.out) == i1 + 1 and not self.dry:
            self.out.pop()
            if i1 == i0:
                return True
        self.line('}')
        return True

    def negate(self, c):
        m = re.match(r'([^&|{}<>=!]+) (==|!=) ([^&|{}<>=!]+)$', c.s)
        if m:
            return X('%s %s %s' % (m.group(1), '!=' if m.group(2) == '==' else '==', m.group(3)), c.p, I1)
        if c.lit is not None:
            return X('false' if c.lit else 'true', 100, I1, 1 - c.lit)
        if re.match(r'!\w+$', c.s):
            return X(c.s[1:], 100, I1)
        if c.s.startswith('!('):
            depth = 0
            for i, ch in enumerate(c.s):
                depth += (ch == '(') - (ch == ')')
                if ch == ')' and depth == 0:
                    if i == len(c.s) - 1:
                        return X(c.s[1:], 100, I1)
                    break
        return X('!' + c.at(95), 90, I1)

    def term(self, b, d, ft):
        op = d['op']
        if not self.dry:
            self.last_ops = self.operands(d)
            self.consumed = set(self.last_ops)
            self.held = []
            if op != 'invoke':
                self.pending.clear()            # whatever was folded has its only use right here
        if op == 'br':
            if len(set(d['to'])) == 1:
                return self.edge(b, d['to'][0], ft)
            c = X('c', 100, I1) if self.dry else self.val(T1, d['c'])
            return self.two_way(b, c, d['to'][0], d['to'][1], ft)
        if op == 'switch':
            return self.switch_ir(b, d, ft)
        if op == 'selector':
            self.line('match %s {' % self.selectors[b])
            self.ind += 1
            falls = False
            for k, s in enumerate(d['to']):
                self.line('%s => {' % (k if k < len(d['to']) - 1 else '_'))
                self.ind += 1
                falls |= bool(self.edge(b, s, ft))
                self.ind -= 1
                self.line('}')
            self.ind -= 1
            self.line('}')
            return falls
        if op == 'invoke':
            if not self.dry:
                self.call(d)
                self.pending.clear()
            else:
                d['nounwind'] = not self.eh or self.nounwind(d)
            if d['nounwind']:
                return self.edge(b, d['to'][0], ft)
            return self.two_way(b, X('rt.thrown()', 100, I1), d['to'][1], d['to'][0], ft)
        if op == 'ret':
            if not self.dry:
                self.emit_ret(d)
            return False
        if op == 'unreachable':
            if not self.dry:
                last = self.blocks[b][-2] if len(self.blocks[b]) > 1 else None
                if not (last and last['op'] == 'call' and last.get('threw')):
                    self.line('rt.unreachable()')
                self.leave_return()
            return False
        if op == 'resume':
            if not self.dry:
                x = self.val(d['ty'], d['a'])
                self.line('rt.resume(%s)' % x[0].s)
                self.leave_return()
            return False
        raise Err('IR: terminator ' + op)

    def leave_return(self):
        self.line('\x01')
        self.line('return' if self.ret == VOID else 'return ' + self.ret_zero())

    def emit_ret(self, d):
        if d['a'] is None:
            self.line('\x01')
            self.line('return')
            return
        x = self.val(d['ty'], d['a'])
        if self.ret_agg:
            ts = self.ret_leaves()
            s = 'rt.%s { %s }' % (self.w.struct_ret(ts), ', '.join('f%d: %s' % (i, cv(y, t).s) for i, (y, t) in enumerate(zip(x, ts))))
            simple = all(SIMPLE.match(y.s) or y.lit is not None for y in x)
        else:
            y = cv(x, edge_type(self.ret, self.f['rattrs']))
            s, simple = y.s, y.lit is not None or re.match(r'\w+$', y.s)
        if not simple and (self.frame_size or self.uses_alloca):
            n = self.fresh('result')
            self.line('let %s:%s = %s' % (n, self.ret_text()[3:], s))
            s = n
        self.line('\x01')
        self.line('return ' + s)

    def switch_ir(self, b, d, ft):
        groups = {}
        for v, s in d['cases']:
            groups.setdefault(s, []).append(v)
        groups.pop(d['default'], None)
        x = X('s', 100, UINT) if self.dry else self.val(d['ty'], d['a'])
        if x.t == I1:
            x = cv(x, ('int', 8, False))
        self.line('match %s {' % x.s)
        self.ind += 1
        falls = False
        for s, vals in list(groups.items()) + [(d['default'], None)]:
            pat = '_' if vals is None else ' | '.join(lit(v & ((1 << d['ty'][1]) - 1), x.t).s for v in vals)
            self.line('%s => {' % pat)
            self.ind += 1
            falls |= bool(self.edge(b, s, ft))
            self.ind -= 1
            self.line('}')
        self.ind -= 1
        self.line('}')
        return falls

    def emit_blocks(self):
        """Fallback: one dispatch loop over the blocks that have several predecessors."""
        self.dispatching = True
        heads = [b for b in self.order if b not in self.inline_ok]
        self.pcs = {b: i for i, b in enumerate(heads)}
        self.w.note_dispatch(self)
        self.line('let pc_: i32 = 0')
        self.line('while true {')
        self.line('    match pc_ {')
        self.ind += 2
        self.loops, self.ins, self.outs = {}, {}, {}
        for b in heads:
            self.line('%s => {' % (self.pcs[b] if b != heads[-1] or len(heads) == 1 else '_'))
            self.ind += 1
            self.tree(b, frozenset())
            self.ind -= 1
            self.line('}')
        if len(heads) == 1:
            self.line('_ => {}')
        self.ind -= 2
        self.line('    }')
        self.line('}')

    # ---- instructions -------------------------------------------------------------------------
    def inst(self, d):
        op, name = d['op'], d['def']
        if op == 'phi' or name in self.dead or op == 'fence':
            return
        self.last_ops = self.operands(d)
        self.consumed = set(self.last_ops)
        if self.regs:
            for o in self.last_ops:
                self.left[o] = self.left.get(o, 0) - 1
            if op == 'alloca' and name in self.regs:
                return
            r = self.regs.get(d['p'][1]) if op in ('load', 'store') else None
            if r is not None:
                if op == 'load':
                    self.bind(name, r)
                else:
                    self.set_register(r, self.val(d['ty'], d['v']))
                return
        if op == 'store':
            a = self.val(('ptr',), d['p'])
            v = self.val(d['ty'], d['v'])
            self.flush()
            if isinstance(v, list):
                a = self.atom(a, 'at')
                v = [self.atom(x, 'v') for x in v]
                for (o, t), x in zip(self.leaves(d['ty']), v):
                    self.put(plus(a, o), t, x)
            else:
                self.put(a, d['ty'], v)
        elif op in ('call',):
            self.call(d)
        elif op == 'alloca':
            if not self.fixed_alloca(d):
                self.uses_alloca = True
                n = cv(self.val(*d['n']), ULONG)
                size = self.ty.size(d['elem'])
                self.flush()
                h = self.hoist_value(name, [PTR])[0]
                self.line('%s = rt.stack_alloc(%s)' % (h.s, n.s if size == 1 else '%s * %d' % (n.at(80), size)))
                self.vals[name] = h
        elif op == 'landingpad':
            self.landingpad(d)
        elif op in ('atomicrmw', 'cmpxchg', 'va_arg'):
            getattr(self, 'op_' + op)(d)
        else:
            x = getattr(self, 'op_' + op, None)
            x = x(d) if x else self.binary(d) if op in IOP else self.cast(d)
            self.bind(name, x, op == 'load')
        for n in self.last_ops:
            self.pending.pop(n, None)

    def put(self, a, t, x):
        if t[0] == 'i' and t[1] not in (1, 8, 16, 32, 64):
            n = (t[1] + 7) // 8
            x, a, o = self.atom(x, 'v'), self.atom(a, 'at'), 0
            for w in (4, 2, 1):
                if n & w:
                    p = X('%s >> %d' % (x.at(60), 8 * o), 60, x.t) if o else x
                    ut = ('int', 8 * w, False)
                    self.line('rt.wr_u%d(%s, %s)' % (8 * w, plus(a, o).s, conv(p, ut).s))
                    o += w
            return
        et = edge_type(t, {})
        self.line('rt.wr_%s(%s, %s)' % (bt(et), a.s, cv(x, et).bare()))

    def get(self, a, t):
        if t[0] == 'i' and t[1] not in (1, 8, 16, 32, 64):
            n, o, ps, vt_ = (t[1] + 7) // 8, 0, [], vt(t)
            for w in (4, 2, 1):
                if n & w:
                    r = conv(X('rt.rd_u%d(%s)' % (8 * w, plus(a, o).s), 100, ('int', 8 * w, False)), vt_)
                    ps.append('(%s << %d)' % (r.s, 8 * o) if o else r.s)
                    o += w
            return X(' | '.join(ps), 40 if len(ps) > 1 else 100, vt_)
        et = edge_type(t, {})
        return cv(X('rt.rd_%s(%s)' % (bt(et), a.s), 100, et), vt(t))

    def op_load(self, d):
        a = self.val(('ptr',), d['p'])
        if self.agg(d['ty']):
            a = self.atom(a, 'at')
            return [self.get(plus(a, o), t) for o, t in self.leaves(d['ty'])]
        return self.get(a, d['ty'])

    def binary(self, d):
        op, t = d['op'], vt(d['ty'])
        a, b = self.val(d['ty'], d['a']), self.val(d['ty'], d['b'])
        n = d['ty'][1] if d['ty'][0] == 'i' else 0
        if t == I1:
            return self.logic(op, a, b)
        full = (1 << n) - 1 if n else 0
        if op == 'xor' and b.lit == full:
            r = X('~' + a.at(95), 90, t)
            return r if n == t[1] else X('%s & %d' % (r.s, full), 50, t)
        if op in ('sdiv', 'srem', 'ashr'):
            if n != t[1]:
                raise Err('IR: signed %d-bit arithmetic' % n)
            s = signed(t)
            return conv(self.arith(IOP[op], conv(a, s), conv(b, t if op == 'ashr' else s), s), t)
        o = IOP[op]
        if op == 'add' and b.lit is not None and b.lit > full >> 1:
            o, b = '-', lit(full + 1 - b.lit, t)
        if n and op == 'or' and a.lit is None and b.lit is None:
            pass
        r = self.arith(o, a, b, t)
        if n and n != t[1] and op in ('add', 'sub', 'mul', 'shl'):
            r = X('%s & %d' % (r.at(51), full), 50, t)
        return r

    def logic(self, op, a, b):
        for x, y in ((a, b), (b, a)):
            if x.lit is not None:
                if op == 'and':
                    return y if x.lit else x
                if op == 'or':
                    return x if x.lit else y
                if op == 'xor':
                    return self.negate(y) if x.lit else y
        if op in ('and', 'mul'):
            return X('%s && %s' % (a.at(31), b.at(31)), 30, I1)
        if op == 'or':
            return X('%s || %s' % (a.at(26), b.at(26)), 25, I1)
        if op in ('xor', 'add', 'sub'):
            return X('%s != %s' % (a.at(37), b.at(37)), 36, I1)
        raise Err('IR: i1 ' + op)

    def op_frem(self, d):
        t = vt(d['ty'])
        return X('rt.C.%s(%s, %s)' % (self.w.ext('fmod' if t[1] == 64 else 'fmodf', t, (t, t)), self.val(d['ty'], d['a']).s, self.val(d['ty'], d['b']).s), 100, t)

    def op_fneg(self, d):
        x = self.val(d['ty'], d['a'])
        return X('-' + x.at(95), 90, x.t)

    def op_freeze(self, d):
        return self.val(d['ty'], d['a'])

    def compare(self, a, op, b):
        if a.lit is not None and b.lit is None:
            a, b = b, a
            op = {'<': '>', '>': '<', '<=': '>=', '>=': '<='}.get(op, op)
        return X('%s %s %s' % (a.at(41), op, b.bare() if b.lit is not None and a.lit is None and b.p != 70 else b.at(41)), 36, I1)

    def op_icmp(self, d):
        a, b, p = self.val(d['from'], d['a']), self.val(d['from'], d['b']), d['pred']
        if a.t == I1:
            if p in ('eq', 'ne'):
                r = self.logic('xor', a, b)
                return r if p == 'ne' else self.negate(r)
            a, b = cv(a, ('int', 8, False)), cv(b, ('int', 8, False))
        if p[0] == 's' and len(p) == 3:
            n = d['from'][1]
            s = signed(a.t)
            if n != a.t[1]:
                raise Err('IR: signed %d-bit comparison' % n)
            a, b = conv(a, s), conv(b, s)
        return self.compare(a, ICMP[p[-2:]], b)

    def op_fcmp(self, d):
        a, b, p = self.val(d['from'], d['a']), self.val(d['from'], d['b']), d['pred']
        if p in FCMP:
            return X('%s %s %s' % (a.at(41), FCMP[p], b.at(41)), 36, I1)
        if p in FNEG:
            return X('!(%s %s %s)' % (a.at(41), FNEG[p], b.at(41)), 90, I1)
        if p in ('true', 'false'):
            return X(p, 100, I1, int(p == 'true'))
        a, b = self.atom(a), self.atom(b)
        if p in ('uno', 'ord'):
            r = X('%s != %s || %s != %s' % (a.at(41), a.at(41), b.at(41), b.at(41)), 25, I1) if b.lit is None else X('%s != %s' % (a.at(41), a.at(41)), 36, I1)
            return r if p == 'uno' else self.negate(X('(' + r.s + ')', 100, I1))
        r = X('(%s < %s || %s > %s)' % (a.at(41), b.at(41), a.at(41), b.at(41)), 100, I1)       # one
        return r if p == 'one' else self.negate(r)

    def op_select(self, d):
        c = self.val(T1, d['c'])
        a, b = self.val(d['ty'], d['a']), self.val(d['ty'], d['b'])
        if isinstance(a, list):
            c = self.atom(c, 'c')
            return [self.pick(c, x, y) for x, y in zip(a, b)]
        if a.t == I1:
            if b.lit == 0:
                return self.logic('and', c, a)
            if a.lit == 1:
                return self.logic('or', c, b)
            if a.lit == 0:
                return self.logic('and', self.negate(c), b)
            if b.lit == 1:
                return self.logic('or', self.negate(c), a)
        return self.pick(c, a, b)

    @staticmethod
    def pick(c, a, b):
        return X('(if %s { %s } else { %s })' % (c.s, a.s, b.s), 100, a.t)

    def cast(self, d):
        op, f, t = d['op'], d['from'], d['ty']
        x, to = self.val(f, d['a']), vt(t)
        if op in ('ptrtoint', 'inttoptr', 'bitcast', 'addrspacecast'):
            if x.t[0] == 'flt' and to[0] != 'flt':
                return conv(X('%s.to_bits()' % x.at(95), 100, ('int', x.t[1], False)), to)
            if to[0] == 'flt' and x.t[0] != 'flt':
                return X('std.f%d.from_bits(%s)' % (to[1], x.s), 100, to)
            return cv(x, to)
        if op == 'trunc':
            if to == I1:
                return X('%s & 1 != 0' % x.at(50), 36, I1) if x.lit is None else X('true' if x.lit & 1 else 'false', 100, I1, x.lit & 1)
            r = conv(x, to)
            return r if t[1] == to[1] else X('%s & %d' % (r.at(50), (1 << t[1]) - 1), 50, to)
        if op == 'zext':
            return cv(x, to)
        if op == 'sext':
            if x.t == I1:
                return X('(if %s { %s } else { %s })' % (x.s, lit(-1, to).s, lit(0, to).s), 100, to)
            if f[1] != x.t[1]:
                k = x.t[1] - f[1]
                x = X('((%s << %d).to_i%d() >> %d)' % (x.at(60), k, x.t[1], k), 100, signed(x.t))
            else:
                x = conv(x, signed(x.t))
            return conv(conv(x, signed(to)), to)
        if op == 'sitofp':
            return conv(conv(x, signed(x.t)), to) if x.t != I1 else X('(if %s { -1.0f%d } else { 0.0f%d })' % (x.s, to[1], to[1]), 100, to)
        if op == 'uitofp':
            return conv(cv(x, UINT if x.t == I1 else x.t), to)
        if op == 'fptosi':
            s = signed(to) if to[1] >= 32 else INT
            return conv(X('%s.to_i%d()' % (x.at(95), s[1]), 100, s), to)
        if op == 'fptoui':
            u = to if to != I1 and to[1] >= 32 else UINT
            return cv(X('%s.to_u%d()' % (x.at(95), u[1]), 100, u), to)
        if op in ('fptrunc', 'fpext'):
            return X('%s.to_f%d()' % (x.at(95), to[1]), 100, to)
        raise Err('IR: cast ' + op)

    def op_getelementptr(self, d):
        return self.gep(self.val(*d['args'][0]), d['src'], [(t, self.val(t, v)) for t, v in d['args'][1:]])

    def gep(self, a, src, idx):
        k, terms, t = 0, [], ('arr', 0, src)
        for it, x in idx:
            r = self.ty.real(t)
            if r[0] == 'st':
                o, t = self.ty.offset(r, x.lit or 0)
                k += o
                continue
            t = r[2]
            size = self.ty.size(t)
            if x.lit is not None:
                v = x.lit
                bits = x.t[1]
                k += size * (v - (1 << bits) if v >> (bits - 1) else v)
                continue
            if x.t[1] < 64:
                x = conv(conv(conv(x, signed(x.t)), ('int', 64, True)), ULONG)
            m = re.match(r'(.*) - (\d+)$', x.s) if x.p == 70 else None
            if m and size > 1 and x.t[1] == 64 and '{' not in m.group(1) and m.group(1).count('(') == m.group(1).count(')'):
                k -= size * int(m.group(2))
                x = X(m.group(1), 70, x.t)
            terms.append(x.at(70) if size == 1 else '%s * %d' % (x.at(80), size))
        if not terms:
            return plus(a, k)
        if isinstance(a, XP) and a.base.lit is None:
            a, k = a.base, k + a.k
        return plus(X(' + '.join([a.at(70)] + terms), 70, PTR), k)

    def span(self, t, idx):
        """Leaf range [lo, hi) of a member of an aggregate."""
        lo = 0
        for i in idx:
            r = self.ty.real(t)
            for j in range(i):
                lo += len(self.leaves(r[2] if r[0] == 'arr' else r[2][j]))
            t = r[2] if r[0] == 'arr' else r[2][i]
        return lo, lo + len(self.leaves(t)), t

    def op_extractvalue(self, d):
        lo, hi, t = self.span(d['from'], d['idx'])
        x = self.val(d['from'], d['a'])[lo:hi]
        return x if self.agg(t) else x[0]

    def op_insertvalue(self, d):
        lo, hi, _ = self.span(d['ty'], d['idx'])
        x, v = list(self.val(d['ty'], d['a'])), self.val(d['ety'], d['v'])
        x[lo:hi] = v if isinstance(v, list) else [v]
        return x

    # ---- memory with effects ------------------------------------------------------------------
    def op_atomicrmw(self, d):
        a, v, t = self.val(('ptr',), d['p']), self.val(d['ty'], d['v']), vt(d['ty'])
        self.flush()
        a, v = self.atom(a, 'at'), self.atom(v, 'v')
        o, r = self.let('old', self.get(a, d['ty'])), d['rmw']
        if r == 'xchg':
            n = v
        elif r in ('add', 'sub', 'and', 'or', 'xor'):
            n = self.arith(IOP[r], o, v, t)
        elif r in ('umax', 'umin'):
            n = self.pick(X('%s %s %s' % (o.s, '>' if r == 'umax' else '<', v.s), 36, I1), o, v)
        else:
            raise Err('IR: atomicrmw ' + r)
        self.put(a, d['ty'], n)
        self.uses[d['def']] = self.uses.get(d['def'], 0)
        if self.uses[d['def']]:
            self.bind(d['def'], o)

    def op_cmpxchg(self, d):
        a, want, new = self.val(('ptr',), d['p']), self.val(d['ety'], d['a']), self.val(d['ety'], d['v'])
        self.flush()
        a, want, new = self.atom(a, 'at'), self.atom(want, 'want'), self.atom(new, 'v')
        old = self.atom(self.get(a, d['ety']), 'old')
        same = self.atom(self.compare(old, '==', want), 'same')
        self.line('if %s {' % same.s)
        self.ind += 1
        self.put(a, d['ety'], new)
        self.ind -= 1
        self.line('}')
        if self.uses.get(d['def']):
            self.bind(d['def'], [old, same])

    def op_va_arg(self, d):
        ap = self.val(('ptr',), d['p'])
        self.flush()
        ap = self.atom(ap, 'ap')
        at = self.atom(X('rt.rd_u64(%s)' % ap.s, 100, PTR), 'at')
        self.line('rt.wr_u64(%s, %s + 8)' % (ap.s, at.s))
        t = d['ty']
        self.bind(d['def'], self.atom(self.get(at, t), 'arg'))

    # ---- calls --------------------------------------------------------------------------------
    def nounwind(self, d):
        g = set()
        for x in d['groups']:
            g |= self.u.groups.get(x, set())
        if 'nounwind' in g:
            return True
        if d['fn'][0] == 'glob':
            h = self.u.funcs.get(d['fn'][1]) or self.u.decls.get(d['fn'][1])
            return bool(h and h['nounwind'])
        return False

    def result(self, d, s, t):
        """Bind a call's result; calls are never folded into later expressions."""
        n = d['def']
        if t is None:
            self.line(s)
        elif n is None or not self.uses.get(n):
            self.line('{ let _ = %s }' % s)
        else:
            x = cv(X(s, 100, t), vt(d['ty'])) if t != vt(d['ty']) else X(s, 100, t)
            if n in self.cross:
                h = self.hoist_value(n, [x.t])[0]
                self.line('%s = %s' % (h.s, x.s))
                self.vals[n] = h
            else:
                self.vals[n] = self.let(self.pretty(n), x)

    def result_agg(self, d, call, name):
        n = d['def']
        ts = [vt(t) for _, t in self.leaves(d['ty'])]
        if n is None or not self.uses.get(n):
            self.line('{ let _ = %s }' % call)
            return
        r = self.fresh('pair')
        self.line('let %s: rt.%s = %s' % (r, name, call))
        self.lets += 1
        self.near.add(r)
        xs = [cv(X('%s.f%d' % (r, i), 99, edge_type(t, {})), vt(t)) for i, (_, t) in enumerate(self.leaves(d['ty']))]
        if n in self.cross:
            hs = self.hoist_value(n, ts)
            for h, x in zip(hs, xs):
                self.line('%s = %s' % (h.s, x.s))
            self.vals[n] = hs
        else:
            self.vals[n] = [X(x.s, x.p, x.t) for x in xs]

    def call(self, d):
        d['nounwind'] = not self.eh or self.nounwind(d)
        fn = d['fn']
        name = self.w.ir_alias(self.u, fn[1]) if fn[0] == 'glob' else None
        if name and name.startswith('llvm.'):
            d['nounwind'] = True
            return self.intrinsic(d, name)
        args = []
        for t, v, at in d['args']:
            args.append((t, self.val(t, v), at))
        fp = self.val(('ptr',), fn) if name is None else None
        self.flush()
        if name in ('__cxa_throw', '__cxa_begin_catch', '__cxa_end_catch', '__cxa_rethrow', '__cxa_allocate_exception', '__cxa_free_exception',
                    '__cxa_get_exception_ptr'):
            s = 'rt.%s(%s)' % (name[6:], ', '.join(x.s for _, x, _ in args))
            self.result(d, s, None if d['ty'] == VOID else PTR)
            if name in ('__cxa_throw', '__cxa_rethrow'):
                d['threw'] = True
        else:
            self.plain_call(d, name, fp, args)
        if not d['nounwind'] and d['op'] == 'call' and not (d.get('threw')):
            self.line('if rt.thrown() {')
            self.ind += 1
            self.leave_return()
            self.ind -= 1
            self.line('}')

    def plain_call(self, d, name, fp, args):
        ret = d['ty']
        sym = self.w.ir_callee(self, name) if name else None
        if sym and not sym.ir and not sym.libc:
            return self.call_c(d, sym, args)
        fixed = args
        fnty = d['fnty']
        variadic = sym.type[3] if sym and not sym.libc else fnty is not None and fnty[3]
        pre, extra = [], []
        if variadic:
            n = len(sym.type[2]) if sym and not sym.libc else len(fnty[2])
            fixed, rest = args[:n], args[n:]
            if sym and sym.libc:
                extra = [(PTR if t[0] == 'ptr' else edge_type(t, a), x) for t, x, a in rest]
            else:
                flat = [y for t, x, a in rest for y in (x if isinstance(x, list) else [x])]
                pre, va = self.pack_varargs([cv(y, ULONG) if y.t == I1 else y for y in flat])
                extra = [(PTR, va)]
        for s in pre:
            self.line(s)
        ps, xs = [], []
        for t, x, at in fixed:
            if isinstance(x, list):
                for (_, lt), y in zip(self.leaves(t), x):
                    ps.append(edge_type(lt, {}))
                    xs.append(cv(y, ps[-1]))
            else:
                ps.append(edge_type(t, at))
                xs.append(cv(x, ps[-1]))
        big = None                       # returned through x8 by code we did not translate
        if sym and sym.libc or fp is not None:
            st = [i for i, (t, _, a) in enumerate(fixed) if 'sret' in a]
            if st and (sym or 'fpos' in str(fixed[st[0]][2]['sret'])):
                big = self.ty.size(fixed[st[0]][2]['sret'])
                dst = xs[0]
                ps, xs = ps[1:], xs[1:]
        agg = ret != VOID and self.agg(ret)
        if big:
            rn = self.w.struct_ret([ULONG] * ((big + 7) // 8), True)
            rt_ = ('struct', rn)
        elif agg:
            rn = self.w.struct_ret([edge_type(t, {}) for _, t in self.leaves(ret)])
            rt_ = ('struct', rn)
        else:
            rt_ = VOID if ret == VOID else edge_type(ret, d['rattr'])
        if fp is not None:
            op = self.w.indirect(rt_, ps + [t for t, _ in extra])
            s = 'rt.I.%s(%s)' % (op, ', '.join([fp.s] + [x.s for x in xs] + [x.s for _, x in extra]))
        elif sym.libc:
            op = self.w.ext(name, rt_, tuple(ps), tuple(t for t, _ in extra))
            s = ccall('rt.C.' + op, ps + [t for t, _ in extra], xs + [x for _, x in extra], rt_ if rt_[0] == 'ptr' else VOID)
        else:
            s = '%s(%s)' % (sym.call, ', '.join([x.bare() if x.t[0] != 'flt' else x.s for x in xs] + [x.s for _, x in extra]))
        if big:
            self.line('rt.put_%s(%s, %s)' % (rn.lower(), dst.s, s))
        elif agg:
            self.result_agg(d, s, rn)
        else:
            self.result(d, s, None if ret == VOID else rt_)

    def call_c(self, d, sym, args):
        """Call a function that was translated from C, whose records travel by address."""
        ft = sym.type
        xs, i, tail = [], 0, None
        ret = ft[1]
        if ret[0] == 'rec':
            if d['args'] and 'sret' in d['args'][0][2]:
                xs.append(args[0][1])
                i = 1
            else:
                tail = self.fpa(self.reserve(max(self.w.rec_size(sym, ret), 16), 16))
                xs.append(tail)
        for p in ft[2] or ():
            t, x, at = args[i]
            i += 1
            if p[0] == 'rec':
                if t == ('ptr',):
                    xs.append(x)
                    continue
                size = self.w.rec_size(sym, p)
                tmp = self.fpa(self.reserve(max(size, 16), 16))
                got = list(zip(self.leaves(t), x)) if isinstance(x, list) else [((0, t), x)]
                for (o, lt), y in got:
                    self.put(plus(tmp, o), lt, y)
                xs.append(tmp)
            else:
                xs.append(cv(x, p))
        if ft[3]:
            pre, va = self.pack_varargs([y for _, x, _ in args[i:] for y in (x if isinstance(x, list) else [x])])
            for s in pre:
                self.line(s)
            xs.append(va)
        elif ft[2] is None:
            xs += [x for _, x, _ in args[i:]]
        s = '%s(%s)' % (sym.call, ', '.join(x.bare() for x in xs))
        if tail is not None:
            self.line(s)
            if d['def'] and self.uses.get(d['def']):
                t = d['ty']
                r = [self.get(plus(tail, o), lt) for o, lt in self.leaves(t)] if self.agg(t) else self.get(tail, t)
                self.bind(d['def'], r if isinstance(r, list) else self.atom(r, 'r'))
            return
        self.result(d, s, None if ret in (VOID,) or ret[0] == 'rec' else ret)

    # ---- intrinsics ---------------------------------------------------------------------------
    def intrinsic(self, d, name):
        if NOTHING.match(name):
            return
        if name.startswith('llvm.va_start'):
            a = self.val(*d['args'][0][:2])
            self.flush()
            self.line('rt.wr_u64(%s, va_)' % a.s)
            return
        ty = d['ty']
        xs = [self.val(t, v) for t, v, _ in d['args']]
        k = name.split('.')[1]
        if k in ('memcpy', 'memmove', 'memset', 'experimental', 'va_copy', 'trap', 'stacksave'):
            self.flush()
            return self.mem_intrinsic(d, name, k, xs)
        r = self.pure_intrinsic(name, k, ty, xs)
        if r is None:
            sym = LIBM.get(name) or k + ('f' if name.endswith('.f32') else '')
            ts = [x.t if x.t[0] != 'int' or x.t[1] != 32 else INT for x in xs]
            xs = [cv(x, t) for x, t in zip(xs, ts)]
            if name == 'llvm.modf.f64':
                self.flush()
                tmp = self.fpa(self.reserve(8, 8))
                op = self.w.ext('modf', DOUBLE, (DOUBLE, PTR))
                f = self.atom(X('rt.C.%s(%s, rt.p(%s))' % (op, xs[0].s, tmp.s), 100, DOUBLE), 'frac')
                return self.bind(d['def'], [f, self.atom(X('rt.rd_f64(%s)' % tmp.s, 100, DOUBLE), 'whole')])
            op = self.w.ext(sym, vt(ty), tuple(ts))
            r = X('rt.C.%s(%s)' % (op, ', '.join(x.s for x in xs)), 100, vt(ty))
        if d['def']:
            self.bind(d['def'], r)

    def mem_intrinsic(self, d, name, k, xs):
        if k == 'trap':
            self.line('rt.unreachable()')
        elif k == 'stacksave':
            self.bind(d['def'], lit(0, PTR))
        elif k == 'va_copy':
            self.line('rt.wr_u64(%s, rt.rd_u64(%s))' % (xs[0].s, xs[1].s))
        elif k == 'memcpy':
            self.line(self.copy(xs[0], xs[1], xs[2].lit) if xs[2].lit in SIZE_COPY else 'rt.copy(%s, %s, %s)' % (xs[0].s, xs[1].s, xs[2].bare()))
        elif k == 'memmove':
            if xs[2].lit in SIZE_COPY:
                self.line(self.copy(xs[0], xs[1], xs[2].lit))
            else:
                self.line('rt.move_(%s, %s, %s)' % (xs[0].s, xs[1].s, xs[2].bare()))
        elif k == 'memset':
            n, v = xs[2], xs[1]
            if n.lit in SIZE_COPY and v.lit is not None:
                self.line('rt.wr_%s(%s, %d)' % (SIZE_COPY[n.lit], xs[0].s, int.from_bytes(bytes([v.lit]) * n.lit, 'little')))
            elif v.lit == 0:
                self.line('rt.zero(%s, %s)' % (xs[0].s, n.bare()))
            else:
                self.line('rt.fill(%s, %s, %s)' % (xs[0].s, v.bare(), n.bare()))
        elif name.startswith('llvm.experimental.memset.pattern'):
            t = xs[1].t
            self.line('rt.fill_%s(%s, %s, %s)' % (bt(t), xs[0].s, xs[1].s, xs[2].bare()))
        else:
            raise Err('IR: ' + name)

    def pure_intrinsic(self, name, k, ty, xs):
        t = vt(ty) if not self.agg(ty) else None
        a = xs[0]
        if k in ('umin', 'umax', 'smin', 'smax'):
            if t == I1:
                return self.logic('and' if k in ('umin', 'smax') else 'or', *xs)
            s = signed(t) if k[0] == 's' else t
            return conv(X('rt.%s_%s(%s, %s)' % (k[1:], bt(s), conv(a, s).bare(), conv(xs[1], s).bare()), 100, s), t)
        if k == 'bswap':
            return X('%s.swap_bytes()' % a.at(95), 100, t) if ty[1] == t[1] else self.odd_bswap(a, ty[1], t)
        if k in ('ctpop', 'ctlz', 'cttz'):
            m = {'ctpop': 'popcount', 'ctlz': 'leading_zeros', 'cttz': 'trailing_zeros'}[k]
            return X('%s.%s()' % (a.at(95), m), 100, t)
        if k == 'abs':
            return conv(X('rt.abs_%s(%s)' % (bt(signed(t)), conv(a, signed(t)).s), 100, signed(t)), t)
        if k in ('fshl', 'fshr'):
            b, n = xs[1], xs[2]
            if a.s == b.s:
                return X('%s.rotate_%s(%s)' % (a.at(95), 'left' if k == 'fshl' else 'right', n.bare()), 100, t)
            return X('rt.%s_%s(%s, %s, %s)' % (k, bt(t), a.s, b.s, n.s), 100, t)
        if k in ('usub', 'uadd') and '.sat.' in name:
            return X('rt.%s_sat_%s(%s, %s)' % (k, bt(t), a.bare(), xs[1].bare()), 100, t)
        if '.with.overflow' in name:
            a, b = self.atom(a, 'a'), self.atom(xs[1], 'b')
            s = a.t
            r = self.atom(self.arith({'add': '+', 'sub': '-', 'mul': '*'}[k[1:]], a, b, s), 'sum')
            if k == 'uadd':
                o = '%s < %s' % (r.at(41), a.at(41))
            elif k == 'usub':
                o = '%s < %s' % (a.at(41), b.at(41))
            elif k == 'umul':
                o = '%s != 0 && %s / %s != %s' % (b.at(41), r.at(81), b.at(81), a.at(41))
            elif k == 'sadd':
                o = '((%s ^ %s) & (%s ^ %s)) >> %d != 0' % (a.s, r.s, b.s, r.s, s[1] - 1)
            elif k == 'ssub':
                o = '((%s ^ %s) & (%s ^ %s)) >> %d != 0' % (a.s, b.s, a.s, r.s, s[1] - 1)
            else:
                raise Err('IR: ' + name)
            return [r, X(o, 30, I1)]
        if k in ('ucmp', 'scmp'):
            s = signed(a.t) if k == 'scmp' else a.t
            a, b = self.atom(conv(a, s), 'a'), self.atom(conv(xs[1], s), 'b')
            return X('(if %s < %s { %s } else if %s > %s { %s } else { %s })' % (a.at(41), b.at(41), lit(-1, t).s, a.at(41), b.at(41), lit(1, t).s, lit(0, t).s), 100, t)
        if k in ('fmuladd', 'fma'):
            return X('std.%s.fma(%s)' % (bt(t), ', '.join(x.s for x in xs)), 100, t)
        if k in ('floor', 'ceil', 'trunc'):
            return X('std.%s.%s(%s)' % (bt(t), k, a.s), 100, t)
        if k == 'fabs':
            return X('rt.fabs_%s(%s)' % (bt(t), a.s), 100, t)
        if k == 'expect':
            return a
        if k == 'is' and '.constant' in name:
            return X('false', 100, I1, 0)
        if k == 'is':
            m = xs[1].lit
            a = self.atom(a, 'x')
            tests = {3: '%s != %s' % (a.s, a.s), 0x204: 'rt.fabs_%s(%s) == rt.INF' % (bt(a.t), a.s), 0x207: '!(rt.fabs_%s(%s) < rt.INF)' % (bt(a.t), a.s),
                     0x1f8: 'rt.fabs_%s(%s) < rt.INF' % (bt(a.t), a.s), 0x60: '%s == 0.0' % a.s, 0x40: '%s.to_bits() == 0' % a.s, 0x3fc: '%s == %s' % (a.s, a.s)}
            if m not in tests:
                raise Err('IR: is.fpclass %#x' % m)
            return X(tests[m], 36, I1)
        if k == 'eh':
            return X('%s.to_u32()' % a.at(95), 100, UINT)
        if k == 'objectsize':
            return lit(-1, t)
        return None

    def odd_bswap(self, a, n, t):
        return X('%s.swap_bytes() >> %d' % (a.at(95), t[1] - n), 60, t)

    # ---- exceptions ---------------------------------------------------------------------------
    def landingpad(self, d):
        """An exception is pending: decide whether this function handles it."""
        sel = self.let('sel', lit(0, UINT)).s
        every = d['cleanup']
        first = True
        for c in d['clauses']:
            if c == ('zero',):
                every = True
                if not first:
                    self.line('if %s == 0 { %s = 0 }' % (sel, sel))
                continue
            ti = self.val(('ptr',), c)
            self.line('if %srt.catches(%s) { %s = %s.to_u32() }' % ('' if first else sel + ' == 0 && ', ti.s, sel, ti.at(95)))
            first = False
        if not every:
            self.line('if %s == 0 {' % sel)
            self.ind += 1
            self.leave_return()
            self.ind -= 1
            self.line('}')
        ex = self.atom(X('rt.landing()', 100, PTR), 'ex')
        self.bind(d['def'], [ex, X(sel, 100, UINT)])
