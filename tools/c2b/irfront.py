"""LLVM IR front end, used for C++: run clang at -O1 without vectorisation and parse the textual IR.

C++ never spells out its destructors, vtables, template instances or overload choices, but clang does
once it has lowered them. A `IRUnit` offers the same attributes as `front.Unit`, so the linker treats
C and C++ sources alike.
"""
import os
import re
import subprocess

from front import Err

IR_FLAGS = ['-w', '-O1', '-fno-vectorize', '-fno-slp-vectorize', '-fno-unroll-loops', '-D_FORTIFY_SOURCE=0',
            '-U__ARM_NEON', '-U__ARM_NEON__', '-U__ARM_FEATURE_CRC32', '-U__SIZEOF_INT128__', '-DPNG_ARM_NEON_OPT=0',
            '-fno-discard-value-names', '-fno-stack-protector', '-fno-objc-msgsend-selector-stubs', '-S', '-emit-llvm']

TOK = re.compile(r'''\s*(?:
    (c"(?:[^"])*")|                                  # byte string
    ([@%](?:"[^"]*"|[-\w$.]+))|                      # name
    (-?\d+\.\d+(?:e[+-]?\d+)?|0x[KLMHR]?[0-9A-Fa-f]+)|   # float
    (-?\d+)|                                         # int
    (\.\.\.)|
    ([A-Za-z_][\w.]*)|                               # word
    (\#\d+)|(![\w.]*)|("[^"]*")|(\S))''', re.X)


def toks(s):
    out, i, n = [], 0, len(s)
    while i < n:
        m = TOK.match(s, i)
        if not m:
            break
        out.append(m.group(m.lastindex))
        i = m.end()
    return out


LINKAGE = {'private', 'internal', 'available_externally', 'linkonce', 'weak', 'common', 'appending', 'extern_weak',
           'linkonce_odr', 'weak_odr', 'external'}
SKIP = {'dso_local', 'dso_preemptable', 'default', 'hidden', 'protected', 'unnamed_addr', 'local_unnamed_addr', 'thread_local',
        'externally_initialized', 'fastcc', 'ccc', 'coldcc', 'noundef', 'nonnull', 'noalias', 'nocapture', 'readonly', 'writeonly',
        'readnone', 'returned', 'nofree', 'nest', 'immarg', 'inreg', 'dead_on_unwind', 'writable', 'swiftself', 'noext', 'tail', 'nneg',
        'nuw', 'nsw', 'exact', 'disjoint', 'inbounds', 'volatile', 'atomic', 'nusw', 'samesign',
        'fast', 'nnan', 'ninf', 'nsz', 'arcp', 'contract', 'afn', 'reassoc', 'allocptr', 'allocalign', 'signext', 'zeroext'}
SKIP_PAREN = {'dereferenceable', 'dereferenceable_or_null', 'align', 'captures', 'range', 'byval', 'sret', 'elementtype', 'nofpclass',
              'initializes', 'thread_local', 'inrange'}

PTR = ('ptr',)
VOID = ('void',)


