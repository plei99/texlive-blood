"""Blood back end: translate one C function body, given a `world` that resolves global names."""
import re
import struct

from front import BOOL, CHAR, DOUBLE, Err, INT, LONG, UINT, ULONG, VOID

KEYWORDS = set('''_ all as assert break buf bundle catch const continue copy default defer dyn else ensures
enum errdefer extern fail fails false fn for fork from if impl in is layer let linear loop match move mut
namespace needs priv prop provide pub quote race_ok race recur region requires return scope self service
shareable simd struct test trait true try type view where while with_timeout Self
rt std bind cli abi ws dbg blood jmp pc_ v_ a_ t_ b_ fp_ va_ sret_
i8 i16 i32 i64 u8 u16 u32 u64 f16 f32 f64 bool str'''.split())

PTR = ('ptr', VOID)
SIZE_COPY = {1: 'u8', 2: 'u16', 4: 'u32', 8: 'u64'}


def bt(t):
    """Blood spelling of a C type's value."""
    k = t[0]
    if k == 'int':
        return ('i' if t[2] else 'u') + str(t[1])
    if k == 'bool':
        return 'u8'
    if k == 'flt':
        return 'f%d' % t[1]
    if k == 'i1':
        return 'bool'
    if k in ('ptr', 'arr', 'fn', 'rec'):
        return 'u64'
    raise Err('no value type for %r' % (t,))


def is_int(t):
    return t[0] in ('int', 'bool')


class X:
    """A Blood expression: text, binding strength, C type, its value when it is a literal, and for a
    floating product its factors and sign, which an enclosing sum contracts into an fma as clang does."""
    __slots__ = ('s', 'p', 't', 'lit', 'mul')

    def __init__(self, s, p, t, lit=None, mul=None):
        self.s, self.p, self.t, self.lit, self.mul = s, p, t, lit, mul

    def at(self, p):
        return self.s if self.p >= p else '(' + self.s + ')'

    def bare(self):
        """Spelling for a slot whose type is already known."""
        if self.lit is not None and self.t[0] in ('int', 'bool', 'ptr'):
            return re.sub(r'(?<=\d)[iu]\d+$', '', self.s) if self.p != 70 else self.s
        return self.s


def lit(v, t):
    if t[0] == 'flt':
        return flit(float(v), t)
    b = bt(t)
    bits = 8 if t[0] == 'bool' else 64 if t[0] == 'ptr' else t[1]
    v &= (1 << bits) - 1
    if b[0] == 'i' and v >> (bits - 1):
        v -= 1 << bits
        if v == -(1 << (bits - 1)):
            return X('%d%s - 1%s' % (v + 1, b, b), 70, t, v)
        return X('%d%s' % (v, b), 90, t, v)
    return X('%d%s' % (v, b), 100, t, v)


def flit(v, t):
    if v != v:
        return X('(0.0f%d / 0.0f%d)' % (t[1], t[1]), 100, t)
    if v in (float('inf'), float('-inf')):
        return X('(%s1.0f%d / 0.0f%d)' % ('-' if v < 0 else '', t[1], t[1]), 100, t)
    s = repr(v)
    if 'e' in s:
        m, e = s.split('e')
        if '.' not in m:
            m += '.0'
        s = m + 'e' + str(int(e))
    if t[1] == 32:              # widened later, it keeps single precision
        v = struct.unpack('f', struct.pack('f', v))[0]
    return X(s + 'f%d' % t[1], 90 if v < 0 or s[0] == '-' else 100, t, v)


def conv(x, to):
    """C conversion of a value to type `to`."""
    f = x.t
    if to == VOID:
        return x
    if to[0] == 'rec' or f[0] == 'rec':
        return X(x.s, x.p, to, x.lit)
    if to[0] == 'bool':
        if f[0] == 'bool':
            return x
        if x.lit is not None:
            return lit(1 if x.lit else 0, BOOL)
        zero = '0.0' if f[0] == 'flt' else '0'
        return X('(if %s != %s { 1u8 } else { 0u8 })' % (x.at(36), zero), 100, BOOL)
    a, b = bt(f), bt(to)
    if a == b:
        return X(x.s, x.p, to, x.lit, x.mul)
    if x.lit is not None:
        if to[0] == 'flt':
            return flit(float(x.lit), to) if to[1] == 64 else X(x.at(95) + '.to_f32()', 100, to)
        if f[0] == 'flt':
            return lit(int(x.lit), to)
        return lit(x.lit, to)
    if f[0] == 'flt' and to[0] == 'int' and to[1] < 32:
        return X('%s.to_i32().to_%s()' % (x.at(95), b), 100, to)
    return X('%s.to_%s()' % (x.at(95), b), 100, to)


class Addr:
    """base + named field offsets + constant, folded as fields and indices accumulate."""
    __slots__ = ('base', 'names', 'k')

    def __init__(self, base, names=(), k=0):
        self.base, self.names, self.k = base, tuple(names), k

    def plus(self, k, name=None):
        if name is not None:
            return Addr(self.base, self.names + (name,), self.k)
        return Addr(self.base, self.names, self.k + k)

    def x(self):
        parts = list(self.names)
        s, p = self.base.s, self.base.p
        if self.base.lit is not None:
            return lit(self.base.lit + self.k, PTR) if not parts else X(' + '.join(parts + [str(self.base.lit + self.k) + 'u64']), 70, PTR)
        if parts or self.k:
            s = self.base.at(70)
            for n in parts:
                s += ' + ' + n
            if self.k > 0:
                s += ' + %d' % self.k
            elif self.k < 0:
                s += ' - %d' % -self.k
            p = 70
        return X(s, p, PTR)


class LV:
    __slots__ = ('kind', 'name', 'addr', 't', 'bits')

    def __init__(self, kind, t, name=None, addr=None, bits=None):
        self.kind, self.t, self.name, self.addr, self.bits = kind, t, name, addr, bits


class Frame:
    def __init__(self, brk=(), cont=(), cont_code=None):
        self.brk, self.cont, self.cont_code, self.esc = set(brk), set(cont), cont_code, []


class NeedWrap(Exception):
    pass


class Unstructured(Exception):
    pass


OPP = {'*': 80, '/': 80, '%': 80, '+': 70, '-': 70, '<<': 60, '>>': 60, '&': 50, '^': 45, '|': 40}
CMP = {'<', '>', '<=', '>=', '==', '!='}
VPRINT = {'printf': 'vprintf', 'fprintf': 'vfprintf', 'sprintf': 'vsprintf', 'snprintf': 'vsnprintf',
          'sscanf': 'vsscanf', 'fscanf': 'vfscanf', 'scanf': 'vscanf', 'asprintf': 'vasprintf',
          'dprintf': 'vdprintf', 'syslog': 'vsyslog'}


SETJMP = {'setjmp', '_setjmp', 'sigsetjmp', '__builtin_setjmp'}


def strip(n):
    while n['kind'] in ('ParenExpr', 'ConstantExpr') or (n['kind'] == 'ImplicitCastExpr' and n['castKind'] in ('NoOp', 'FunctionToPointerDecay', 'BuiltinFnToFnPtr')) \
            or (n['kind'] == 'UnaryOperator' and n['opcode'] == '__extension__'):
        n = n['inner'][0]
    return n


def decode_string(v):
    """Undo clang's escaping of a string literal; returns (prefix, code units)."""
    m = re.match(r'(u8|u|U|L)?"(.*)"$', v, re.S)
    pre, s = m.group(1) or '', m.group(2)
    out, i = [], 0
    simple = {'n': 10, 't': 9, 'r': 13, 'a': 7, 'b': 8, 'f': 12, 'v': 11, '\\': 92, '"': 34, "'": 39, '?': 63, 'e': 27}
    while i < len(s):
        c = s[i]
        if c != '\\':
            if pre in ('', 'u8'):
                out.extend(c.encode('utf-8', 'surrogateescape'))
            else:
                out.append(ord(c))
            i += 1
            continue
        c = s[i + 1]
        if c in '01234567':
            j = i + 1
            while j < len(s) and j < i + 4 and s[j] in '01234567':
                j += 1
            out.append(int(s[i + 1:j], 8))
            i = j
        elif c == 'x':
            j = i + 2
            while j < len(s) and s[j] in '0123456789abcdefABCDEF':
                j += 1
            out.append(int(s[i + 2:j], 16))
            i = j
        elif c in 'uU':
            k = 4 if c == 'u' else 8
            cp = int(s[i + 2:i + 2 + k], 16)
            if pre in ('', 'u8'):
                out.extend(chr(cp).encode('utf-8'))
            else:
                out.append(cp)
            i += 2 + k
        else:
            out.append(simple[c])
            i += 2
    return pre, out


def walk(n):
    yield n
    for c in n.get('inner', ()):
        if c.get('kind'):
            yield from walk(c)


PURE = re.compile(r'rt\.(p\b|adr\b|rd_|bswap|clz|ctz|popcount|ffs)\w*\(|\.to_\w+\(')


def impure(s):
    """Could evaluating this Blood text write memory or a local?"""
    return re.search(r'\w\(|(?<![=<>!])= ', PURE.sub(' (', s)) is not None


