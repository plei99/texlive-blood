#!/usr/bin/env python3
"""Lift LuaJIT's interpreter from ARM64 machine code to one LLVM IR function.

usage: lift.py OBJECT DECLS.ll BCDEF.h OUT.ll IDS.h

LuaJIT's VM is written in DynASM assembly: every bytecode handler ends in an indirect jump to the
next one. Here the handlers become basic blocks of `lj_vm_run`, code addresses become small integers
(IDS.h) and each indirect jump becomes a `switch` over them. Registers are local variables, `sp`
points into a frame that tools/luajit/glue.c supplies, and the callee-saved registers need no saving.
BCDEF.h, the table of handler offsets, is rewritten to hold the same integers.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'c2b'))
from irfn import IrFn  # noqa: E402

ENTRIES = ['lj_vm_call', 'lj_vm_pcall', 'lj_vm_cpcall', 'lj_vm_resume', 'lj_vm_unwind_c', 'lj_vm_unwind_ff']
SKIP = ['lj_vm_modi', 'lj_vm_next', 'lj_vm_ffi_callback', 'lj_vm_ffi_call', 'lj_vm_exit_handler', 'lj_vm_exit_interp']
OUTLINE = ('lj_vm_modi', 'lj_vm_resume')            # direct calls that are C functions here
NORETURN = ('lj_ffh_coroutine_wrap_err',)
CC = {'eq': 'eq', 'ne': 'ne', 'hs': 'uge', 'lo': 'ult', 'hi': 'ugt', 'ls': 'ule',
      'ge': 'sge', 'lt': 'slt', 'gt': 'sgt', 'le': 'sle'}
FCC = {'eq': 'oeq', 'ne': 'une', 'hs': 'uge', 'lo': 'olt', 'hi': 'ugt', 'ls': 'ole', 'ge': 'oge',
       'lt': 'ult', 'gt': 'ogt', 'le': 'ule', 'mi': 'olt', 'pl': 'uge', 'vs': 'uno', 'vc': 'ord'}


def disassemble(obj):
    """[(address, mnemonic, [operand], symbol called)] and {symbol: address}."""
    code, syms = [], {}
    for ln in subprocess.run(['objdump', '-dr', obj], capture_output=True, text=True, check=True).stdout.splitlines():
        m = re.match(r'([0-9a-f]+) <_(\w+)>:', ln)
        if m:
            syms[m.group(2)] = int(m.group(1), 16)
            continue
        m = re.match(r'\s+[0-9a-f]+:\s+ARM64_RELOC_BRANCH26\s+_(\w+)', ln)
        if m:
            code[-1][3] = m.group(1)
            continue
        m = re.match(r'\s+([0-9a-f]+): [0-9a-f]{8}\s+(\S+)\s*(.*)', ln)
        if m:
            ops = re.sub(r'\s*(;.*|<.*>)', '', m.group(3))
            ops = [x.strip() for x in re.split(r',\s*(?![^\[]*\])', ops)] if ops else []
            code.append([int(m.group(1), 16), m.group(2), ops, None])
    for ln in subprocess.run(['nm', obj], capture_output=True, text=True, check=True).stdout.splitlines():
        m = re.match(r'([0-9a-f]+) T _(\w+)', ln)
        if m:
            syms[m.group(2)] = int(m.group(1), 16)
    return code, syms


def declarations(path):
    """{name: (return type, [argument type])} of the declares in an IR file."""
    out = {}
    with open(path) as f:
        for ln in f:
            m = re.match(r'(?:declare|define)\s+(.*?)@(\w+)\((.*?)\)', ln)
            if m:
                ty = [t for t in m.group(1).split() if re.match(r'(i\d+|ptr|void|double)$', t)][0]
                out[m.group(2)] = ty, [a.split()[0] for a in m.group(3).split(',') if a.strip()]
    return out


def imm(s):
    return int(s.lstrip('#'), 0)


class Lift:
    def __init__(self, code, syms, decls, ids):
        self.code, self.syms, self.decls, self.ids = code, syms, decls, ids
        self.at = {c[0]: i for i, c in enumerate(code)}
        self.out, self.n, self.used = [], 0, {}

    def tmp(self, rhs):
        self.n += 1
        self.out.append('  %%t%d = %s' % (self.n, rhs))
        return '%%t%d' % self.n

    def ins(self, s):
        self.out.append('  ' + s)

    # registers

    def get(self, r, ty=None):
        if r in ('xzr', 'wzr'):
            return '0'
        if r[0] == 'd':
            return self.known.get(r) or self.known.setdefault(r, self.tmp('load double, ptr %%%s.a' % r))
        n = 'sp' if r == 'sp' else 'x' + r[1:]
        v = self.known.get(n) or self.known.setdefault(n, self.tmp('load i64, ptr %%%s.a' % n))
        return self.tmp('trunc i64 %s to i32' % v) if r[0] == 'w' else v

    def put(self, r, v):
        if r in ('xzr', 'wzr'):
            return
        if r[0] == 'd':
            self.known[r] = v
            return self.ins('store double %s, ptr %%%s.a' % (v, r))
        if r[0] == 'w':
            v = self.tmp('zext i32 %s to i64' % v)
        n = 'sp' if r == 'sp' else 'x' + r[1:]
        self.known[n] = v
        self.ins('store i64 %s, ptr %%%s.a' % (v, n))

    def operand(self, ops, ty):
        """A register or immediate with its optional shift or extension."""
        o, mod = ops[0], ops[1] if len(ops) > 1 else None
        if o[0] == '#':
            v = imm(o) << (imm(mod.split()[1]) if mod else 0)
            return str(v)
        v = self.get(o)
        if not mod:
            if o[0] == 'w' and ty == 'i64':
                return self.tmp('zext i32 %s to i64' % v)
            return v
        kind, *k = mod.split()
        k = imm(k[0]) if k else 0
        if kind in ('uxtb', 'uxtw', 'sxtw'):
            if kind == 'uxtb':
                v = self.tmp('and i32 %s, 255' % v)
            v = self.tmp('%s i32 %s to i64' % ('sext' if kind == 'sxtw' else 'zext', v))
            kind = 'lsl'
        if not k:
            return v
        if kind == 'ror':
            return self.tmp('call %s @llvm.fshr.%s(%s %s, %s %s, %s %d)' % (ty, ty, ty, v, ty, v, ty, k))
        return self.tmp('%s %s %s, %d' % ({'lsl': 'shl', 'lsr': 'lshr', 'asr': 'ashr'}[kind], ty, v, k))

    # memory

    def address(self, ops):
        """(address, [write-back]) of a memory operand; a trailing operand is a post-index."""
        m = re.match(r'\[([^\]]*)\](!?)$', ops[0])
        parts = [x.strip() for x in m.group(1).split(',')]
        base = self.get(parts[0])
        a = base
        if len(parts) > 1:
            a = self.tmp('add i64 %s, %s' % (base, self.operand(parts[1:], 'i64')))
        if m.group(2):
            self.put(parts[0], a)
        elif len(ops) > 1:
            return base, lambda: self.put(parts[0], self.tmp('add i64 %s, %d' % (base, imm(ops[1]))))
        return a, lambda: None

    def ptr(self, a, k=0):
        if k:
            a = self.tmp('add i64 %s, %d' % (a, k))
        return self.tmp('inttoptr i64 %s to ptr' % a)

    def memory(self, m, ops):
        pair = m in ('ldp', 'stp')
        regs, mem = ops[:1 + pair], ops[1 + pair:]
        o = re.match(r'\[sp, #(0x[0-9a-f]+)\]$', mem[0])
        if pair and o and 0x30 <= int(o.group(1), 16):
            return                                      # callee-saved registers of the C caller
        a, after = self.address(mem)
        m = m.replace('ldu', 'ld').replace('stu', 'st')
        r = regs[0]
        ty = {'x': 'i64', 'w': 'i32', 'd': 'double', 's': 'i64'}[r[0]]
        size = {'i64': 8, 'i32': 4, 'double': 8}[ty]
        cell = {'b': 'i8', 'h': 'i16', 'w': 'i32'}.get(m[-1]) if m[-3:] in ('drb', 'trb', 'drh', 'rsw') else None
        if m.startswith('ld'):
            vals = []
            for i, r in enumerate(regs):
                v = self.tmp('load %s, ptr %s, align %d' % (cell or ty, self.ptr(a, i * size),
                                                            {'i8': 1, 'i16': 2, 'i32': 4}.get(cell, size)))
                if cell:
                    v = self.tmp('%s %s %s to %s' % ('sext' if m == 'ldrsw' else 'zext', cell, v, ty))
                vals.append(v)
            after()
            for r, v in zip(regs, vals):
                self.put(r, v)
        else:
            vals = [self.get(r) for r in regs]
            for i, v in enumerate(vals):
                if r[0] == 'd' and v == '0':
                    v = '0.0'
                if cell:
                    v = self.tmp('trunc %s %s to %s' % (ty, v, cell)) if v != '0' else v
                self.ins('store %s %s, ptr %s, align %d' % (cell or ty, v, self.ptr(a, i * size),
                                                            {'i8': 1, 'i16': 2}.get(cell, size)))
            after()

    # conditions: self.flags is a function from condition code to an i1 value

    def sub_flags(self, ty, a, b):
        def f(cc):
            if cc in CC:
                return self.tmp('icmp %s %s %s, %s' % (CC[cc], ty, a, b))
            r = self.tmp('sub %s %s, %s' % (ty, a, b))
            if cc in ('mi', 'pl'):
                return self.tmp('icmp %s %s %s, 0' % ('slt' if cc == 'mi' else 'sge', ty, r))
            v = self.tmp('and %s %s, %s' % (ty, self.tmp('xor %s %s, %s' % (ty, a, b)), self.tmp('xor %s %s, %s' % (ty, a, r))))
            return self.tmp('icmp %s %s %s, 0' % ('slt' if cc == 'vs' else 'sge', ty, v))
        return f

    def add_flags(self, ty, a, b, r):
        def bit(cc):
            if cc in ('mi', 'eq'):
                return self.tmp('icmp %s %s %s, 0' % ('slt' if cc == 'mi' else 'eq', ty, r))
            if cc == 'hs':
                return self.tmp('icmp ult %s %s, %s' % (ty, r, a))
            v = self.tmp('and %s %s, %s' % (ty, self.tmp('xor %s %s, %s' % (ty, a, r)), self.tmp('xor %s %s, %s' % (ty, b, r))))
            return self.tmp('icmp slt %s %s, 0' % (ty, v))
        return self.from_bits(bit)

    def and_flags(self, ty, r):
        return self.from_bits(lambda cc: self.tmp('icmp %s %s %s, 0' % ('slt' if cc == 'mi' else 'eq', ty, r))
                              if cc in ('mi', 'eq') else 'false')

    def from_bits(self, bit):
        def no(v):
            return self.tmp('xor i1 %s, true' % v)

        def f(cc):
            if cc in ('eq', 'mi', 'hs', 'vs'):
                return bit(cc)
            if cc in ('ne', 'pl', 'lo', 'vc'):
                return no(bit({'ne': 'eq', 'pl': 'mi', 'lo': 'hs', 'vc': 'vs'}[cc]))
            if cc in ('hi', 'ls'):
                v = self.tmp('and i1 %s, %s' % (bit('hs'), no(bit('eq'))))
                return v if cc == 'hi' else no(v)
            lt = self.tmp('xor i1 %s, %s' % (bit('mi'), bit('vs')))
            if cc in ('lt', 'ge'):
                return lt if cc == 'lt' else no(lt)
            le = self.tmp('or i1 %s, %s' % (lt, bit('eq')))
            return le if cc == 'le' else no(le)
        return f

    def stored(self):
        return self.from_bits(lambda cc: self.tmp('load i1, ptr %%f_%s.a' % cc))

    def ccmp(self, ty, a, b, nzcv, cond):
        def const(cc):
            bits = {'mi': nzcv >> 3 & 1, 'eq': nzcv >> 2 & 1, 'hs': nzcv >> 1 & 1, 'vs': nzcv & 1}
            n, z, c, v = (bits[k] for k in ('mi', 'eq', 'hs', 'vs'))
            return {'eq': z, 'ne': not z, 'hs': c, 'lo': not c, 'mi': n, 'pl': not n, 'vs': v, 'vc': not v,
                    'hi': c and not z, 'ls': not c or z, 'ge': n == v, 'lt': n != v,
                    'gt': n == v and not z, 'le': n != v or z}[cc]
        cmp_ = self.sub_flags(ty, a, b)
        return lambda cc: self.tmp('select i1 %s, i1 %s, i1 %s' % (cond, cmp_(cc), 'true' if const(cc) else 'false'))

    # instructions

    def call(self, name):
        if name == 'lj_vm_modi':
            r, args = 'i32', ['i32', 'i32']
        else:
            r, args = self.decls[name]
        self.used[name] = r, args
        vals, gi, fi = [], 0, 0
        for t in args:
            if t == 'double':
                vals.append('double ' + self.get('d%d' % fi))
                fi += 1
                continue
            v = self.get('x%d' % gi)
            gi += 1
            if t == 'ptr':
                v = self.ptr(v)
            elif t != 'i64':
                v = self.tmp('trunc i64 %s to %s' % (v, t))
            vals.append('%s %s' % (t, v))
        text = 'call %s @%s(%s)' % (r, name, ', '.join(vals))
        self.result(r, self.ins(text) if r == 'void' else self.tmp(text), ['x2', 'x3'] if name == 'lj_vm_modi' else None)
        if name in NORETURN:
            self.ins('unreachable')
            return True

    def result(self, r, v, clobbered=None):
        for n in list(self.known) if clobbered is None else clobbered:      # caller-saved
            if n[0] == 'd' or n[0] == 'x' and int(n[1:]) < 19:
                self.known.pop(n, None)
        if r == 'double':
            self.put('d0', v)
        elif r == 'void':
            self.known.pop('x0', None)
        elif r == 'ptr':
            self.put('x0', self.tmp('ptrtoint ptr %s to i64' % v))
        elif r == 'i64':
            self.put('x0', v)
        else:
            self.put('x0', self.tmp('zext %s %s to i64' % (r, v)))

    def one(self, m, o):
        ty = 'i32' if o and o[0][0] == 'w' else 'i64'
        size = 32 if ty == 'i32' else 64
        if m == 'cmp' or m == 'cmn':
            a = self.get(o[0])
            b = self.operand(o[1:], ty)
            if m == 'cmp':
                self.flags = self.sub_flags(ty, a, b)
            elif re.match(r'\d+$', b) and int(b):
                self.flags = self.sub_flags(ty, a, '-' + b)
            else:
                self.flags = self.add_flags(ty, a, b, self.tmp('add %s %s, %s' % (ty, a, b)))
        elif m == 'tst':
            self.flags = self.and_flags(ty, self.tmp('and %s %s, %s' % (ty, self.get(o[0]), self.operand(o[1:], ty))))
        elif m in ('ccmp', 'ccmn'):
            b = self.operand(o[1:2], ty)
            cond = self.flags(o[3])
            self.flags = self.ccmp(ty, self.get(o[0]), '-' + b if m == 'ccmn' else b, imm(o[2]), cond)
        elif m == 'fcmp':
            a, b = self.get(o[0]), self.get(o[1])
            self.flags = lambda cc: self.tmp('fcmp %s double %s, %s' % (FCC[cc], a, b))
        elif m in ('add', 'sub', 'and', 'orr', 'eor', 'adds', 'subs', 'ands'):
            op = {'orr': 'or', 'eor': 'xor'}.get(m, m.rstrip('s') if m != 'subs' else 'sub')
            a, b = self.get(o[1]), self.operand(o[2:], ty)
            r = self.tmp('%s %s %s, %s' % (op, ty, a, b))
            self.put(o[0], r)
            if m == 'subs':
                self.flags = self.sub_flags(ty, a, b)
            elif m == 'adds':
                self.flags = self.add_flags(ty, a, b, r)
            elif m == 'ands':
                self.flags = self.and_flags(ty, r)
        elif m in ('neg', 'negs'):
            b = self.get(o[1])
            self.put(o[0], self.tmp('sub %s 0, %s' % (ty, b)))
            if m == 'negs':
                self.flags = self.sub_flags(ty, '0', b)
        elif m == 'mvn':
            self.put(o[0], self.tmp('xor %s %s, -1' % (ty, self.operand(o[1:], ty))))
        elif m == 'mov':
            v = str(imm(o[1])) if o[1][0] == '#' else self.get(o[1])
            self.put(o[0], v)
        elif m == 'movk':
            k = imm(o[2].split()[1])
            v = self.tmp('and i64 %s, %d' % (self.get(o[0]), ~(0xffff << k)))
            self.put(o[0], self.tmp('or i64 %s, %d' % (v, (imm(o[1]) << k) - (1 << 64 if imm(o[1]) << k >> 63 else 0))))
        elif m in ('lsl', 'lsr', 'asr', 'ror'):
            a = self.get(o[1])
            b = str(imm(o[2])) if o[2][0] == '#' else self.tmp('and %s %s, %d' % (ty, self.get(o[2]), size - 1))
            if m == 'ror':
                r = self.tmp('call %s @llvm.fshr.%s(%s %s, %s %s, %s %s)' % (ty, ty, ty, a, ty, a, ty, b))
            else:
                r = self.tmp('%s %s %s, %s' % ({'lsl': 'shl', 'lsr': 'lshr', 'asr': 'ashr'}[m], ty, a, b))
            self.put(o[0], r)
        elif m == 'ubfx':
            v, lsb, w = self.get(o[1]), imm(o[2]), imm(o[3])
            if lsb:
                v = self.tmp('lshr %s %s, %d' % (ty, v, lsb))
            self.put(o[0], self.tmp('and %s %s, %d' % (ty, v, (1 << w) - 1)))
        elif m in ('ubfiz', 'sbfiz'):
            v, lsb, w = self.get(o[1]), imm(o[2]), imm(o[3])
            v = self.tmp('shl %s %s, %d' % (ty, v, size - w))
            self.put(o[0], self.tmp('%s %s %s, %d' % ('ashr' if m == 'sbfiz' else 'lshr', ty, v, size - w - lsb)))
        elif m == 'sxtw':
            self.put(o[0], self.tmp('sext i32 %s to i64' % self.get(o[1])))
        elif m in ('uxtb', 'sxth'):
            t = 'i8' if m == 'uxtb' else 'i16'
            self.put(o[0], self.tmp('%s %s %s to i32' % ('zext' if m == 'uxtb' else 'sext', t,
                                                        self.tmp('trunc i32 %s to %s' % (self.get(o[1]), t)))))
        elif m == 'rev':
            self.put(o[0], self.tmp('call i32 @llvm.bswap.i32(i32 %s)' % self.get(o[1])))
        elif m == 'smull':
            a, b = (self.tmp('sext i32 %s to i64' % self.get(x)) for x in o[1:])
            self.put(o[0], self.tmp('mul i64 %s, %s' % (a, b)))
        elif m in ('csel', 'csinc', 'csinv', 'cinc', 'cneg', 'fcsel'):
            if m in ('cinc', 'cneg'):
                a = self.get(o[1])
                b, c = self.tmp('add %s %s, 1' % (ty, a)) if m == 'cinc' else self.tmp('sub %s 0, %s' % (ty, a)), self.flags(o[2])
                self.put(o[0], self.tmp('select i1 %s, %s %s, %s %s' % (c, ty, b, ty, a)))
                return
            if m == 'fcsel':
                ty = 'double'
            a, b = self.get(o[1]), self.get(o[2])
            if m == 'csinc':
                b = self.tmp('add %s %s, 1' % (ty, b))
            elif m == 'csinv':
                b = self.tmp('xor %s %s, -1' % (ty, b))
            self.put(o[0], self.tmp('select i1 %s, %s %s, %s %s' % (self.flags(o[3]), ty, a, ty, b)))
        elif m in ('fadd', 'fsub', 'fmul', 'fdiv'):
            self.put(o[0], self.tmp('%s double %s, %s' % (m, self.get(o[1]), self.get(o[2]))))
        elif m in ('frintm', 'frintp', 'fsqrt'):
            f = {'frintm': 'floor', 'frintp': 'ceil', 'fsqrt': 'sqrt'}[m]
            self.put(o[0], self.tmp('call double @llvm.%s.f64(double %s)' % (f, self.get(o[1]))))
        elif m == 'scvtf':
            self.put(o[0], self.tmp('sitofp i32 %s to double' % self.get(o[1])))
        elif m == 'fmov':
            if o[0][0] == 'd':
                self.put(o[0], self.tmp('bitcast i64 %s to double' % self.get(o[1])))
            else:
                b = self.tmp('bitcast double %s to i64' % self.get('d' + o[1][1:]))
                self.put(o[0], self.tmp('trunc i64 %s to i32' % b))
        elif re.match(r'(ld|st)', m):
            self.memory(m, o)
        else:
            raise SystemExit('cannot lift %s %s' % (m, o))

    # control flow

    def run(self):
        code, syms = self.code, self.syms
        dead = set()
        order = sorted(set(syms.values())) + [code[-1][0] + 4]
        for s in SKIP:
            a = syms[s]
            dead.update(range(a, order[order.index(a) + 1], 4))
        self.cb = syms['lj_vm_ffi_callback'] + 0x74         # just after its call of lj_ccallback_enter
        prev = code[self.at[self.cb] - 1]
        assert prev[3] == 'lj_ccallback_enter', prev
        dead -= set(range(self.cb, syms['lj_cont_ffi_callback'], 4))
        gcstep = syms['lj_fff_gcstep']
        returns, tobits, lead = [], [], set(self.ids) | {self.cb} | {syms[e] for e in ENTRIES}
        branch = re.compile(r'(b(\.\w+)?|cbn?z|tbn?z|adr)$')
        for i, (a, m, o, ext) in enumerate(code):
            if a in dead:
                continue
            if branch.match(m):
                t = int(o[-1], 16)
                lead.add(t)
                if m == 'adr':
                    tobits.append(t)
            if m == 'bl' and ext is None and int(o[0], 16) == gcstep:
                lead.add(gcstep)
                returns.append(a + 4)
            if branch.match(m) and m != 'adr' or m in ('br', 'ret') or m == 'bl' and a + 4 in returns:
                lead.add(a + 4)
        lead = {a for a in lead if a not in dead and a in self.at}
        # successors, to know which blocks may keep symbolic flags of their only predecessor
        blocks = sorted(lead)
        preds = {a: set() for a in blocks}
        body = {}
        for a in blocks:
            i = self.at[a]
            ins = []
            while True:
                ins.append(code[i])
                m, o = code[i][1:3]
                if m in ('b', 'br', 'ret') or m == 'bl' and code[i][3] in NORETURN or m == 'bl' and code[i][0] + 4 in returns:
                    nxt = []
                    if m == 'b':
                        nxt = [int(o[0], 16)]
                    break
                if re.match(r'(b\.|cb|tb)', m):
                    nxt = [int(o[-1], 16), code[i][0] + 4]
                    break
                i += 1
                if code[i][0] in lead:
                    nxt = [code[i][0]]
                    break
            body[a] = ins, nxt
            for t in nxt:
                preds[t].add(a)
        targets = set(self.ids) | set(returns) | set(tobits) | {self.cb, gcstep} | {syms[e] for e in ENTRIES}
        state, done, todo = {}, set(), list(blocks)
        texts = {}

        def emit(a):
            done.add(a)
            self.out, self.known = [], {}
            ins, nxt = body[a]
            only = next(iter(preds[a])) if len(preds[a]) == 1 and a not in targets else None
            if only is not None and only not in done:
                emit(only)
                self.out, self.known = [], {}
            inherited = state[only] if only is not None else self.stored()
            self.flags = inherited
            if a == self.cb:                                # what the skipped entry code had set up
                self.put('x22', self.tmp('load i64, ptr %s, align 8' % self.ptr(self.get('x0'), 16)))
            last = ins[-1]
            for x in ins[:-1]:
                self.step(x)
            m, o, ext = last[1:]
            self.gosub = tobits
            ended = False
            if m == 'bl' and last[0] + 4 in returns and ext is None:
                self.ins('store i64 %d, ptr %%x30.a' % (returns.index(last[0] + 4) + 1))
                jump = 'br label %%L%x' % gcstep
            elif m == 'b':
                jump = 'br label %%L%x' % nxt[0]
            elif m == 'br' and o[0] == 'x30' or m == 'ret':
                sites = tobits if m == 'br' else returns
                if m == 'ret' and not a >= gcstep:
                    jump = 'ret i64 %s' % self.get('x0')
                else:
                    v = self.get('x30')
                    jump = 'switch i64 %s, label %%bad [ %s ]' % (v, ' '.join('i64 %d, label %%L%x' % (i + 1, t) for i, t in enumerate(sites)))
            elif m == 'br':
                self.ins('store i64 %s, ptr %%pc.a' % self.get(o[0]))
                jump = 'br label %dispatch'
            elif re.match(r'b\.', m):
                jump = 'br i1 %s, label %%L%x, label %%L%x' % (self.flags(m[2:]), nxt[0], nxt[1])
            elif re.match(r'[ct]b', m):
                v, ty = self.get(o[0]), 'i32' if o[0][0] == 'w' else 'i64'
                if m[0] == 't':
                    v = self.tmp('and %s %s, %d' % (ty, v, 1 << imm(o[1])))
                c = self.tmp('icmp %s %s %s, 0' % ('ne' if 'n' in m else 'eq', ty, v))
                jump = 'br i1 %s, label %%L%x, label %%L%x' % (c, nxt[0], nxt[1])
            else:
                ended = self.step(last)
                jump = nxt and 'br label %%L%x' % nxt[0]
            state[a] = self.flags
            if self.flags is not inherited:
                for cc in ('eq', 'mi', 'hs', 'vs'):
                    self.ins('store i1 %s, ptr %%f_%s.a' % (self.flags(cc), cc))
            if not ended:
                self.ins(jump)
            texts[a] = self.out
        sys.setrecursionlimit(10000)
        for a in todo:
            if a not in done:
                emit(a)
        self.targets = targets
        return self.reachable(blocks, texts)

    def step(self, x):
        a, m, o, ext = x
        if m == 'bl':
            name = ext or next(s for s in OUTLINE if self.syms[s] == int(o[0], 16))
            return self.call(name)
        if m == 'blr':                                      # lua_CFunction, or cpcall's lua_CPFunction
            args = 'ptr %s' % self.ptr(self.get('x0'))
            cp = self.syms['lj_vm_cpcall'] <= a < self.syms['lj_cont_dispatch']
            if cp:
                args += ', ptr %s, ptr %s' % (self.ptr(self.get('x1')), self.ptr(self.get('x2')))
            r = 'ptr' if cp else 'i32'
            return self.result(r, self.tmp('call %s %s(%s)' % (r, self.ptr(self.get(o[0])), args)))
        if m == 'adr':
            return self.ins('store i64 %d, ptr %%x30.a' % (self.gosub_index(int(o[1], 16)) + 1))
        self.one(m, o)

    def gosub_index(self, t):
        return [int(c[2][1], 16) for c in self.code if c[1] == 'adr'].index(t)

    def reachable(self, blocks, texts):
        """Drop handlers nothing can reach: those for hot counting and compiled traces."""
        seen, todo = set(), [self.syms[e] for e in ENTRIES] + list(self.ids) + [self.cb]
        while todo:
            a = todo.pop()
            if a not in seen:
                seen.add(a)
                todo += [int(t, 16) for t in re.findall(r'%L([0-9a-f]+)', texts[a][-1])]
        return {a: texts[a] for a in blocks if a in seen}


def share(texts, ids):
    """Copy small shared blocks into their predecessors and give the other blocks that only the
    dispatcher dominates a number of their own; also drop writes of flags nobody reads."""
    label = re.compile(r'%L([0-9a-f]+)')
    reads = {a: {m for ln in t for m in re.findall(r'load i1, ptr %(f_\w+)', ln)} for a, t in texts.items()}
    writes = {a: {m for ln in t for m in re.findall(r'store i1 .*, ptr %(f_\w+)', ln)} for a, t in texts.items()}
    succ = {a: [int(x, 16) for x in label.findall(t[-1])] for a, t in texts.items()}
    need, change = {a: set(reads[a]) for a in texts}, True
    while change:
        change = False
        for a in texts:
            n = reads[a] | (set().union(*(need[s] for s in succ[a]), set()) - writes[a])
            if n != need[a]:
                need[a], change = n, True
    for a, t in texts.items():
        after = set().union(*(need[s] for s in succ[a]), set())
        texts[a] = [ln for ln in t if not ln.startswith('  store i1') or ln.split('%')[-1].split('.')[0] in after]
    texts = {'L%x' % a: t for a, t in texts.items()}

    def graph():
        su = {a: [x for x in re.findall(r'label %(\w+)', t[-1]) if x != 'bad'] for a, t in texts.items()}
        su['dispatch'] = list(names)
        return su, IrFn.graph('dispatch', su)
    names = {'L%x' % a: i for a, i in ids.items()}
    home = {m: a for a, t in texts.items() for ln in t for m in re.findall(r'^  (%t\d+) =', ln)}
    lends = {home[m] for a, t in texts.items() for ln in t for m in re.findall(r'%t\d+', ln) if home[m] != a}
    copies = 0
    for _ in range(2):
        su, (order, num, preds, idom) = graph()
        for b in order:
            if b != 'dispatch' and idom[b] == 'dispatch' and len(preds[b]) > 1 and len(texts[b]) <= 24 \
                    and b.split('_')[0] not in lends and '%dispatch' in texts[b][-1]:
                for p in list(preds[b]):
                    if p not in ('dispatch', b) and 'switch' not in texts[p][-1]:
                        copies += 1
                        n = '%s_%d' % (b, copies)
                        texts[n] = [re.sub(r'%t(\d+)', r'%%t\1_%d' % copies, ln) for ln in texts[b]]
                        texts[p] = texts[p][:-1] + [re.sub(r'%%%s\b' % b, '%' + n, texts[p][-1], count=1)]
    su, (order, num, preds, idom) = graph()
    shared = [b for b in order if b != 'dispatch' and idom[b] == 'dispatch' and set(preds[b]) != {'dispatch'}]
    for b in shared:
        names.setdefault(b, len(names) + 2)
        for p in preds[b]:
            if p != 'dispatch':
                n = '%s_to_%s' % (p, b)
                texts[n] = ['  store i64 %d, ptr %%pc.a' % names[b], '  br label %dispatch']
                texts[p] = texts[p][:-1] + [re.sub(r'%%%s\b' % b, '%' + n, texts[p][-1])]
    seen = set(graph()[1][0])
    print('%d copies of small blocks, %d shared blocks' % (copies, len(shared)))
    return {b: t for b, t in texts.items() if b in seen}, names


def main(obj, decls, bcdef, out, ids_h):
    code, syms = disassemble(obj)
    with open(bcdef) as f:
        text = f.read()
    m = re.search(r'lj_bc_ofs\[\] = \{(.*?)\}', text, re.S)
    ofs = [int(x) for x in re.findall(r'\d+', m.group(1))]
    base = syms['lj_vm_asm_begin']
    named = sorted(s for s in syms if re.match(r'lj_cont_|lj_vm_(IITERN|\w+hook|record|call_tail)$', s) and s != 'lj_cont_stitch')
    ids = {}
    for a in sorted({base + x for x in ofs}) + [syms[s] for s in named]:
        ids.setdefault(a, len(ids) + 2)                     # 0 and 1 mean something else in a frame
    with open(bcdef, 'w') as f:
        f.write(text[:m.start(1)] + '\n' + ',\n'.join(str(ids[base + x]) for x in ofs) + '\n' + text[m.end(1):])
    lift = Lift(code, syms, declarations(decls), ids)
    texts = lift.run()
    entry = {}
    for e in ENTRIES + ['callback']:
        entry[e] = ids.setdefault(syms.get(e, lift.cb), len(ids) + 2)
    texts, names = share(texts, ids)
    with open(ids_h, 'w') as f:
        f.write('/* Generated by tools/luajit/lift.py: code addresses in the VM as integers. */\n')
        for s in named + ['lj_cont_stitch']:
            f.write('#define %s ((ASMFunction)(uintptr_t)%d)\n' % (s, ids.get(syms[s], 0)))
        f.write('#define lj_vm_asm_begin ((char *)0)\n')
        for e, i in entry.items():
            f.write('#define VM_%s %d\n' % (e.replace('lj_vm_', '').upper(), i))
    with open(out, 'w') as f:
        w = f.write
        w('target datalayout = "e-m:o-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-n32:64-S128-Fn32"\n'
          'target triple = "arm64-apple-macosx15.0.0"\n\n')
        w('define i64 @lj_vm_run(i64 %pc, i64 %sp, i64 %a0, i64 %a1, i64 %a2, i64 %a3) {\nentry:\n')
        for r in ['x%d' % i for i in range(31)] + ['sp', 'pc']:
            w('  %%%s.a = alloca i64\n' % r)
        for i in range(8):
            w('  %%d%d.a = alloca double\n' % i)
        for cc in ('eq', 'mi', 'hs', 'vs'):
            w('  %%f_%s.a = alloca i1\n' % cc)
        w('  store i64 %pc, ptr %pc.a\n  store i64 %sp, ptr %sp.a\n')
        for i in range(4):
            w('  store i64 %%a%d, ptr %%x%d.a\n' % (i, i))
        w('  br label %dispatch\n')
        w('dispatch:\n  %pc.v = load i64, ptr %pc.a\n  switch i64 %pc.v, label %bad [\n')
        for a, i in names.items():
            w('    i64 %d, label %%%s\n' % (i, a))
        w('  ]\nbad:\n  unreachable\n')
        for a, t in texts.items():
            w('%s:\n%s\n' % (a, '\n'.join(t)))
        w('}\n\n')
        for n, (r, args) in sorted(lift.used.items()):
            w('declare %s @%s(%s)\n' % (r, n, ', '.join(args)))
        w('declare i32 @llvm.fshr.i32(i32, i32, i32)\ndeclare i64 @llvm.fshr.i64(i64, i64, i64)\ndeclare i32 @llvm.bswap.i32(i32)\n')
        for x in ('floor', 'ceil', 'sqrt'):
            w('declare double @llvm.%s.f64(double)\n' % x)
    print('%d instructions, %d blocks, %d targets' % (len(code), len(texts), len(ids)))


if __name__ == '__main__':
    main(*sys.argv[1:])