class P:
    """A cursor over tokens."""

    def __init__(self, text, unit):
        self.t, self.i, self.u = toks(text), 0, unit

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else None

    def next(self):
        self.i += 1
        return self.t[self.i - 1]

    def eat(self, x):
        if self.peek() == x:
            self.i += 1
            return True
        return False

    def want(self, x):
        if self.next() != x:
            raise Err('IR: expected %r at %r' % (x, ' '.join(map(str, self.t[max(0, self.i - 8):self.i + 6]))))

    def parens(self):
        depth = 0
        while True:
            t = self.next()
            depth += (t == '(') - (t == ')')
            if depth == 0:
                return

    def attrs(self):
        """Skip attributes, remembering the ones that matter to the calling convention."""
        out = {}
        while True:
            t = self.peek()
            if t in ('byval', 'sret'):
                self.i += 1
                self.want('(')
                out[t] = self.type()
                self.want(')')
            elif t in SKIP_PAREN:
                self.i += 1
                if self.peek() == '(':
                    self.parens()
                elif t == 'align':
                    self.i += 1
            elif t in SKIP:
                if t in ('signext', 'thread_local'):
                    out[t] = True
                self.i += 1
            elif t and (t[0] == '#' or t[0] == '"'):
                self.i += 1
                if self.eat('='):
                    self.i += 1
            else:
                return out

    def type(self):
        t = self.next()
        if t == 'ptr':
            r = PTR
        elif t[0] == 'i' and t[1:].isdigit():
            r = ('i', int(t[1:]))
        elif t in ('float', 'double', 'void', 'label', 'metadata', 'half', 'opaque'):
            r = (t,)
        elif t == '[':
            n = int(self.next())
            self.want('x')
            r = ('arr', n, self.type())
            self.want(']')
        elif t == '{' or (t == '<' and self.peek() == '{'):
            packed = t == '<'
            if packed:
                self.i += 1
            fs = []
            while not self.eat('}'):
                fs.append(self.type())
                self.eat(',')
            if packed:
                self.want('>')
            r = ('st', packed, tuple(fs))
        elif t[0] == '%':
            r = ('named', t)
        elif t == '<':
            raise Err('IR: vector type')
        else:
            raise Err('IR: type %r' % t)
        while self.peek() == '(' :              # function type, as in calls through `T (args)`
            self.i += 1
            ps, var = [], False
            while not self.eat(')'):
                if self.eat('...'):
                    var = True
                else:
                    ps.append(self.type())
                    self.attrs()
                self.eat(',')
            r = ('fnty', r, tuple(ps), var)
        return r

    def value(self, ty):
        """A constant or a use of a local."""
        t = self.next()
        c = t[0]
        if c == '%':
            return ('loc', t)
        if c == '@':
            return ('glob', unq(t))
        if t == 'true' or t == 'false':
            return ('int', int(t == 'true'))
        if t in ('null', 'zeroinitializer', 'undef', 'poison', 'none'):
            return ('zero',)
        if c == '-' and len(t) > 1 or c.isdigit():
            if ty[0] in ('float', 'double'):
                if t.startswith('0x'):
                    import struct
                    return ('fp', struct.unpack('>d', int(t[2:], 16).to_bytes(8, 'big'))[0], int(t[2:], 16))
                return ('fp', float(t), None)
            return ('int', int(t))
        if c == 'c' and t[1:2] == '"':
            return ('str', unescape(t[2:-1]))
        if t in ('[', '{') or (t == '<' and self.peek() == '{'):
            close = {'[': ']', '{': '}', '<': '}'}[t]
            if t == '<':
                self.i += 1
            items = []
            while not self.eat(close):
                et = self.type()
                self.attrs()
                items.append((et, self.value(et)))
                self.eat(',')
            if t == '<':
                self.want('>')
            return ('agg', items)

        if t == 'getelementptr':
            self.attrs()
            self.want('(')
            src = self.type()
            self.want(',')
            args = []
            while not self.eat(')'):
                self.attrs()
                et = self.type()
                self.attrs()
                args.append((et, self.value(et)))
                self.eat(',')
            return ('gep', src, args)
        if t in ('ptrtoint', 'inttoptr', 'bitcast', 'trunc', 'zext', 'sext', 'addrspacecast'):
            self.attrs()
            self.want('(')
            et = self.type()
            v = self.value(et)
            self.want('to')
            to = self.type()
            self.want(')')
            return ('cast', t, et, v, to)
        if t in ('add', 'sub', 'mul', 'xor', 'and', 'or', 'shl', 'lshr', 'ashr'):
            self.attrs()
            self.want('(')
            et = self.type()
            a = self.value(et)
            self.want(',')
            self.type()
            b = self.value(et)
            self.want(')')
            return ('bin', t, et, a, b)
        raise Err('IR: value %r near %r' % (t, ' '.join(self.t[max(0, self.i - 6):self.i + 6])))

    def tv(self):
        self.attrs()
        ty = self.type()
        self.attrs()
        return ty, self.value(ty)