class Fn:
    def __init__(self, world, unit, f, bname, forced=()):
        self.forced = forced            # labels that need a dispatch loop over the whole body
        self.w, self.u, self.f, self.bname = world, unit, f, bname
        self.ty = unit.types
        self.out, self.ind = [], 1
        self.frames, self.jids, self.wrap = [], {}, set()
        self.locals, self.names = {}, set()
        self.frame_size = 0
        self.va_slots = None
        self.hoisted = []
        self.uses_alloca = False
        self.uses_jmp = False
        self.labels = {}
        self.dispatch = set()
        self.opaque = []
        self.opening = []               # switches being flattened

    def T(self, n):
        return self.ty.parse(n['type'])

    def line(self, s):
        self.out.append('    ' * self.ind + s)

    # ---- function shell -----------------------------------------------------------------------
    def translate(self):
        f = self.f
        ft = self.ty.parse(f['type'])
        self.ret = ft[1]
        body = f['body']
        self.analyse(body)
        params, pre = [], []
        if self.ret[0] == 'rec':
            params.append('sret_: u64')
        for i, p in enumerate(f['params']):
            t = self.T(p)
            if t[0] == 'arr':
                t = ('ptr', t[1])
            elif t[0] == 'fn':
                t = ('ptr', t)
            name = self.fresh(p.get('name') or 'arg%d' % i)
            if t[0] == 'rec':
                off = self.reserve(*self.ty.size_align(t))
                params.append('%s: u64' % name)
                pre.append(lambda name=name, off=off, t=t: self.line(self.copy(self.fpa(off), X(name, 100, PTR), self.ty.size(t))))
                self.locals[p['id']] = ('mem', off, t)
            elif p['id'] in self.taken:
                off = self.reserve(*self.ty.size_align(t))
                params.append('%s: %s' % (name, bt(t)))
                pre.append(lambda name=name, off=off, t=t: self.line(self.store(self.fpa(off), t, X(name, 100, t))))
                self.locals[p['id']] = ('mem', off, t)
            elif p['id'] in self.assigned:
                inn = self.fresh(name + '_in')
                params.append('%s: %s' % (inn, bt(t)))
                pre.append(lambda name=name, inn=inn, t=t: self.line('let %s: %s = %s' % (name, bt(t), inn)))
                self.locals[p['id']] = ('reg', name, t)
            else:
                params.append('%s: %s' % (name, bt(t)))
                self.locals[p['id']] = ('reg', name, t)
        if ft[3]:
            params.append('va_: u64')
        for p in pre:
            p()
        head = len(self.out)
        self.emit_list(body.get('inner', []), frozenset(['ret']))
        if not self.out or not self.out[-1].startswith('    return'):
            self.emit_return(None)
        prologue = []
        n = (self.frame_size + 15) // 16 * 16
        self.need_frame = n > 0 or self.uses_alloca
        if self.need_frame:
            prologue.append('    let fp_: u64 = rt.enter(%d)' % n)
        if self.uses_jmp:
            prologue.append('    let jmp: i32 = 0')
        for name, t in self.hoisted:
            prologue.append('    let %s: %s = %s' % (name, bt(t), zero(t)))
        body_lines = self.out[:head] + self.out[head:]
        leave = '%srt.leave(fp_, %d)' % ('', n)
        final = []
        for ln in prologue + body_lines:
            if '\x01' in ln:
                if self.need_frame:
                    final.append(ln.replace('\x01', leave))
                continue
            final.append(ln)
        sig = 'pub fn %s(%s)%s needs { rt.M }' % (
            self.bname, ', '.join(params), '' if self.ret[0] in ('void', 'rec') else ' -> ' + bt(self.ret))
        return ['@inline(never)'] * self.sj + ['@overflow(wrap)', sig + ' {'] + final + ['}']

    def analyse(self, body):
        """Find address-taken and assigned locals, labels, and whether locals must be hoisted."""
        self.taken, self.assigned = set(), set()
        self.hoist = False
        # LLVM is not told that setjmp returns twice, so nothing may live in registers across it:
        # keep every local in memory and stop the function from being inlined.
        self.sj = any(n['kind'] == 'DeclRefExpr' and n['ref'].get('name') in SETJMP for n in walk(body))
        if self.sj:
            self.taken |= {p['id'] for p in self.f['params']} | {n['id'] for n in walk(body) if n['kind'] == 'VarDecl'}
        for n in walk(body):
            k = n['kind']
            if k == 'UnaryOperator' and n['opcode'] == '&':
                self.mark(n['inner'][0], self.taken)
            elif k == 'UnaryOperator' and n['opcode'] in ('++', '--'):
                self.mark(n['inner'][0], self.assigned)
            elif k == 'BinaryOperator' and n['opcode'] == '=' or k == 'CompoundAssignOperator':
                self.mark(n['inner'][0], self.assigned)
            elif k == 'VAArgExpr':
                self.mark(n['inner'][0], self.assigned)
            elif k == 'CallExpr':
                c = strip(n['inner'][0])
                if c['kind'] == 'DeclRefExpr' and c['ref']['name'] in ('__builtin_va_start', '__builtin_va_copy', '__builtin_va_end'):
                    self.mark(n['inner'][1], self.assigned)
            elif k == 'LabelStmt':
                self.hoist = True
            elif k == 'SwitchStmt':
                b = n['inner'][-1]
                if any(c['kind'] == 'DeclStmt' for c in b.get('inner', [])) or \
                        any(c['kind'] in ('CaseStmt', 'DefaultStmt') and self.case_leaf(c)['kind'] == 'DeclStmt' for c in b.get('inner', [])):
                    self.hoist = True
        self.goto_paths(body)

    def case_leaf(self, n):
        while n['kind'] in ('CaseStmt', 'DefaultStmt', 'LabelStmt') and n.get('inner'):
            n = n['inner'][-1]
        return n

    def mark(self, n, into):
        while True:
            k = n['kind']
            if k in ('ParenExpr',) or (k == 'MemberExpr' and not n.get('isArrow')):
                n = n['inner'][0]
            elif k in ('ImplicitCastExpr', 'CStyleCastExpr') and n['castKind'] in ('NoOp', 'LValueToRValue', 'LValueBitCast', 'BitCast'):
                n = n['inner'][0]
            else:
                break
        if n['kind'] == 'DeclRefExpr':
            into.add(n['ref']['id'])

    def goto_paths(self, body):
        """For each label, find the statement list that holds it and every goto that reaches it."""
        lab, gotos = {}, {}

        def rec(n, path):
            k = n['kind']
            here = path + (id(n),)
            if k == 'LabelStmt':
                lab[n['declId']] = path
            elif k == 'GotoStmt':
                gotos.setdefault(n['targetLabelDeclId'], []).append(path)
            for c in n.get('inner', ()):
                if c.get('kind'):
                    rec(c, path if k in ('LabelStmt', 'CaseStmt', 'DefaultStmt') else here)
        rec(body, ())
        self.gotos = gotos
        for L, ps in gotos.items():
            home = lab[L]
            common = len(home)
            for p in ps:
                i = 0
                while i < min(len(home), len(p)) and home[i] == p[i]:
                    i += 1
                common = min(common, i)
            if common < len(home):
                self.dispatch.add((home[common - 1], L))
        self.dispatch |= {(id(body), L) for L in self.forced}
        self.dispatch_nodes = {a for a, _ in self.dispatch}
        self.dispatch_labels = {b for _, b in self.dispatch}

    def fresh(self, name):
        n = name + '_' if name in KEYWORDS or name in self.w.reserved else name
        if n.startswith('_'):
            n = 'u' + n
        base, i = n, 2
        while n in self.names:
            n, i = '%s_%d' % (base, i), i + 1
        self.names.add(n)
        return n

    @staticmethod
    def fpa(off):
        return X('fp_ + %d' % off, 70, PTR) if off else X('fp_', 100, PTR)

    def reserve(self, size, align=8):
        a = max(align, 1)
        self.frame_size = (self.frame_size + a - 1) // a * a
        off = self.frame_size
        self.frame_size += max(size, 1)
        return off

    # ---- memory -------------------------------------------------------------------------------
    def load(self, addr, t):
        if t[0] in ('rec', 'arr', 'fn'):
            return X(addr.s, addr.p, t if t[0] == 'rec' else ('ptr', t[1] if t[0] == 'arr' else t))
        return X('rt.rd_%s(%s)' % (bt(t), addr.s), 100, t)

    def store(self, addr, t, v):
        if t[0] == 'rec':
            return self.copy(addr, v, self.ty.size(t))
        if impure(v.s) and re.search(r'rd_|[a-z]\w*_? \*|\{', addr.s) or impure(v.s) and impure(addr.s) or impure(v.s) and re.search(r'\.to_', addr.s):
            # clang evaluates the right-hand side before the destination
            return '{ let r_: %s = %s; rt.wr_%s(%s, r_) }' % (bt(t), conv(v, t).bare(), bt(t), addr.s)
        return 'rt.wr_%s(%s, %s)' % (bt(t), addr.s, conv(v, t).bare())

    def copy(self, dst, src, n):
        if n in SIZE_COPY:
            b = SIZE_COPY[n]
            return 'rt.wr_%s(%s, rt.rd_%s(%s))' % (b, dst.s, b, src.s)
        return 'rt.copy(%s, %s, %d)' % (dst.s, src.s, n)

    def read(self, lv):
        if lv.kind == 'reg':
            return X(lv.name, 100, lv.t)
        a = lv.addr.x()
        if lv.kind == 'mem':
            return self.load(a, lv.t)
        off, w = lv.bits
        bits = self.ty.size(lv.t) * 8
        raw = 'rt.rd_u%d(%s)' % (bits, a.s)
        b = bt(lv.t)
        if b[0] == 'i':
            s = '(%s << %d).to_%s() >> %d' % (raw, bits - off - w, b, bits - w)
            return X(s, 60, lv.t)
        s = raw if off == 0 else '%s >> %d' % (raw, off)
        if off + w < bits:
            return X('%s & %d' % (s, (1 << w) - 1), 50, lv.t)
        return X(s, 60 if off else 100, lv.t)

    def write(self, lv, v):
        """Statement text storing `v`."""
        if lv.kind == 'reg':
            return '%s = %s' % (lv.name, conv(v, lv.t).bare())
        if lv.kind == 'mem':
            return self.store(lv.addr.x(), lv.t, v)
        off, w = lv.bits
        bits = self.ty.size(lv.t) * 8
        ut = ('int', bits, False)
        mask = ((1 << w) - 1) << off
        keep = ((1 << bits) - 1) & ~mask
        val = conv(conv(v, lv.t), ut)
        a = lv.addr.x()
        if impure(val.s):
            return '{ let r_: %s = %s; %s }' % (bt(ut), val.bare(), self.write(lv, X('r_', 100, ut)))
        if val.lit is not None:
            new = str((val.lit << off) & mask)
        else:
            new = '(%s << %d) & %d' % (val.at(61), off, mask) if off else '%s & %d' % (val.at(51), mask)
        return 'rt.wr_u%d(%s, rt.rd_u%d(%s) & %d | %s)' % (bits, a.s, bits, a.s, keep, new)

    def stabilise(self, lv):
        """Return (prelude, lv') so that lv' can be mentioned twice."""
        if lv.kind == 'reg':
            return [], lv
        a = lv.addr.x()
        if '{' not in a.s and len(a.s) < 60 and not re.search(r'(?<!rd_u64)(?<!to_u64)\((?!\))', a.s.replace('rt.rd_i32(', '(rd_u64(').replace('.to_u64()', '')):
            return [], lv
        if '{' not in a.s and not re.search(r'\b(?!rd_|to_)\w+\(', a.s):
            return [], lv
        return ['let a_: u64 = %s' % a.s], LV(lv.kind, lv.t, None, Addr(X('a_', 100, PTR)), lv.bits)

    # ---- lvalues ------------------------------------------------------------------------------
    def lv(self, n):
        k = n['kind']
        if k == 'ParenExpr' or k == 'ConstantExpr' or (k == 'UnaryOperator' and n['opcode'] == '__extension__'):
            return self.lv(n['inner'][0])
        if k == 'DeclRefExpr':
            t = self.T(n)
            r = n['ref']
            loc = self.locals.get(r['id'])
            if loc is None:
                return LV('mem', t, addr=Addr(self.w.var(self, r, t)))
            if loc[0] == 'reg':
                return LV('reg', loc[2], loc[1])
            if loc[0] == 'mem':
                return LV('mem', loc[2], addr=Addr(X('fp_', 100, PTR), k=loc[1]))
            if loc[0] == 'vla':
                return LV('mem', loc[2], addr=Addr(X(loc[1], 100, PTR)))
            return LV('mem', loc[2], addr=Addr(X(loc[1], 100, PTR)))
        if k == 'MemberExpr':
            b = n['inner'][0]
            base = self.addr_of_value(b) if n.get('isArrow') else self.rec_addr(b)
            rid, i = self.ty.fields[n['referencedMemberDecl']]
            off, t, bits = self.ty.layout(rid)['fields'][i]
            if off:
                name = self.w.field(self.u, rid, i, off)
                base = base.plus(0, name) if name else base.plus(off)
            return LV('bit' if bits else 'mem', t, addr=base, bits=bits)
        if k == 'ArraySubscriptExpr':
            a, b = n['inner']
            if self.T(a)[0] not in ('ptr', 'arr'):
                a, b = b, a
            t = self.T(n)
            return LV('mem', t, addr=self.index(self.addr_of_value(a), self.rv(b), t, 1))
        if k == 'UnaryOperator' and n['opcode'] == '*':
            return LV('mem', self.T(n), addr=self.addr_of_value(n['inner'][0]))
        if k == 'StringLiteral':
            return LV('mem', self.T(n), addr=Addr(X(self.w.string(n['value'], self.T(n)), 100, PTR)))
        if k == 'PredefinedExpr':
            return self.lv(n['inner'][0])
        if k == 'CompoundLiteralExpr':
            t = self.T(n)
            off = self.reserve(*self.ty.size_align(t))
            a = self.fpa(off)
            lines = self.init_lines(a, t, n['inner'][0])
            return LV('mem', t, addr=Addr(X('{ %s; %s }' % ('; '.join(lines), a.s), 5, PTR)))
        if k in ('ImplicitCastExpr', 'CStyleCastExpr') and n['castKind'] in ('LValueBitCast', 'NoOp'):
            v = self.lv(n['inner'][0])
            if v.kind == 'reg' and bt(v.t) == bt(self.T(n)):
                return v
            return LV(v.kind, self.T(n), v.name, v.addr, v.bits)
        if self.T(n)[0] == 'rec':
            return LV('mem', self.T(n), addr=self.rec_addr(n))
        raise Err('lvalue %s in %s' % (k, self.f['name']))

    def index(self, base, i, t, sign):
        if t[0] == 'arr' and t[2] == 'vla':
            raise Err('vla element')
        size = 1 if t[0] in ('void', 'fn') else self.ty.size(t)
        if i.lit is not None:
            return base.plus(sign * i.lit * size)
        ix = conv(i, ULONG)
        if sign < 0:
            b = base.x()
            return Addr(X('%s - %s' % (b.at(70), ix.at(81) if size == 1 else '%s * %d' % (ix.at(80), size)), 70, PTR))
        term = ix.at(71) if size == 1 else '%s * %d' % (ix.at(80), size)
        # Keep constant parts to the right so that later offsets still fold.
        return Addr(X('%s + %s' % (base.base.at(70), term), 70, PTR), base.names, base.k)

    def addr_of_value(self, n):
        """The pointer rvalue `n` as a foldable address."""
        while n['kind'] == 'ParenExpr':
            n = n['inner'][0]
        k = n['kind']
        if k in ('ImplicitCastExpr', 'CStyleCastExpr'):
            ck = n['castKind']
            if ck == 'ArrayToPointerDecay':
                return self.lv(n['inner'][0]).addr if n['inner'][0].get('valueCategory') == 'lvalue' else self.rec_addr(n['inner'][0])
            if ck in ('NoOp', 'BitCast') and self.T(n['inner'][0])[0] in ('ptr', 'arr'):
                return self.addr_of_value(n['inner'][0])
        if k == 'UnaryOperator' and n['opcode'] == '&':
            v = self.lv(n['inner'][0])
            if v.kind == 'mem':
                return v.addr
        if k == 'BinaryOperator' and n['opcode'] in ('+', '-') and self.T(n)[0] == 'ptr':
            a, b = n['inner']
            if self.T(a)[0] != 'ptr':
                a, b = b, a
            return self.index(self.addr_of_value(a), self.rv(b), self.T(a)[1], 1 if n['opcode'] == '+' else -1)
        return Addr(self.rv(n))

    def rec_addr(self, n):
        """Address of a record-valued expression (which may be an rvalue)."""
        m = n
        while m['kind'] == 'ParenExpr' or (m['kind'] == 'ImplicitCastExpr' and m['castKind'] in ('LValueToRValue', 'NoOp')):
            m = m['inner'][0]
        if m.get('valueCategory') == 'lvalue':
            return self.lv(m).addr
        return Addr(self.rv(m))

    # ---- rvalues ------------------------------------------------------------------------------
    def rv(self, n):
        k = n['kind']
        m = getattr(self, 'rv_' + k, None)
        if m is None:
            raise Err('expression %s in %s' % (k, self.f['name']))
        return m(n)

    def rv_ParenExpr(self, n):
        return self.rv(n['inner'][0])

    def rv_ConstantExpr(self, n):
        return self.rv(n['inner'][0])

    def rv_IntegerLiteral(self, n):
        return lit(int(n['value']), self.T(n))

    def rv_CharacterLiteral(self, n):
        return lit(int(n['value']), self.T(n))

    def rv_FloatingLiteral(self, n):
        return flit(float(n['value']), self.T(n))

    def rv_StringLiteral(self, n):
        return self.lv(n).addr.x()

    def rv_PredefinedExpr(self, n):
        return self.lv(n).addr.x()

    def rv_ImplicitValueInitExpr(self, n):
        return lit(0, self.T(n))

    def rv_OpaqueValueExpr(self, n):
        return self.opaque[-1]

    def rv_GenericSelectionExpr(self, n):
        raise Err('_Generic')

    def rv_DeclRefExpr(self, n):
        r = n['ref']
        if r['kind'] == 'EnumConstantDecl':
            return lit(self.u.enumvals[r['id']], self.T(n))
        if r['kind'] == 'FunctionDecl':
            return self.w.func_ptr(self, r['name'], self.ty.parse(r['type']))
        return self.read(self.lv(n))

    def rv_MemberExpr(self, n):
        if n['inner'][0].get('valueCategory') == 'prvalue' and not n.get('isArrow'):
            rid, i = self.ty.fields[n['referencedMemberDecl']]
            off, t, bits = self.ty.layout(rid)['fields'][i]
            return self.read(LV('bit' if bits else 'mem', t, addr=self.rec_addr(n['inner'][0]).plus(off), bits=bits))
        return self.read(self.lv(n))

    rv_ArraySubscriptExpr = rv_CompoundLiteralExpr = lambda self, n: self.read(self.lv(n))

    def rv_ImplicitCastExpr(self, n):
        ck, c = n['castKind'], n['inner'][0]
        t = self.T(n)
        if ck == 'LValueToRValue':
            if t[0] == 'rec':
                return X(self.rec_addr(c).x().s, self.rec_addr(c).x().p, t)
            v = self.read(self.lv(c))
            return X(v.s, v.p, t, v.lit) if bt(v.t) == bt(t) else conv(v, t)
        if ck in ('ArrayToPointerDecay',):
            a = self.addr_of_value(n).x()
            return X(a.s, a.p, t, a.lit)
        if ck in ('FunctionToPointerDecay', 'BuiltinFnToFnPtr'):
            c2 = strip(c)
            if c2['kind'] == 'DeclRefExpr' and c2['ref']['kind'] == 'FunctionDecl':
                return self.w.func_ptr(self, c2['ref']['name'], self.ty.parse(c2['ref']['type']))
            if c2['kind'] == 'UnaryOperator' and c2['opcode'] == '*':
                return self.rv(c2['inner'][0])
            return self.rv(c2)
        if ck == 'NullToPointer':
            return lit(0, t)
        if ck == 'ToVoid':
            return self.rv(c)
        if ck in ('PointerToBoolean', 'IntegralToBoolean', 'FloatingToBoolean'):
            v = self.rv(c)
            if v.lit is not None:
                return lit(1 if v.lit else 0, t)
            return X('(if %s { 1u8 } else { 0u8 })' % self.cond(c), 100, t)
        return conv(self.rv(c), t)

    rv_CStyleCastExpr = rv_ImplicitCastExpr

    def rv_UnaryExprOrTypeTraitExpr(self, n):
        t = self.ty.parse(n['argType']) if 'argType' in n else self.T(n['inner'][0])
        if n['name'] == 'sizeof':
            if t[0] == 'arr' and t[2] == 'vla':
                c = strip(n['inner'][0])
                loc = self.locals[c['ref']['id']]
                return X(loc[3], 100, ULONG)
            return lit(self.ty.size(t), ULONG)
        return lit(self.ty.size_align(t)[1], ULONG)

    def bool_val(self, s, t):
        return X('(if %s { 1%s } else { 0%s })' % (s, bt(t), bt(t)), 100, t)

    def rv_UnaryOperator(self, n):
        op, c, t = n['opcode'], n['inner'][0], self.T(n)
        if op == '!':
            return self.bool_val(self.cond(n), t)
        if op == '&':
            c2 = strip(c)
            if c2['kind'] == 'DeclRefExpr' and c2['ref']['kind'] == 'FunctionDecl':
                return self.w.func_ptr(self, c2['ref']['name'], self.ty.parse(c2['ref']['type']))
            a = self.lv(c).addr.x()
            return X(a.s, a.p, t, a.lit)
        if op == '*':
            if t[0] == 'fn':
                return self.rv(c)
            return self.read(self.lv(n))
        if op in ('+', '__extension__'):
            return conv(self.rv(c), t)
        if op == '-':
            v = conv(self.rv(c), t)
            if v.lit is not None:
                return lit(-v.lit, t) if t[0] != 'flt' else flit(-v.lit, t)
            return X('0 - ' + v.at(71), 70, t) if bt(t)[0] == 'u' else X(
                '-' + v.at(91), 90, t, None, (*v.mul[:2], not v.mul[2]) if v.mul else None)
        if op == '~':
            v = conv(self.rv(c), t)
            return lit(~v.lit, t) if v.lit is not None else X('~' + v.at(91), 90, t)
        if op in ('++', '--'):
            pre, lv = self.stabilise(self.lv(c))
            old = self.read(lv)
            if n.get('isPostfix'):
                st = pre + ['let t_: %s = %s' % (bt(lv.t), old.s), self.write(lv, self.step(X('t_', 100, lv.t), op))]
                return X('{ %s; t_ }' % '; '.join(st), 5, lv.t)
            if lv.kind == 'reg':
                return X('{ %s; %s }' % (self.write(lv, self.step(old, op)), lv.name), 5, lv.t)
            st = pre + ['let t_: %s = %s' % (bt(lv.t), conv(self.step(old, op), lv.t).s), self.write(lv, X('t_', 100, lv.t))]
            return X('{ %s; t_ }' % '; '.join(st), 5, lv.t)
        raise Err('unary ' + op)

    def step(self, x, op):
        t = x.t
        if t[0] == 'ptr':
            size = 1 if t[1][0] in ('void', 'fn') else self.ty.size(t[1])
            return X('%s %s %d' % (x.at(70), op[0], size), 70, t)
        if t[0] == 'bool':
            return lit(1, BOOL) if op == '++' else X('1 - ' + x.at(71), 70, t)
        one = '1.0' if t[0] == 'flt' else '1'
        return X('%s %s %s' % (x.at(70), op[0], one), 70, t)

    def arith(self, op, a, b, t):
        """a op b, both already of the operation's type (shift counts excepted)."""
        if op in ('<<', '>>'):
            b = conv(b, a.t)
        if a.lit is not None and b.lit is not None and t[0] != 'flt':
            v = self.fold(op, a.lit, b.lit)
            if v is not None:
                return lit(v, t)
        if t[0] == 'flt' and op in '+-' and (a.mul or b.mul):
            return self.fma(a, b, op == '-', t)
        p = OPP[op]
        rhs = b.at(p + 1)
        if b.lit is not None and a.lit is None and b.p != 70:
            rhs = b.bare()
            if rhs.startswith('-'):
                if op in '+-' and t[0] == 'int':
                    op, rhs = '-' if op == '+' else '+', rhs[1:]
                else:
                    rhs = '(' + rhs + ')'
        return X('%s %s %s' % (a.at(p), op, rhs), p, t, None, (
            a, b, False) if op == '*' and t[0] == 'flt' and (a.lit is None or b.lit is None) else None)

    @staticmethod
    def fma(a, b, sub, t):
        """a + b or a - b where one side, the left if both, is a product."""
        (x, y, neg), c = a.mul or b.mul, b if a.mul else a
        neg_c = sub and bool(a.mul)
        neg ^= sub and not a.mul
        pre = ''
        if impure(a.s + b.s):               # keep the operands' order
            pre = 'let c_: %s = %s; ' % (bt(t), c.s)
            m = 'let x_: %s = %s; let y_: %s = %s; ' % (bt(t), x.s, bt(t), y.s)
            pre = m + pre if a.mul else pre + m
            x, y, c = X('x_', 100, t), X('y_', 100, t), X('c_', 100, t)
        call = 'std.%s.fma(%s, %s, %s)' % (bt(t), '-' + x.at(91) if neg else x.s, y.s, '-' + c.at(91) if neg_c else c.s)
        return X('{ %s%s }' % (pre, call), 5, t) if pre else X(call, 100, t)

    @staticmethod
    def fold(op, a, b):
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '<<':
            return a << b if 0 <= b < 64 else None
        if op == '>>':
            return a >> b if 0 <= b < 64 else None
        if op == '&':
            return a & b
        if op == '|':
            return a | b
        if op == '^':
            return a ^ b
        if b == 0:
            return None
        q = abs(a) // abs(b)
        q = q if (a < 0) == (b < 0) else -q
        return q if op == '/' else a - q * b

    def rv_BinaryOperator(self, n):
        op, (l, r), t = n['opcode'], n['inner'], self.T(n)
        if op == ',':
            v = self.rv(r) if t != VOID else X('()', 100, VOID)
            return X('{ %s; %s }' % ('; '.join(self.eff(l) or ['()']), v.s), 5, v.t)
        if op == '=':
            return self.assign_value(self.lv(l), self.rv(r))
        if op in CMP or op in ('&&', '||'):
            return self.bool_val(self.cond(n), t)
        lt, rt_ = self.T(l), self.T(r)
        if lt[0] == 'ptr' and rt_[0] == 'ptr':
            size = 1 if lt[1][0] in ('void', 'fn') else self.ty.size(lt[1])
            a, b = self.rv(l), self.rv(r)
            d = X('(%s - %s).to_i64()' % (a.at(70), b.at(71)), 100, LONG)
            return d if size == 1 else X('%s / %d' % (d.s, size), 80, LONG)
        if lt[0] == 'ptr' or rt_[0] == 'ptr':
            a = self.addr_of_value(n).x()
            return X(a.s, a.p, t, a.lit)
        return self.arith(op, conv(self.rv(l), t), self.rv(r) if op in ('<<', '>>') else conv(self.rv(r), t), t)

    def assign_value(self, lv, v):
        if lv.t[0] == 'rec':
            pre, lv2 = self.stabilise(lv)
            a = lv2.addr.x()
            return X('{ %s; %s }' % ('; '.join(pre + [self.store(a, lv.t, v)]), a.s), 5, lv.t)
        v = conv(v, lv.t)
        if lv.kind == 'reg':
            return X('{ %s = %s; %s }' % (lv.name, v.bare(), lv.name), 5, lv.t)
        if v.lit is not None and lv.kind != 'bit':
            return X('{ %s; %s }' % (self.write(lv, v), v.s), 5, lv.t, None)
        st = ['let v_: %s = %s' % (bt(lv.t), v.bare()), self.write(lv, X('v_', 100, lv.t))]
        return X('{ %s; %s }' % ('; '.join(st), 'v_' if lv.kind != 'bit' else self.read(lv).s), 5, lv.t)

    def compound(self, n):
        """(prelude, lv, new value) of `l op= r`."""
        op, (l, r) = n['opcode'][:-1], n['inner']
        pre, lv = self.stabilise(self.lv(l))
        old, rhs = self.read(lv), self.rv(r)
        if impure(rhs.s):               # clang evaluates the right-hand side first
            if rhs.mul:
                pre = ['let r_: %s = %s' % (bt(rhs.t), rhs.mul[0].s), 'let q_: %s = %s' % (bt(rhs.t), rhs.mul[1].s)] + pre
                r, q = X('r_', 100, rhs.t), X('q_', 100, rhs.t)
                rhs = X('r_ * q_' if not rhs.mul[2] else '-(r_ * q_)', 80, rhs.t, None, (r, q, rhs.mul[2]))
            else:
                pre = ['let r_: %s = %s' % (bt(rhs.t), rhs.bare())] + pre
                rhs = X('r_', 100, rhs.t)
        if lv.t[0] == 'ptr':
            return pre, lv, self.index(Addr(old), rhs, lv.t[1], 1 if op == '+' else -1).x()
        ct = self.ty.parse(n['computeLHSType'])
        res = self.arith(op, conv(old, ct), rhs if op in ('<<', '>>') else conv(rhs, ct), ct)
        return pre, lv, res

    def rv_CompoundAssignOperator(self, n):
        pre, lv, v = self.compound(n)
        if lv.kind == 'reg':
            return X('{ %s; %s }' % ('; '.join(pre + [self.write(lv, v)]), lv.name), 5, lv.t)
        st = pre + ['let v_: %s = %s' % (bt(lv.t), conv(v, lv.t).bare()), self.write(lv, X('v_', 100, lv.t))]
        return X('{ %s; v_ }' % '; '.join(st), 5, lv.t)

    def rv_ConditionalOperator(self, n):
        c, a, b = n['inner']
        t = self.T(n)
        k = self.const_cond(c)
        if k is not None:
            return conv(self.rv(a if k else b), t)
        if t == VOID:
            raise Err('void ?: used as a value')
        x, y = conv(self.rv(a), t), conv(self.rv(b), t)
        return X('(if %s { %s } else { %s })' % (self.cond(c), x.s, y.s), 100, t)

    def rv_BinaryConditionalOperator(self, n):
        t = self.T(n)
        common = n['inner'][0]
        ct = self.T(common)
        self.opaque.append(X('b_', 100, ct))
        c = self.cond(n['inner'][1])
        x, y = self.rv(n['inner'][2]), conv(self.rv(n['inner'][3]), t)
        self.opaque.pop()
        return X('{ let b_: %s = %s; if %s { %s } else { %s } }' % (bt(ct), self.rv(common).bare(), c, conv(x, t).s, y.s), 5, t)

    def rv_StmtExpr(self, n):
        body = n['inner'][0].get('inner', [])
        save, self.out, ind, self.ind = self.out, [], self.ind, 0
        for s in body[:-1]:
            self.stmt(s, frozenset())
        t = self.T(n)
        lines, self.out, self.ind = self.out, save, ind
        if t == VOID:
            raise Err('void statement expression')
        return X('{\n%s\n%s\n}' % ('\n'.join(lines), self.rv(body[-1]).s), 5, t)

    def rv_VAArgExpr(self, n):
        t = self.T(n)
        lv = self.lv(n['inner'][0])
        ap = self.read(lv)
        if t[0] == 'rec':
            size = self.ty.size(t)
            step = (size + 7) // 8 * 8 if size <= 16 else 8
            return X('{ let t_: u64 = %s; %s; %s }' % (
                ap.s, self.write(lv, X('t_ + %d' % step, 70, PTR)), 't_' if size <= 16 else 'rt.rd_u64(t_)'), 5, t)
        slot = {'flt': DOUBLE}.get(t[0], t)
        v = conv(self.load(X('t_', 100, PTR), slot), t)
        return X('{ let t_: u64 = %s; %s; %s }' % (ap.s, self.write(lv, X('t_ + 8', 70, PTR)), v.s), 5, t)

    def rv_InitListExpr(self, n):
        t = self.T(n)
        if t[0] in ('rec', 'arr'):
            off = self.reserve(*self.ty.size_align(t))
            a = self.fpa(off)
            return X('{ %s; %s }' % ('; '.join(self.init_lines(a, t, n)), a.s), 5, t)
        return conv(self.rv(n['inner'][0]), t) if n.get('inner') else lit(0, t)

    # ---- calls --------------------------------------------------------------------------------
    def rv_CallExpr(self, n):
        pre, x = self.call_parts(n)
        return X('{ %s; %s }' % ('; '.join(pre), x.s), 5, x.t) if pre else x

    def call_parts(self, n):
        """(statements to run first, the call itself)."""
        c = strip(n['inner'][0])
        args = n['inner'][1:]
        t = self.T(n)
        if c['kind'] == 'DeclRefExpr' and c['ref']['kind'] == 'FunctionDecl':
            name = c['ref']['name']
            if name.startswith('__builtin') or name in ('alloca', '__sync_synchronize', '__isb'):
                return [], self.builtin(name, args, t, n)
            sym = self.w.func(self, name)
            ft, call = sym.type, sym.call
            if sym.libc and ft[3]:
                return self.libc_variadic(name, ft, args, t)
        else:
            ct = self.T(c)
            ft = ct[1] if ct[0] == 'ptr' else ct
            call = None
        pre, xs = [], []
        ps = ft[2]
        ret = t if ft[1][0] == 'rec' else ft[1]        # record ids are private to a unit
        fixed = len(ps) if ps is not None else len(args)
        if ret[0] == 'rec':
            off = self.reserve(*self.ty.size_align(ret))
            xs.append(self.fpa(off))
        if ps is not None and len(args) < fixed:       # K&R call that omits arguments
            args_x = [self.rv(a) for a in args] + [lit(0, p) for p in ps[len(args):]]
        else:
            args_x = [self.rv(a) for a in args[:fixed]]
        for i, x in enumerate(args_x):
            xs.append(conv(x, ps[i]) if ps is not None else x)
        if ft[3]:
            pre, va = self.pack_varargs([self.rv(a) for a in args[fixed:]])
            xs.append(va)
        else:
            for a in args[fixed:]:                     # K&R call with surplus arguments
                pre += self.eff(a)
        if call is None:
            fp = self.rv(n['inner'][0])
            op = self.w.indirect(ret, [x.t for x in xs])
            s = 'rt.I.%s(%s)' % (op, ', '.join([fp.s] + [x.s for x in xs]))
        elif sym.libc:
            if ret[0] == 'rec':
                raise Err('libc function %s returns a record' % name)
            for i, x in enumerate(xs):
                if x.t[0] == 'rec':             # up to 8 bytes travel in one register
                    n = self.ty.size(self.T(args[i]))
                    if n not in SIZE_COPY:
                        raise Err('libc function %s takes a large record' % name)
                    xs[i] = X('rt.rd_%s(%s)' % (SIZE_COPY[n], x.s) + ('' if n == 8 else '.to_u64()'), 100, ULONG)
            s = ccall(call, sym.type[2], xs, ret)
        else:
            s = '%s(%s)' % (call, ', '.join(x.bare() for x in xs))
        if ret[0] == 'rec':
            return pre + [s], X(xs[0].s, xs[0].p, ret)
        x = X(s, 100, ret)
        return pre, x if ret == VOID or t == VOID else conv(x, t)

    def pack_varargs(self, xs):
        """Store variadic arguments in 8-byte slots, the layout of Darwin arm64's `va_list`."""
        if not xs:
            return [], X('0', 100, PTR)
        # Small records travel in the slots themselves, larger ones as the address of a copy.
        words = [(self.ty.size(x.t) + 7) // 8 if x.t[0] == 'rec' and self.ty.size(x.t) <= 16 else 1 for x in xs]
        off = self.reserve(8 * sum(words), 8)
        st, at = [], off
        for x, w in zip(xs, words):
            slot, at = self.fpa(at), at + 8 * w
            if x.t[0] == 'rec':
                size = self.ty.size(x.t)
                if size <= 16:
                    st.append(self.copy(slot, x, size))
                else:
                    tmp = self.fpa(self.reserve(size, 16))
                    st += [self.copy(tmp, x, size), self.store(slot, PTR, tmp)]
                continue
            t = DOUBLE if x.t[0] == 'flt' else x.t if x.t[0] == 'ptr' else ('int', 64, bt(x.t)[0] == 'i')
            st.append(self.store(slot, t, x))
        return st, self.fpa(off)

    def libc_variadic(self, name, ft, args, t):
        fixed = [conv(self.rv(a), p) for a, p in zip(args, ft[2])]
        rest = [self.rv(a) for a in args[len(ft[2]):]]
        if name in VPRINT:
            pre, va = self.pack_varargs(rest)
            sym = self.w.libc(VPRINT[name], ('fn', ft[1], ft[2] + (PTR,), False))
            s = ccall(sym, ft[2] + (PTR,), fixed + [va], ft[1])
        else:
            pre = []
            sym = self.w.libc_var(name, ft, [x.t for x in rest])
            s = ccall(sym, ft[2] + tuple(PTR if x.t[0] == 'ptr' else x.t for x in rest), fixed + rest, ft[1])
        return pre, X(s, 100, ft[1])

    def builtin(self, name, args, t, n):
        b = {'__isb': 'arm_isb'}.get(name, name).replace('__builtin___', '').replace('__builtin_', '')
        if b in ('va_start',):
            return X('{ %s; () }' % self.write(self.lv(args[0]), X('va_', 100, PTR)), 5, VOID)
        if b == 'va_end':
            return X('()', 100, VOID)
        if b == 'va_copy':
            return X('{ %s; () }' % self.write(self.lv(args[0]), self.rv(args[1])), 5, VOID)
        if b == 'alloca':
            self.uses_alloca = True
            return X('rt.stack_alloc(%s)' % conv(self.rv(args[0]), ULONG).bare(), 100, t)
        if b == 'expect':
            return conv(self.rv(args[0]), t)
        if b == 'constant_p':
            return lit(0, t)
        if b == 'object_size':
            return lit(-1, t)
        if b in ('unreachable', 'trap', 'assume', 'arm_isb', 'sync_synchronize', 'prefetch'):
            return X('rt.unreachable()' if b in ('unreachable', 'trap') else '()', 100, VOID)
        if b.endswith('_chk'):
            b = b[:-4]
            drop = {'memcpy': 3, 'memmove': 3, 'memset': 3, 'strcpy': 2, 'strcat': 2, 'strncpy': 3, 'strncat': 3, 'strlcpy': 3, 'strlcat': 3}
            args = args[:drop[b]]
        m = re.match(r'rotate(left|right)(8|16|32|64)$', b)
        if m:
            ut = ('int', int(m.group(2)), False)
            return X('%s.rotate_%s(%s)' % (conv(self.rv(args[0]), ut).at(95), m.group(1), conv(self.rv(args[1]), ut).bare()), 100, ut)
        m = re.match(r'(clz|ctz|popcount|ffs|bswap)(ll|l|16|32|64)?$', b)
        if m:
            wide = m.group(2) in ('ll', 'l', '64')
            ut = ULONG if wide else ('int', 16, False) if m.group(2) == '16' else UINT
            v = conv(self.rv(args[0]), ut)
            return conv(X('rt.%s%d(%s)' % (m.group(1), ut[1], v.s), 100, ut if m.group(1) == 'bswap' else INT), t)
        if b in ('inf', 'huge_val', 'inff', 'huge_valf', 'infl', 'huge_vall'):
            return X('rt.INF.to_%s()' % bt(t) if bt(t) != 'f64' else 'rt.INF', 100, t)
        if b in ('nan', 'nanf', 'nanl'):
            return X('rt.NAN.to_%s()' % bt(t) if bt(t) != 'f64' else 'rt.NAN', 100, t)
        proto = self.w.libc_types.get(b)
        if proto is None:
            raise Err('builtin ' + name)
        call = self.w.libc(b, proto)
        xs = [conv(self.rv(a), p) for a, p in zip(args, proto[2])]
        return conv(X(ccall(call, proto[2], xs, proto[1]), 100, proto[1]), t)

    # ---- conditions ---------------------------------------------------------------------------
    def const_cond(self, n):
        n = strip(n)
        if n['kind'] == 'IntegerLiteral':
            return bool(int(n['value']))
        return None

    def cond(self, n, neg=False):
        """`n` as a Blood bool expression."""
        s, p = self.cond_p(n, neg)
        return s

    def cond_p(self, n, neg=False):
        while n['kind'] in ('ParenExpr', 'ConstantExpr') or (n['kind'] in ('ImplicitCastExpr', 'CStyleCastExpr') and n['castKind'] in (
                'IntegralToBoolean', 'PointerToBoolean', 'FloatingToBoolean') and n['inner'][0]['kind'] in ('ParenExpr', 'BinaryOperator', 'UnaryOperator')):
            n = n['inner'][0]
        k = n['kind']
        if k == 'UnaryOperator' and n['opcode'] == '!':
            return self.cond_p(n['inner'][0], not neg)
        if k == 'BinaryOperator':
            op = n['opcode']
            if op in ('&&', '||'):
                if neg:
                    op = '||' if op == '&&' else '&&'
                mine = 20 if op == '&&' else 10
                parts = [self.cond_p(c, neg) for c in n['inner']]
                return (' %s ' % op).join(s if q >= mine else '(' + s + ')' for s, q in parts), mine
            if op in CMP:
                l, r = n['inner']
                a, b = self.rv(l), self.rv(r)
                if bt(a.t) != bt(b.t):
                    b = conv(b, a.t)
                flt = a.t[0] == 'flt'
                if neg:
                    if flt and op not in ('==', '!='):
                        return '!(%s %s %s)' % (a.at(36), op, b.at(36)), 90
                    op = {'<': '>=', '>': '<=', '<=': '>', '>=': '<', '==': '!=', '!=': '=='}[op]
                rhs = b.bare() if b.lit is not None and a.lit is None and b.p != 70 else b.at(36)
                return '%s %s %s' % (a.at(36), op, rhs), 33
        if k == 'CallExpr' and strip(n['inner'][0]).get('ref', {}).get('name') == '__builtin_expect':
            return self.cond_p(n['inner'][1], neg)
        if k in ('ImplicitCastExpr', 'CStyleCastExpr') and n['castKind'] == 'IntegralCast' and strip(n['inner'][0])['kind'] == 'BinaryOperator' \
                and strip(n['inner'][0])['opcode'] in CMP | {'&&', '||'}:
            return self.cond_p(n['inner'][0], neg)
        v = self.rv(n)
        if v.lit is not None:
            return ('true' if bool(v.lit) != neg else 'false'), 100
        return '%s %s %s' % (v.at(36), '==' if neg else '!=', '0.0' if v.t[0] == 'flt' else '0'), 33

    # ---- effects ------------------------------------------------------------------------------
    def eff(self, n):
        """Statement texts evaluating `n` for its side effects only."""
        k = n['kind']
        if k in ('ParenExpr', 'ConstantExpr') or (k in ('ImplicitCastExpr', 'CStyleCastExpr')):
            return self.eff(n['inner'][0])
        if k == 'BinaryOperator':
            op, (l, r) = n['opcode'], n['inner']
            if op == ',':
                return self.eff(l) + self.eff(r)
            if op == '=':
                if strip(r)['kind'] == 'ConditionalOperator' and self.T(n)[0] == 'rec':
                    pass
                return [self.write(self.lv(l), self.rv(r))]
            if op in ('&&', '||'):
                e = self.eff(r)
                return ['if %s { %s }' % (self.cond(l, op == '||'), '; '.join(e) or '()')]
            return self.eff(l) + self.eff(r)
        if k == 'CompoundAssignOperator':
            pre, lv, v = self.compound(n)
            if pre:
                return ['{ %s }' % '; '.join(pre + [self.write(lv, v)])]
            return [self.write(lv, v)]
        if k == 'UnaryOperator':
            if n['opcode'] in ('++', '--'):
                pre, lv = self.stabilise(self.lv(n['inner'][0]))
                st = self.write(lv, self.step(self.read(lv), n['opcode']))
                return ['{ %s }' % '; '.join(pre + [st])] if pre else [st]
            return self.eff(n['inner'][0])
        if k == 'ConditionalOperator':
            c, a, b = n['inner']
            x, y = '; '.join(self.eff(a)) or '()', '; '.join(self.eff(b)) or '()'
            return ['if %s { %s } else { %s }' % (self.cond(c), x, y)]
        if k == 'CallExpr':
            pre, v = self.call_parts(n)
            if v.s == '()' or v.t[0] == 'rec':
                return pre
            return pre + [v.s if v.t == VOID else '{ let _ = %s }' % v.s]
        if k == 'StmtExpr':
            save, self.out, ind, self.ind = self.out, [], self.ind, 0
            for s in n['inner'][0].get('inner', []):
                self.stmt(s, frozenset())
            lines, self.out, self.ind = self.out, save, ind
            return ['{\n%s\n}' % '\n'.join(lines)]
        if k in ('DeclRefExpr', 'IntegerLiteral', 'StringLiteral', 'FloatingLiteral', 'CharacterLiteral',
                 'UnaryExprOrTypeTraitExpr', 'MemberExpr', 'ArraySubscriptExpr', 'PredefinedExpr'):
            out = []
            for c in n.get('inner', ()):
                if k != 'UnaryExprOrTypeTraitExpr' and c.get('kind') and c['kind'] != 'StringLiteral':
                    out += self.eff(c)
            return out
        return ['{ let _ = %s }' % self.rv(n).s]

    # ---- initialisers -------------------------------------------------------------------------
    def init_lines(self, a, t, n):
        """Statements initialising memory at `a`."""
        n0 = n
        while n0['kind'] in ('ParenExpr', 'ConstantExpr'):
            n0 = n0['inner'][0]
        size = self.ty.size(t)
        if t[0] == 'arr' and n0['kind'] in ('StringLiteral', 'InitListExpr') or t[0] == 'rec' and n0['kind'] == 'InitListExpr':
            data = self.w.const_blob(self, t, n0) if size > 32 or t[0] == 'arr' else None
            if data == 0:
                return ['rt.zero(%s, %d)' % (a.s, size)]
            if data is not None:
                return ['rt.copy(%s, %s, %d)' % (a.s, data, size)]
            out = ['rt.zero(%s, %d)' % (a.s, size)]
            self.init_into(Addr(a), t, n0, out)
            return out
        return [self.store(a, t, self.rv(n0))]

    def init_into(self, a, t, n, out):
        while n['kind'] in ('ParenExpr', 'ConstantExpr'):
            n = n['inner'][0]
        if n['kind'] == 'ImplicitValueInitExpr':
            return
        if t[0] == 'arr' and n['kind'] == 'InitListExpr':
            for i, c in enumerate(self.elems(n)):
                self.init_into(a.plus(i * self.ty.size(t[1])), t[1], c, out)
            return
        if t[0] == 'arr' and n['kind'] == 'StringLiteral':
            out.append('rt.copy(%s, %s, %d)' % (a.x().s, self.w.string(n['value'], self.T(n)), min(self.ty.size(t), self.ty.size(self.T(n)))))
            return
        if t[0] == 'rec' and n['kind'] == 'InitListExpr':
            for (off, ft, bits), c in self.w.record_items(self.ty, t, n):
                if bits:
                    out.append(self.write(LV('bit', ft, addr=a.plus(off), bits=bits), self.rv(c)))
                else:
                    self.init_into(a.plus(off), ft, c, out)
            return
        if n['kind'] == 'InitListExpr':
            if n.get('inner'):
                self.init_into(a, t, n['inner'][0], out)
            return
        out.append(self.store(a.x(), t, self.rv(n)))

    @staticmethod
    def elems(n):
        if 'array_filler' in n:
            return n['array_filler'][1:]
        return n.get('inner', [])

    # ---- jumps --------------------------------------------------------------------------------
    def jump(self, T, ft, pending=False):
        if T in ft:
            if pending:
                self.line('jmp = 0')
            return
        if not self.frames:
            raise (NeedWrap(T) if T[0] == 'brk' else Unstructured(T))
        f = self.frames[-1]
        if T in f.brk or T in f.cont:
            if pending:
                self.line('jmp = 0')
            if T in f.brk:
                self.line('break')
            else:
                if f.cont_code:
                    f.cont_code(T)
                self.line('continue')
            return
        for i in range(len(self.frames) - 2, -1, -1):
            g = self.frames[i]
            if T in g.brk or T in g.cont:
                break
        else:
            raise (NeedWrap(T) if T[0] == 'brk' else Unstructured(T))
        self.uses_jmp = True
        if not pending:
            self.line('jmp = %d' % self.jids.setdefault(T, len(self.jids) + 1))
        self.line('break')
        if T not in f.esc:
            f.esc.append(T)

    def after(self, frame, ft):
        """Just outside a loop: forward the jumps that left it for somewhere further out."""
        for T in frame.esc:
            self.line('if jmp == %d {' % self.jids[T])
            self.ind += 1
            self.jump(T, frozenset(), True) if T not in ft else self.jump(T, ft, True)
            self.ind -= 1
            self.line('}')

    def once(self, frame, body, ft):
        """A run-once loop: `break` leaves it."""
        self.line('while true {')
        self.ind += 1
        self.frames.append(frame)
        body()
        self.line('break')
        self.frames.pop()
        self.ind -= 1
        self.line('}')
        self.after(frame, ft)

    # ---- statements ---------------------------------------------------------------------------
    def block(self, n, ft):
        self.ind += 1
        mark = len(self.out)
        self.emit_list(n.get('inner', []) if n['kind'] == 'CompoundStmt' else [n], ft, n)
        self.ind -= 1
        return len(self.out) > mark

    def emit_list(self, stmts, ft, node=None):
        if node is not None and id(node) in self.dispatch_nodes or node is None and id(self.f['body']) in self.dispatch_nodes:
            return self.emit_dispatch(stmts, ft)
        items = []
        for s in stmts:
            while s['kind'] == 'LabelStmt':
                if s['declId'] in self.gotos:
                    items.append(('L', ('lab', s['declId'])))
                s = s['inner'][0]
            items.append(('S', s))
        self.emit_items(items, ft)

    def emit_items(self, items, ft):
        pos = {T: i for i, (k, T) in enumerate(items) if k == 'L'}
        if not pos:
            for i, (_, s) in enumerate(items):
                self.stmt(s, ft if i == len(items) - 1 else frozenset())
            return
        ivs = []
        srcs = {}
        for i, (k, s) in enumerate(items):
            if k == 'S':
                for g in self.gotos_in(s):
                    if g in pos:
                        srcs.setdefault(g, []).append(i)
        for T, p in pos.items():
            s = srcs.get(T, [])
            fwd, back = [i for i in s if i < p], [i for i in s if i > p]
            if fwd:
                ivs.append(['f', min(fwd), p, T])
            if back:
                ivs.append(['b', p, max(back) + 1, T])
        changed = True
        while changed:
            changed = False
            for A in ivs:
                for B in ivs:
                    if A[1] < B[1] < A[2] < B[2]:
                        if B[0] == 'f':
                            B[1] = A[1]
                        elif A[0] == 'b':
                            A[2] = B[2]
                        else:
                            return self.emit_dispatch_items(items, ft)
                        changed = True
        self.emit_range(items, 0, len(items), sorted(ivs, key=lambda v: (v[1], -v[2], v[0] == 'f')), ft)

    def emit_range(self, items, lo, hi, ivs, ft):
        """Emit items[lo:hi]; `ivs` are the intervals nested inside, outermost first."""
        def ft_at(i):
            out = set()
            while i < len(items) and items[i][0] == 'L':
                out.add(items[i][1])
                i += 1
            if i == len(items):
                out |= ft
            return frozenset(out)
        i = lo
        while i < hi:
            here = [v for v in ivs if v[1] == i]
            if here:
                v = here[0]
                inner = [w for w in ivs if w is not v and w[1] >= v[1] and w[2] <= v[2]]
                ivs = [w for w in ivs if w is not v and w not in inner]
                f = Frame(brk=[v[3]]) if v[0] == 'f' else Frame(cont=[v[3]])
                self.once(f, lambda: self.emit_range(items, v[1], v[2], inner, ft), ft_at(v[2]))
                i = v[2]
                continue
            k, s = items[i]
            if k == 'S':
                self.stmt(s, ft_at(i + 1))
            i += 1

    def gotos_in(self, n):
        c = n.get('_g')
        if c is None:
            c = {('lab', x['targetLabelDeclId']) for x in walk(n) if x['kind'] == 'GotoStmt'}
            n['_g'] = c
        return c

    def stmt(self, n, ft):
        m = getattr(self, 'st_' + n['kind'], None)
        if m:
            return m(n, ft)
        for s in self.eff(n):
            self.line(s)

    def st_NullStmt(self, n, ft):
        pass

    def st_AttributedStmt(self, n, ft):
        self.stmt(n['inner'][-1], ft)

    def st_CompoundStmt(self, n, ft):
        if self.hoist or not any(c['kind'] == 'DeclStmt' for c in n.get('inner', [])):
            self.emit_list(n.get('inner', []), ft, n)
            return
        self.line('{')
        self.block(n, ft)
        self.line('}')

    def st_LabelStmt(self, n, ft):
        self.emit_list([n], ft)

    def st_DeclStmt(self, n, ft):
        for d in n['inner']:
            if d['kind'] != 'VarDecl':
                continue
            self.declare(d)

    def declare(self, d):
        t = self.T(d)
        inits = [c for c in d.get('inner', []) if 'Attr' not in c['kind']] if 'init' in d else []
        init = inits[-1] if inits else None
        if d.get('storageClass') == 'static':
            self.locals[d['id']] = ('static', self.w.local_static(self, d, t, init), t)
            return
        if d.get('storageClass') == 'extern':
            return
        if t[0] == 'arr' and t[2] == 'vla':
            count = conv(self.rv(d['inner'][0]), ULONG) if d.get('inner') else None
            name = self.fresh(d['name'])
            self.uses_alloca = True
            self.hoisted.append((name, PTR))
            self.hoisted.append((name + '_n', ULONG))
            raise Err('variable-length array %s in %s' % (d['name'], self.f['name']))
        if t[0] in ('arr', 'rec') or d['id'] in self.taken:
            off = self.reserve(*self.ty.size_align(t))
            self.locals[d['id']] = ('mem', off, t)
            if init:
                for s in self.init_lines(self.fpa(off), t, init):
                    self.line(s)
            return
        name = self.fresh(d['name'])
        if init is not None and init['kind'] == 'InitListExpr':
            init = init['inner'][0] if init.get('inner') else None
        self.locals[d['id']] = ('reg', name, t)
        v = conv(self.rv(init), t).bare() if init is not None else None
        own = v is not None and any(x['kind'] == 'DeclRefExpr' and x['ref']['id'] == d['id'] for x in walk(init))
        if own and not self.hoist:              # `int x = f(x)`: macros do this
            self.line('let %s: %s = %s' % (name, bt(t), zero(t)))
            self.line('%s = %s' % (name, v))
        elif self.hoist:
            self.hoisted.append((name, t))
            if v is not None:
                self.line('%s = %s' % (name, v))
        else:
            self.line('let %s: %s = %s' % (name, bt(t), v if v is not None else zero(t)))

    def emit_return(self, n):
        if n is not None and self.ret[0] == 'rec':
            self.line(self.copy(X('sret_', 100, PTR), self.rv(n), self.ty.size(self.ret)))
            self.line('\x01')
            self.line('return')
            return
        if n is None or self.ret == VOID:
            if n is not None:
                for s in self.eff(n):
                    self.line(s)
            self.line('\x01')
            self.line('return' if self.ret[0] in ('void', 'rec') else 'return ' + zero(self.ret))
            return
        v = conv(self.rv(n), self.ret)
        if v.lit is None and not re.match(r'\w+$', v.s) and (self.frame_size or self.uses_alloca):
            # The frame must outlive the expression, so name the result before releasing it.
            self.line('{')
            self.line('    let v_: %s = %s' % (bt(self.ret), v.s))
            self.line('    \x01')
            self.line('    return v_')
            self.line('}')
            return
        self.line('\x01')
        self.line('return ' + v.s)

    def st_ReturnStmt(self, n, ft):
        c = n.get('inner')
        self.emit_return(c[0] if c else None)

    def st_BreakStmt(self, n, ft):
        self.jump(('brk', self.brk[-1]), ft)

    def st_ContinueStmt(self, n, ft):
        self.jump(('cont', self.cnt[-1]), ft)

    def st_GotoStmt(self, n, ft):
        self.jump(('lab', n['targetLabelDeclId']), ft)

    brk, cnt = (), ()

    def st_IfStmt(self, n, ft):
        c = n['inner']
        k = self.const_cond(c[0])
        labels = any(x['kind'] == 'LabelStmt' for x in walk(n))
        if k is not None and not labels:
            if k:
                self.stmt(c[1], ft)
            elif len(c) > 2:
                self.stmt(c[2], ft)
            return
        self.line('if %s {' % self.cond(c[0]))
        self.block(c[1], ft)
        if len(c) > 2:
            self.line('} else {')
            if not self.block(c[2], ft):
                self.out.pop()
        self.line('}')

    def loop(self, n, head, frame, body):
        self.line(head)
        self.ind += 1
        self.frames.append(frame)
        self.brk, self.cnt = self.brk + (id(n),), self.cnt + (id(n),)
        body()
        self.brk, self.cnt = self.brk[:-1], self.cnt[:-1]
        self.frames.pop()
        self.ind -= 1
        self.line('}')

    def loop_body(self, b, T):
        self.ind -= 1
        self.block(b, frozenset([T]))
        self.ind += 1

    def st_WhileStmt(self, n, ft):
        c, b = n['inner'][-2:]
        T = ('cont', id(n))
        fr = Frame(brk=[('brk', id(n))], cont=[T])
        self.loop(n, 'while %s {' % ('true' if self.const_cond(c) else self.cond(c)), fr, lambda: self.loop_body(b, T))
        self.after(fr, ft)

    def st_ForStmt(self, n, ft):
        init, _, c, inc, b = n['inner']
        scoped = init.get('kind') == 'DeclStmt' and not self.hoist
        if scoped:
            self.line('{')
            self.ind += 1
        if init.get('kind'):
            self.stmt(init, frozenset())
        T = ('cont', id(n))

        def step(_=None):
            if inc.get('kind'):
                for s in self.eff(inc):
                    self.line(s)
        fr = Frame(brk=[('brk', id(n))], cont=[T], cont_code=step)

        def body():
            self.loop_body(b, T)
            step()
        self.loop(n, 'while %s {' % (self.cond(c) if c.get('kind') else 'true'), fr, body)
        self.after(fr, ft)
        if scoped:
            self.ind -= 1
            self.line('}')

    def st_DoStmt(self, n, ft):
        b, c = n['inner']
        T = ('cont', id(n))
        k = self.const_cond(c)
        inner_loop_jumps = any(x['kind'] in ('BreakStmt', 'ContinueStmt', 'GotoStmt') for x in walk(b))
        if k is False and not inner_loop_jumps:
            self.stmt(b, ft)
            return

        def again(_=None):
            if k is None:
                self.line('if %s { break }' % self.cond(c, True))
            elif not k:
                self.line('break')
        fr = Frame(brk=[('brk', id(n))], cont=[T], cont_code=again)

        def body():
            self.loop_body(b, T)
            again()
        self.loop(n, 'while true {', fr, body)
        self.after(fr, ft)

    # ---- switch -------------------------------------------------------------------------------
    def switch_items(self, n):
        """The body as a flat list of ('C', value | None), ('L', target) and ('S', stmt)."""
        b = n['inner'][-1]
        items = []
        for s in (b.get('inner', []) if b['kind'] == 'CompoundStmt' else [b]):
            while s['kind'] in ('CaseStmt', 'DefaultStmt', 'LabelStmt'):
                if s['kind'] == 'LabelStmt':
                    if s['declId'] in self.gotos:
                        items.append(('L', ('lab', s['declId'])))
                elif s['kind'] == 'DefaultStmt':
                    items.append(('C', None))
                else:
                    lo = self.rv(s['inner'][0]).lit
                    hi = self.rv(s['inner'][1]).lit if len(s['inner']) > 2 else lo
                    if hi - lo > 1000:
                        raise Err('wide case range')
                    for v in range(lo, hi + 1):
                        items.append(('C', v))
                s = s['inner'][-1]
            items.append(('S', s))
        return items

    def ends(self, s):
        k = s['kind']
        if k in ('BreakStmt', 'ContinueStmt', 'GotoStmt', 'ReturnStmt'):
            return True
        if k == 'CompoundStmt':
            return bool(s.get('inner')) and self.ends(s['inner'][-1])
        if k == 'IfStmt':
            return len(s['inner']) > 2 and self.ends(s['inner'][1]) and self.ends(s['inner'][2])
        if k == 'CallExpr':
            c = strip(s['inner'][0])
            return c['kind'] == 'DeclRefExpr' and c['ref']['name'] in self.w.noreturn
        if k == 'LabelStmt':
            return self.ends(s['inner'][0])
        return False

    def st_SwitchStmt(self, n, ft):
        if id(n) in self.dispatch_nodes or id(n['inner'][-1]) in self.dispatch_nodes:
            return self.emit_dispatch([n], ft, opened=True)
        top = self.top_cases(n['inner'][-1])
        if any(id(c) not in top for c in self.own_cases(n['inner'][-1])):
            return self.emit_dispatch([n], ft, opened=True)      # `case` inside a nested statement
        T = ('brk', id(n))
        if id(n) not in self.wrap:
            snap = (len(self.out), self.ind, len(self.frames), [list(f.esc) for f in self.frames], set(self.names),
                    dict(self.locals), len(self.hoisted), self.brk, self.cnt)
            try:
                return self.switch(n, ft | {T})
            except NeedWrap as e:
                if e.args[0] != T:
                    raise
                self.wrap.add(id(n))
                del self.out[snap[0]:]
                self.ind = snap[1]
                del self.frames[snap[2]:]
                for f, e2 in zip(self.frames, snap[3]):
                    f.esc = e2
                self.names, self.locals = snap[4], snap[5]
                del self.hoisted[snap[6]:]
                self.brk, self.cnt = snap[7], snap[8]
        fr = Frame(brk=[T])
        self.once(fr, lambda: self.switch(n, frozenset([T]) | ft), ft)

    def switch(self, n, ft):
        T = ('brk', id(n))
        x = self.rv(n['inner'][-2])
        items = self.switch_items(n)
        t = self.T(n['inner'][-2])
        segs = []                     # [values, has_default, items]
        for it in items:
            if it[0] == 'C':
                if not segs or segs[-1][2]:
                    segs.append([[], False, []])
                if it[1] is None:
                    segs[-1][1] = True
                else:
                    segs[-1][0].append(it[1])
            elif segs:
                segs[-1][2].append(it)
            elif it[0] == 'S' and it[1]['kind'] == 'DeclStmt':      # in scope, never initialised
                for d in it[1]['inner']:
                    if d['kind'] == 'VarDecl':
                        self.declare(d if d.get('storageClass') else {k: v for k, v in d.items() if k != 'init'})
        self.brk = self.brk + (id(n),)
        runs, cur = [], []
        for i, s in enumerate(segs):
            cur.append(s)
            stm = [y for k, y in s[2] if k == 'S']
            if i == len(segs) - 1 or (stm and self.ends(stm[-1])):
                runs.append(cur)
                cur = []
        # A label reached from another run (or a guarded neighbour) needs the general form.
        home = {}
        for r, run in enumerate(runs):
            for s, seg in enumerate(run):
                for k, y in seg[2]:
                    if k == 'L':
                        home[y] = (r, s)
        for r, run in enumerate(runs):
            for s, seg in enumerate(run):
                for k, y in seg[2]:
                    if k == 'S':
                        for g in self.gotos_in(y):
                            if g in home and home[g] != (r, s):
                                self.brk = self.brk[:-1]
                                if len(segs) > 6:          # nested loops would grow quadratically
                                    return self.emit_dispatch([n], ft, opened=True)
                                return self.switch_as_gotos(n, items, x, t, ft)
        if not runs:
            for s in self.eff(n['inner'][-2]):
                self.line(s)
            self.brk = self.brk[:-1]
            return
        sel = x.s
        if any(len(r) > 1 for r in runs) and not re.match(r'\w+$', sel):
            name = self.fresh('sel')
            if self.hoist:
                self.hoisted.append((name, t))
                self.line('%s = %s' % (name, x.s))
            else:
                self.line('let %s: %s = %s' % (name, bt(t), x.s))
            sel = name
        self.line('match %s {' % sel)
        self.ind += 1
        done = False
        for run in sorted(runs, key=lambda r: any(s[1] for s in r)):
            default = any(s[1] for s in run)
            vals = [v for s in run for v in s[0]]
            done |= default
            self.line('%s => {' % ('_' if default else ' | '.join(lit(v, t).s for v in vals)))
            self.ind += 1
            self.switch_run(run, sel, t, ft)
            self.ind -= 1
            self.line('}')
        if not done:
            self.line('_ => {}')
        self.ind -= 1
        self.line('}')
        self.brk = self.brk[:-1]

    def switch_run(self, run, sel, t, ft):
        if len(run) == 1:
            self.emit_items(run[0][2], ft)
            return
        # Falling through from segment i to i+1: run segment j when entry <= j.
        dflt = next((i for i, s in enumerate(run) if s[1]), None)
        entry = None
        if len(run) > 2 or dflt == 0:
            entry = self.fresh('entry')
            arms = []
            for i, s in enumerate(run):
                if s[0] and i != dflt:
                    arms.append('%s => %di32' % (' | '.join(lit(v, t).s for v in s[0]), i))
            arms.append('_ => %di32' % (dflt if dflt is not None else len(run) - 1))
            src = 'match %s { %s }' % (sel, ', '.join(arms))
            if self.hoist:
                self.hoisted.append((entry, INT))
                self.line('%s = %s' % (entry, src))
            else:
                self.line('let %s: i32 = %s' % (entry, src))
        for i, s in enumerate(run):
            if i == len(run) - 1:
                self.emit_items(s[2], ft)
                break
            if entry:
                c = '%s <= %d' % (entry, i)
            else:
                c = ' || '.join('%s == %s' % (sel, lit(v, t).at(36)) for v in s[0])
            self.line('if %s {' % c)
            self.ind += 1
            self.emit_items(s[2], frozenset())
            self.ind -= 1
            self.line('}')

    def switch_as_gotos(self, n, items, x, t, ft):
        """Cases become labels and the switch itself a set of forward jumps to them."""
        out, table, default, k = [], [], None, 0
        for it in items:
            if it[0] == 'C':
                if not out or out[-1][0] != 'L' or out[-1][1][0] != 'case':
                    out.append(('L', ('case', id(n), k)))
                    k += 1
                T = out[-1][1]
                if it[1] is None:
                    default = T
                else:
                    table.append((it[1], T))
            else:
                out.append(it)
        end = ('brk', id(n))
        head = {'kind': 'SwitchHead', 'x': x, 't': t, 'table': table, 'default': default or end,
                '_g': {T for _, T in table} | {default or end}}
        self.brk = self.brk + (id(n),)
        for k2, y in out:
            if k2 == 'S':
                self.gotos_in(y)
                if any(b['kind'] == 'BreakStmt' for b in self.own_breaks(y)):
                    y['_g'] = y['_g'] | {end}
        self.emit_items([('S', head)] + out + [('L', end)], ft)
        self.brk = self.brk[:-1]

    def own_cases(self, n):
        if n['kind'] in ('CaseStmt', 'DefaultStmt'):
            yield n
        if n['kind'] != 'SwitchStmt':
            for c in n.get('inner', ()):
                if c.get('kind'):
                    yield from self.own_cases(c)

    def top_cases(self, b):
        out = set()
        for s in (b.get('inner', []) if b['kind'] == 'CompoundStmt' else [b]):
            while s['kind'] in ('CaseStmt', 'DefaultStmt', 'LabelStmt'):
                out.add(id(s))
                s = s['inner'][-1]
        return out

    def own_breaks(self, n):
        if n['kind'] == 'BreakStmt':
            yield n
        elif n['kind'] not in ('WhileStmt', 'ForStmt', 'DoStmt', 'SwitchStmt'):
            for c in n.get('inner', ()):
                if c.get('kind'):
                    yield from self.own_breaks(c)

    def st_SwitchHead(self, n, ft):
        by = {}
        for v, T in n['table']:
            by.setdefault(T, []).append(v)
        self.line('match %s {' % n['x'].s)
        self.ind += 1
        for T, vs in by.items():
            if T == n['default']:
                continue
            self.line('%s => {' % ' | '.join(lit(v, n['t']).s for v in vs))
            self.ind += 1
            self.jump(T, ft)
            self.ind -= 1
            self.line('}')
        self.line('_ => {')
        self.ind += 1
        self.jump(n['default'], ft)
        self.ind -= 1
        self.line('}')
        self.ind -= 1
        self.line('}')

    # ---- irreducible control flow -------------------------------------------------------------
    def emit_dispatch(self, stmts, ft, opened=False):
        items = []
        for s in stmts:
            self.open(s, items, opened)
        self.emit_dispatch_items(items, ft)

    def needs_open(self, n):
        return any(x['kind'] == 'LabelStmt' and x['declId'] in self.dispatch_labels for x in walk(n)) \
            or bool(self.opening) and any(True for _ in self.own_cases(n))

    def open(self, s, out, force=False):
        """Flatten `s` into labels, plain statements and conditional jumps."""
        while s['kind'] in ('LabelStmt', 'CaseStmt', 'DefaultStmt'):
            if s['kind'] == 'LabelStmt':
                if s['declId'] in self.gotos:
                    out.append(('L', ('lab', s['declId'])))
            else:
                sw = self.opening[-1]
                T = ('case', sw['me'], sw['n'])
                sw['n'] += 1
                out.append(('L', T))
                if s['kind'] == 'DefaultStmt':
                    sw['default'] = T
                else:
                    lo = self.rv(s['inner'][0]).lit
                    hi = self.rv(s['inner'][1]).lit if len(s['inner']) > 2 else lo
                    sw['table'] += [(v, T) for v in range(lo, hi + 1)]
            s = s['inner'][-1]
        if not force and not self.needs_open(s):
            out.append(('S', s))
            return
        k, me = s['kind'], id(s)
        brk, cont = ('brk', me), ('cont', me)
        jump = lambda T, c=None, neg=False: out.append(('J', (T, c, neg)))
        if k == 'CompoundStmt':
            for c in s.get('inner', []):
                self.open(c, out)
        elif k == 'IfStmt':
            c = s['inner']
            els, end = ('else', me), ('endif', me)
            jump(els if len(c) > 2 else end, c[0], True)
            self.open(c[1], out)
            if len(c) > 2:
                jump(end)
                out.append(('L', els))
                self.open(c[2], out)
            out.append(('L', end))
        elif k in ('WhileStmt', 'ForStmt', 'DoStmt'):
            if k == 'ForStmt':
                init, _, c, inc, b = s['inner']
                if init.get('kind'):
                    out.append(('S', init))
            elif k == 'WhileStmt':
                (c, b), inc = s['inner'][-2:], {}
            else:
                (b, c), inc = s['inner'], {}
            top = ('top', me) if k != 'WhileStmt' else cont
            out.append(('L', top))
            if k != 'DoStmt' and c.get('kind') and self.const_cond(c) is not True:
                jump(brk, c, True)
            out.append(('B', (me, me)))
            self.open(b, out)
            out.append(('E', (me, me)))
            if k != 'WhileStmt':
                out.append(('L', cont))
            if inc.get('kind'):
                out.append(('S', inc))
            if k == 'DoStmt':
                jump(top, c)
            else:
                jump(top)
            out.append(('L', brk))
        elif k == 'SwitchStmt':
            items = []
            self.opening.append({'me': me, 'n': 0, 'table': [], 'default': None})
            b = s['inner'][-1]
            for c in (b.get('inner', []) if b['kind'] == 'CompoundStmt' else [b]):
                self.open(c, items)
            sw = self.opening.pop()
            out.append(('H', (s['inner'][-2], sw['table'], sw['default'] or brk)))
            out.append(('B', (me, None)))
            out.extend(items)
            out.append(('E', (me, None)))
            out.append(('L', brk))
        else:
            raise Err('cannot open %s' % k)

    def emit_dispatch_items(self, items, ft):
        """`pc_` names the next basic block; used only where structured emission is impossible."""
        self.w.note_dispatch(self)
        pc = self.fresh('pc')
        self.hoisted.append((pc, INT))
        blocks, at = [[]], {}
        for it in items:
            if it[0] == 'L':
                if blocks[-1]:
                    blocks.append([])
                at[it[1]] = len(blocks) - 1
            else:
                blocks[-1].append(it)
        last = len(blocks)
        self.line('%s = 0' % pc)

        def go(T):
            self.line('%s = %d' % (pc, at[T]))
        fr = Frame(cont=at, cont_code=go)
        self.line('while true {')
        self.ind += 1
        self.frames.append(fr)
        self.line('match %s {' % pc)
        self.ind += 1
        ctx = (self.brk, self.cnt)
        for i, b in enumerate(blocks):
            self.line(('_' if i == last - 1 else '%di32' % i) + ' => {')
            self.ind += 1
            nxt = frozenset(T for T, j in at.items() if j == i + 1)
            for j, (k, y) in enumerate(b):
                f2 = nxt if j == len(b) - 1 and i + 1 < last else frozenset()
                if k == 'S':
                    self.stmt(y, f2)
                elif k == 'J':
                    T, c, neg = y
                    if c is None:
                        self.jump(T, f2)
                    else:
                        self.line('if %s {' % self.cond(c, neg))
                        self.ind += 1
                        self.jump(T, frozenset())
                        self.ind -= 1
                        self.line('}')
                elif k == 'H':
                    c, table, default = y
                    self.st_SwitchHead({'x': self.rv(c), 't': self.T(c), 'table': table, 'default': default}, frozenset())
                elif k == 'B':
                    self.brk += (y[0],)
                    if y[1] is not None:
                        self.cnt += (y[1],)
                elif k == 'E':
                    self.brk = self.brk[:-1]
                    if y[1] is not None:
                        self.cnt = self.cnt[:-1]
            self.line('break' if i == last - 1 else '%s = %d' % (pc, i + 1))
            self.ind -= 1
            self.line('}')
        self.brk, self.cnt = ctx
        self.ind -= 1
        self.line('}')
        self.frames.pop()
        self.ind -= 1
        self.line('}')
        self.after(fr, ft)


def ccall(call, ps, xs, ret):
    """A libc call. Pointers cross as real pointers: LLVM knows functions like strcmp and assumes
    they touch memory only through pointer arguments, so an address passed as an integer would let
    it merge calls that see different memory."""
    s = '%s(%s)' % (call, ', '.join('rt.p(%s)' % x.s if p[0] == 'ptr' else conv(x, p).bare() for x, p in zip(xs, ps)))
    return 'rt.adr(%s)' % s if ret[0] == 'ptr' else s


def zero(t):
    return '0.0' if t[0] == 'flt' else 'false' if t[0] == 'i1' else '0'