def unq(n):
    n = n[2:-1] if n[1:2] == '"' else n[1:]
    # `fopen$DARWIN_EXTSN` and friends name the plain function on arm64.
    return re.sub(r'\$[A-Z]\w*$', '', n[4:]) if n.startswith('\\01_') else n


def unescape(s):
    out, i = bytearray(), 0
    while i < len(s):
        if s[i] == '\\':
            if s[i + 1] == '\\':
                out.append(92)
                i += 2
            else:
                out.append(int(s[i + 1:i + 3], 16))
                i += 3
        else:
            out.append(ord(s[i]))
            i += 1
    return bytes(out)


class IRTypes:
    """Layouts under the arm64 Darwin data layout."""

    def __init__(self):
        self.named = {}
        self.cache = {}

    def parse(self, t):
        return t                       # already a tuple: interface types are built by ctype()

    def real(self, t):
        while t[0] == 'named':
            t = self.named[t[1]]
        return t

    def size_align(self, t):
        r = self.cache.get(t)
        if r is None:
            r = self.cache[t] = self._sa(self.real(t))
        return r

    def _sa(self, t):
        k = t[0]
        if k == 'ptr' or k == 'double':
            return 8, 8
        if k == 'float':
            return 4, 4
        if k == 'i':
            b = 1
            while b * 8 < t[1]:
                b *= 2
            return b, b
        if k == 'arr':
            s, a = self.size_align(t[2])
            return s * t[1], a
        if k == 'st':
            off, al = 0, 1
            for f in t[2]:
                s, a = self.size_align(f)
                if t[1]:
                    a = 1
                off = (off + a - 1) // a * a + s
                al = max(al, a)
            return (off + al - 1) // al * al, al
        raise Err('IR: size of %r' % (t,))

    def size(self, t):
        return self.size_align(t)[0]

    def offset(self, t, i):
        t = self.real(t)
        if t[0] == 'arr':
            return self.size(t[2]) * i, t[2]
        off = 0
        for j, f in enumerate(t[2]):
            s, a = self.size_align(f)
            off = off if t[1] else (off + a - 1) // a * a
            if j == i:
                return off, f
            off += s
        raise Err('IR: field %d' % i)

    def leaves(self, t, base=0):
        """Scalars of an aggregate as [(offset, type)]."""
        t = self.real(t)
        if t[0] in ('arr', 'st'):
            out = []
            for i in range(t[1] if t[0] == 'arr' else len(t[2])):
                o, f = self.offset(t, i)
                out += self.leaves(f, base + o)
            return out
        return [(base, t)]


class IRUnit:
    ir = True

    def __init__(self, path):
        self.path = path
        self.types = IRTypes()
        self.funcs, self.vars, self.protos, self.alias, self.ctors = {}, {}, {}, {}, []
        self.decls = {}                # external functions: name -> (ret, params, variadic, attrs)
        self.nounwind = set()
        self.enumvals = {}


HEAD = re.compile(r'^(?:define|declare)\b')


def parse_head(u, line):
    p = P(line, u)
    p.next()
    link, rattrs = None, {}
    while True:
        t = p.peek()
        if t in LINKAGE:
            link = t
            p.i += 1
        elif t in SKIP or t in SKIP_PAREN or t and t[0] == '#':
            rattrs.update(p.attrs())
        else:
            break
    ret = p.type() if p.peek(1) != '(' or p.peek()[0] != '@' else VOID
    name = unq(p.next())
    p.want('(')
    ps, var, n = [], False, 0
    while not p.eat(')'):
        if p.eat('...'):
            var = True
        else:
            ty = p.type()
            at = p.attrs()
            nm = None
            if p.peek() and p.peek()[0] == '%':
                nm = p.next()
            else:
                nm = '%%%d' % n
                n += 1
            if nm[1:].isdigit():
                n = int(nm[1:]) + 1
            ps.append((nm, ty, at))
        p.eat(',')
    groups = [t for t in p.t[p.i:] if t[0] == '#']
    return {'name': name, 'ret': ret, 'params': ps, 'variadic': var, 'link': link, 'groups': groups, 'inline': False, 'rattrs': rattrs,
            'personality': 'personality' in p.t}


def parse_ir(path_ll, u):
    with open(path_ll, encoding='latin-1') as f:
        lines = f.read().split('\n')
    i, n = 0, len(lines)
    groups, raw_globals = {}, []
    while i < n:
        ln = lines[i]
        i += 1
        if not ln or ln[0] in ';!s':
            continue
        if ln[0] == '%':
            name, body = ln.split(' = type ', 1)
            u.types.named[name] = P(body, u).type()
        elif ln[0] == '@':
            raw_globals.append(ln)
        elif ln.startswith('attributes'):
            m = re.match(r'attributes (#\d+) = \{(.*)\}', ln)
            groups[m.group(1)] = set(re.findall(r'(?<!")\b[a-z_]+\b(?!")', re.sub(r'"[^"]*"(="[^"]*")?', '', m.group(2))))
        elif ln.startswith('declare'):
            h = parse_head(u, ln)
            u.decls[h['name']] = h
        elif ln.startswith('define'):
            h = parse_head(u, ln)
            body = []
            while lines[i] != '}':
                body.append(lines[i])
                i += 1
            i += 1
            h['text'] = body
            h['static'] = h['link'] in ('private', 'internal')
            h['lazy'] = h['link'] in ('linkonce_odr', 'linkonce', 'weak_odr', 'available_externally')
            u.funcs[h['name']] = h
    for h in list(u.funcs.values()) + list(u.decls.values()):
        at = set().union(*(groups.get(g, set()) for g in h['groups']), set())
        h['noreturn'] = 'noreturn' in at
        h['nounwind'] = 'nounwind' in at
    u.groups = groups
    for ln in raw_globals:
        name, body = ln.split(' = ', 1)
        name = unq(name)
        p = P(body, u)
        link, alias, tls = None, False, False
        while True:
            t = p.peek()
            if t in LINKAGE:
                link = t
                p.i += 1
            elif t in ('constant', 'global'):
                p.i += 1
                break
            elif t == 'alias':
                p.i += 1
                alias = True
                break
            elif t in SKIP or t in SKIP_PAREN:
                p.attrs()
            else:
                raise Err('IR: global %s' % ln[:120])
        ty = p.type()
        if alias:
            p.want(',')
            p.type()
            u.alias[name] = p.value(PTR)
            continue
        ext = link in ('external', 'extern_weak')
        init = None if ext else p.value(ty)
        if name == 'llvm.global_ctors':
            u.ctors = [(e[1][1][0][1][1], e[1][1][1][1][1]) for e in init[1]] if init[0] == 'agg' else []
            continue
        if name.startswith('llvm.'):
            continue
        m = re.search(r', align (\d+)', body)
        u.vars[name] = {'name': name, 'type': ty, 'init': init, 'static': link in ('private', 'internal'), 'extern': ext,
                        'align': int(m.group(1)) if m else 1, 'lazy': link in ('linkonce_odr', 'weak_odr', 'linkonce'), 'cstr': init and init[0] == 'str'}
    return u


CONT = re.compile(r'^\s+(cleanup|catch |filter |to label )')


def blocks_of(f, u):
    """Parse a function body: ordered {label: [instruction]}, instructions being dicts."""
    n = 0
    for nm, _, _ in f['params']:
        if nm[1:].isdigit():
            n = max(n, int(nm[1:]) + 1)
    out, cur, first = {}, None, True
    lines = f['text']
    i = 0
    while i < len(lines):
        ln = lines[i]
        i += 1
        if not ln.strip() or ln[0] == ';':
            continue
        if ln[0] != ' ':
            m = re.match(r'("[^"]*"|[-\w$.]+):', ln)
            cur = out['%' + m.group(1)] = []
            continue
        if cur is None:
            cur = out['%%%d' % n] = []             # unnamed entry block
        if ln.rstrip().endswith('['):
            while not lines[i].strip().startswith(']'):
                ln += ' ' + lines[i]
                i += 1
            ln += ' ]'
            i += 1
        while i < len(lines) and CONT.match(lines[i]):
            ln += ' ' + lines[i]
            i += 1
        cur.append(parse_inst(ln, u))
    return out


BIN = {'add', 'sub', 'mul', 'udiv', 'sdiv', 'urem', 'srem', 'shl', 'lshr', 'ashr', 'and', 'or', 'xor', 'fadd', 'fsub', 'fmul', 'fdiv', 'frem'}
CAST = {'trunc', 'zext', 'sext', 'fptrunc', 'fpext', 'fptoui', 'fptosi', 'uitofp', 'sitofp', 'ptrtoint', 'inttoptr', 'bitcast', 'addrspacecast'}


def parse_inst(ln, u):
    cut = ln.find(', !')
    if cut > 0 and '"' not in ln[cut:]:
        ln = ln[:cut]
    p = P(ln, u)
    d = {'def': None}
    if p.peek()[0] == '%' and p.peek(1) == '=':
        d['def'] = p.next()
        p.next()
    while p.peek() in ('tail', 'musttail', 'notail'):
        p.i += 1
    op = d['op'] = p.next()
    if op in BIN:
        p.attrs()
        d['ty'] = p.type()
        d['a'] = p.value(d['ty'])
        p.want(',')
        d['b'] = p.value(d['ty'])
    elif op in CAST:
        p.attrs()
        d['from'] = p.type()
        d['a'] = p.value(d['from'])
        p.want('to')
        d['ty'] = p.type()
    elif op == 'fneg' or op == 'freeze':
        p.attrs()
        d['ty'] = p.type()
        d['a'] = p.value(d['ty'])
    elif op in ('icmp', 'fcmp'):
        p.attrs()
        d['pred'] = p.next()
        d['from'] = p.type()
        d['a'] = p.value(d['from'])
        p.want(',')
        d['b'] = p.value(d['from'])
        d['ty'] = ('i', 1)
    elif op == 'select':
        p.attrs()
        d['c'] = p.tv()[1]
        p.want(',')
        d['ty'], d['a'] = p.tv()
        p.want(',')
        d['b'] = p.tv()[1]
    elif op == 'load':
        p.attrs()
        d['ty'] = p.type()
        p.want(',')
        d['p'] = p.tv()[1]
    elif op == 'store':
        d['ty'], d['v'] = p.tv()
        p.want(',')
        d['p'] = p.tv()[1]
    elif op == 'getelementptr':
        p.attrs()
        d['src'] = p.type()
        d['ty'] = PTR
        d['args'] = []
        while p.eat(','):
            d['args'].append(p.tv())
    elif op == 'alloca':
        d['elem'] = p.type()
        d['ty'] = PTR
        d['n'] = None
        d['align'] = 8
        while p.eat(','):
            if p.peek() == 'align':
                p.next()
                d['align'] = int(p.next())
            else:
                d['n'] = p.tv()
    elif op == 'phi':
        p.attrs()
        d['ty'] = p.type()
        d['in'] = []
        while p.eat('['):
            v = p.value(d['ty'])
            p.want(',')
            d['in'].append((v, p.next()))
            p.want(']')
            p.eat(',')
    elif op == 'br':
        if p.eat('label'):
            d['to'] = [p.next()]
        else:
            d['c'] = p.tv()[1]
            p.want(',')
            p.want('label')
            a = p.next()
            p.want(',')
            p.want('label')
            d['to'] = [a, p.next()]
    elif op == 'switch':
        d['ty'], d['a'] = p.tv()
        p.want(',')
        p.want('label')
        d['default'] = p.next()
        p.want('[')
        d['cases'] = []
        while not p.eat(']'):
            _, v = p.tv()
            p.want(',')
            p.want('label')
            d['cases'].append((v[1] if v[0] == 'int' else 0, p.next()))
        d['to'] = [d['default']] + [b for _, b in d['cases']]
    elif op == 'ret':
        d['ty'] = p.type()
        d['a'] = None if d['ty'] == VOID else p.value(d['ty'])
        d['to'] = []
    elif op == 'unreachable':
        d['to'] = []
    elif op == 'resume':
        d['ty'], d['a'] = p.tv()
        d['to'] = []
    elif op in ('call', 'invoke'):
        d['rattr'] = p.attrs()
        ty = p.type()
        p.attrs()
        d['fnty'] = ty if ty[0] == 'fnty' else None
        d['ty'] = ty[1] if ty[0] == 'fnty' else ty
        d['fn'] = p.value(PTR) if p.peek() != 'asm' else ('asm',)
        if d['fn'][0] == 'asm':
            if '"",' not in ln:
                raise Err('IR: inline asm')
            return {'def': None, 'op': 'fence'}             # an empty asm is only a compiler barrier
        p.want('(')
        d['args'] = []
        while not p.eat(')'):
            t = p.type()
            if t == ('metadata',):
                while p.peek() not in (',', ')'):
                    p.i += 1
            else:
                at = p.attrs()
                d['args'].append((t, p.value(t), at))
            p.eat(',')
        d['groups'] = []
        while p.peek() and p.peek() != 'to':
            t = p.next()
            if t[0] == '#':
                d['groups'].append(t)
            elif t == '[':
                while p.next() != ']':
                    pass
        if op == 'invoke':
            p.want('to')
            p.want('label')
            a = p.next()
            p.want('unwind')
            p.want('label')
            d['to'] = [a, p.next()]
    elif op == 'landingpad':
        d['ty'] = p.type()
        d['cleanup'], d['clauses'] = False, []
        while p.peek():
            k = p.next()
            if k == 'cleanup':
                d['cleanup'] = True
            elif k == 'catch':
                d['clauses'].append(p.tv()[1])
            elif k == 'filter':
                p.tv()
                d['cleanup'] = True
    elif op == 'extractvalue':
        d['from'], d['a'] = p.tv()
        d['idx'] = []
        while p.eat(','):
            d['idx'].append(int(p.next()))
    elif op == 'insertvalue':
        d['ty'], d['a'] = p.tv()
        p.want(',')
        d['ety'], d['v'] = p.tv()
        d['idx'] = []
        while p.eat(','):
            d['idx'].append(int(p.next()))
    elif op == 'va_arg':
        d['p'] = p.tv()[1]
        p.want(',')
        d['ty'] = p.type()
    elif op == 'atomicrmw':
        p.attrs()
        d['rmw'] = p.next()
        d['p'] = p.tv()[1]
        p.want(',')
        d['ty'], d['v'] = p.tv()
    elif op == 'cmpxchg':
        p.attrs()
        p.eat('weak')
        d['p'] = p.tv()[1]
        p.want(',')
        d['ety'], d['a'] = p.tv()
        p.want(',')
        _, d['v'] = p.tv()
        d['ty'] = ('st', False, (d['ety'], ('i', 1)))
    elif op == 'fence':
        pass
    else:
        raise Err('IR: instruction %s' % op)
    return d


def parse_ir_unit(cwd, args, src, out, overlay):
    if src.endswith('.ll'):                     # LuaJIT's lifted VM
        cmd = ['clang', '-O1', '-Xclang', '-disable-llvm-passes', '-S', '-emit-llvm', '-Wno-override-module', src, '-o', out]
    else:
        cmd = ['clang' if src.endswith('.c') else 'clang++'] + args + IR_FLAGS + overlay + [src, '-o', out]
    r = subprocess.run(cmd, cwd=cwd, stderr=subprocess.PIPE)
    if r.returncode:
        raise Err('clang failed on %s:\n%s' % (src, r.stderr.decode()[-2000:]))
    u = IRUnit(os.path.normpath(os.path.join(cwd, src)))
    u.exceptions = '-fno-exceptions' not in args
    u.registers = src.endswith('.ll')           # allocas stand for machine registers
    return parse_ir(out, u)
