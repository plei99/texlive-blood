#!/usr/bin/env python3
"""luajit_fuzz.py [-n COUNT] [-seed N] [-j JOBS] [-keep DIR] [-ref PROGRAM] [-off PROGRAM[:OPTION...]] PROGRAM[:OPTION...]

Random Lua programs with loops, calls and tables, run by PROGRAM with a compiler that starts early, by the program after -off (else the
same without the options), and by the original if it is given. All must print the same. Those that don't are kept in DIR (build/fuzz).
"""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Gen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.out, self.depth, self.count = [], 0, 0
        self.nums, self.strs, self.tabs, self.objs, self.funcs, self.fixed = [], [], [], [], [], set()
        self.longs, self.c = [], self.r.random() < .4
        self.level, self.budget, self.inside = 0, self.r.randint(8, 40), 0
        self.co, self.makers = self.r.random() < .4, []
        self.m = self.r.random() < .5

    def name(self, p):
        self.count += 1
        return '%s%d' % (p, self.count)

    def put(self, s): self.out.append('  ' * self.level + s)
    def pick(self, *l): return self.r.choice(l)

    def literal(self):
        return self.pick('0', '1', '2', '3', '7', '10', '0.5', '-1', '1.5', '100', '255', '-3', '1e3', '2^31', '-2^31', '0.1', '65536', '1e15', '-0.25',
                         str(self.r.randint(-1000, 1000)), str(self.r.randint(1, 60)))

    def num(self, d=0):
        if self.r.random() < .04: return self.pick('mod.a', 'mod.b', 'mod.c.d')
        if self.c and self.r.random() < .12: return self.c_num(d)
        if self.m and self.objs and d < 3 and self.r.random() < .12: return self.event(d)
        r = self.r.random()
        if d > 3 or r < .3 and self.nums: return self.r.choice(self.nums) if self.nums and self.r.random() < .8 else self.literal()
        if r < .4: return '(%s)' % self.literal()
        a = self.num(d + 1)
        if r < .62: return '(%s %s %s)' % (a, self.pick('+', '-', '*', '+', '-'), self.num(d + 1))
        if r < .68: return '(%s %% %s)' % (a, self.pick('7', '10', '256', '13.5', '-5', self.num(d + 1)))
        if r < .71: return '(%s / %s)' % (a, self.pick('2', '3', '8', self.num(d + 1)))
        if r < .73: return '(-%s)' % a
        if r < .79: return self.pick('floor', 'ceil', 'abs', 'floor') + '(%s)' % a
        if r < .81: return self.pick('sqrt(abs(%s))', 'sin(%s)', 'cos(%s)', '(%s) ^ 2') % a if self.r.random() < .8 else '(abs(%s) %% 50) ^ 0.5' % a
        if r < .84: return '%s(%s, %s)' % (self.pick('max', 'min'), a, self.num(d + 1))
        if r < .90: return '%s(%s, %s)' % (self.pick('band', 'bor', 'bxor', 'lshift', 'rshift', 'arshift', 'rol', 'ror'), a, self.num(d + 1))
        if r < .91: return self.pick('bnot', 'tobit', 'bswap') + '(%s)' % a
        if r < .94 and self.tabs: return '(%s[%s] or %s)' % (self.r.choice(self.tabs), self.index(d), self.literal())
        if r < .95 and self.tabs: return '#%s' % self.r.choice(self.tabs)
        if r < .97 and self.objs: return self.r.choice(self.objs) + '.' + self.pick('x', 'y', 'z')
        if r < .98 and self.strs: return self.pick('#%s', '(byte(%s, ' + str(self.r.randint(1, 5)) + ') or 0)', '(tonumber(%s) or 5)') % self.r.choice(self.strs)
        if self.funcs and self.inside < 2:
            f, n = self.r.choice(self.funcs)
            return '%s(%s)' % (f, ', '.join(self.num(d + 2) for _ in range(n)))
        if self.objs: return '%s:get(%s)' % (self.r.choice(self.objs), a)
        return '(%s and %s or %s)' % (self.cond(d + 1), a, self.num(d + 1))

    def event(self, d):
        o, p = self.r.choice(self.objs), self.r.choice(self.objs)
        return self.pick('#%s' % o, '(-%s).x' % o, '%s(%s, 1)' % (o, self.num(d + 2)), '(%s * %s).y' % (o, self.num(d + 2)), '(%s * %s).x' % (self.literal(), o), '(%s - %s).x' % (o, p),
                         '(%s / %s).x' % (o, p), '#(%s .. "u")' % o, '#("v" .. %s)' % o, '(lazy[%s] or 1)' % self.num(d + 2), 'lazy.%s' % self.pick('x', 'abc', 'none'), '(proxy[%s] or 0)' % self.index(d + 2),
                         '(deep[%s] or 2)' % self.index(d + 2), '(raw[%s] or 4)' % self.index(d + 2), 'lazy[%s]' % self.literal())

    def place(self, d=0): return 'floor(abs(%s)) %% 16' % self.num(d + 2) if self.r.random() < .7 else str(self.r.randint(0, 15))
    def array(self): return self.pick('i8', 'u8', 'i16', 'u16', 'i32', 'i32', 'u32', 'f32', 'f64', 'f64')
    def point(self): return self.pick('pt', 'pt.next', 'pts[%s]' % self.place(2), '(pts + %d)' % self.r.randint(0, 9), 'pp')

    def c_num(self, d):
        if d > 3: return 'pt.x'
        return self.pick('%s[%s]' % (self.array(), self.place(d)), '%s.%s' % (self.point(), self.pick('x', 'y', 'n', 'b', 'at.x', 'at.y', 'v[%d]' % self.r.randint(0, 3))),
                         'tonumber(%s %% %d)' % (self.long(d + 1), self.r.randint(2, 99999)), 'tonumber(%s)' % self.long(d + 1), 'tobit(%s)' % self.long(d + 1),
                         'C.abs(%s)' % self.num(d + 1), 'C.fabs(%s)' % self.num(d + 1), 'tonumber(cast("int32_t", %s))' % self.num(d + 1),
                         '(p32 + %d)[%d]' % (self.r.randint(0, 9), self.r.randint(0, 5)), '(%s and 1 or 2)' % self.c_cond(d + 1), '(pt.f and 1 or 0)', '(cast("int32_t *", i32 + %d) - i32)' % self.r.randint(0, 9))

    def c_cond(self, d):
        return self.pick('%s %s %s' % (self.long(d + 1), self.pick('<', '<=', '==', '~=', '>'), self.pick(self.long(d + 1), 'floor(%s)' % self.num(d + 2))),
                         '%s.next %s nil' % (self.pick('pt', 'pts[%s]' % self.place(2)), self.pick('==', '~=')), 'pp %s pts + %d' % (self.pick('<', '==', '~=', '>='), self.r.randint(0, 15)), 'pt.f')

    def long(self, d=0):
        r = self.r.random()
        if d > 3 or r < .3: return self.r.choice(self.longs) if self.longs and self.r.random() < .8 else self.pick('5LL', '-3LL', '0x123456789ULL', '1LL', '100000LL', '7ULL')
        a = self.long(d + 1)
        if r < .5: return '(%s %s %s)' % (a, self.pick('+', '-', '*'), self.pick(self.long(d + 1), 'floor(%s %% 1000)' % self.num(d + 2)))
        if r < .56: return '(%s %s %s)' % (a, self.pick('/', '%'), self.pick('7', '-3', '16', '3LL', '5ULL', self.long(d + 1)))
        if r < .6: return '(-%s)' % a
        if r < .72: return '%s(%s, %s)' % (self.pick('band', 'bor', 'bxor'), a, self.pick(self.long(d + 1), 'tobit(%s)' % self.num(d + 2)))
        if r < .82: return '%s(%s, %s)' % (self.pick('lshift', 'rshift', 'arshift', 'rol', 'ror'), a, self.pick(str(self.r.randint(0, 70)), self.num(d + 2)))
        if r < .85: return '%s(%s)' % (self.pick('bnot', 'bswap'), a)
        if r < .92: return '%s[%s]' % (self.pick('i64', 'u64'), self.place(d))
        if r < .96: return 'cast("%s", %s)' % (self.pick('int64_t', 'uint64_t'), self.pick(a, 'floor(%s %% 1000)' % self.num(d + 2)))
        return 'pt.l'

    def c_statement(self):
        own = [x for x in self.longs]
        self.put(self.pick('%s[%s] = %s' % (self.array(), self.place(), self.num()), '%s[%s] = %s' % (self.pick('i64', 'u64'), self.place(), self.long()),
                           '%s.%s = %s' % (self.point(), self.pick('x', 'y', 'n', 'b', 'at.x', 'v[%s %% 4]' % self.place()), self.num()), 'pt.f = %s' % self.cond(1), 'pt.l = %s' % self.long(),
                           'pts[%s].next = %s' % (self.place(2), self.pick('nil', 'pt', 'pts + 3')), 'pt.next = %s' % self.pick('pts + %d' % self.r.randint(0, 9), 'pt'), 'pp = pts + %s' % self.place(), 'pp = pp + 1; if pp >= pts + 16 then pp = pts + 0 end',
                           '%s = %s' % (self.r.choice(own), self.long()) if own else 'pt.n = 1', '%s = %s' % (self.r.choice(own), self.long()) if own else 'pt.x = 1',
                           'emit(%s)' % self.long(), 'lt[%s] = %s' % (self.index(), self.long()), 'do local v = new_point(%s, %s); pt.x = v.x + v.y end' % (self.num(1), self.num(1)),
                           'if %s then %s = %s end' % (self.c_cond(1), self.r.choice(self.settable()), self.num()) if self.settable() else 'pt.n = 2'))

    def index(self, d=0):
        return self.pick('floor(abs(%s)) %% 20' % self.num(d + 2), '%s %% 12 + 1' % self.num(d + 2), str(self.r.randint(0, 12)), self.r.choice(self.nums) if self.nums else '1')

    def string(self, d=0):
        r = self.r.random()
        if d > 2 or r < .35 and self.strs: return self.r.choice(self.strs) if self.strs else '"a"'
        if r < .5: return '"%s"' % self.pick('', 'a', 'b', 'xyz', '10', '0x1F', 'hello', 'x' * 45)
        if r < .7: return 'sub(%s .. %s, 1, 30)' % (self.string(d + 1), self.pick(self.string(d + 1), 'floor(%s %% 1000)' % self.num(d + 1)))
        if r < .8: return '%s:%s' % (self.pick('("abc")', '(%s)' % self.string(d + 1)), self.pick('upper()', 'rep(2):sub(1, 20)', 'reverse()', 'sub(2, -2)', 'sub(%s %% 5)' % self.num(d + 2), 'gsub("a", "bc")'
                                   if False else 'lower()'))
        if r < .9: return 'tostring(%s)' % self.pick('floor(%s %% 100)' % self.num(d + 1), self.cond(d + 1))
        return 'format("%%d:%%s", floor(%s %% 100), %s)' % (self.num(d + 1), self.string(d + 1))

    def cond(self, d=0):
        r = self.r.random()
        if self.m and self.objs and self.r.random() < .12: return '%s %s %s' % (self.r.choice(self.objs), self.pick('<', '<=', '>', '>=', '==', '~='), self.r.choice(self.objs))
        if d < 3 and r < .12: return '(%s %s %s)' % (self.cond(d + 1), self.pick('and', 'or'), self.cond(d + 1))
        if r < .18: return 'not (%s)' % self.cond(d + 1) if d < 3 else 'true'
        if r < .72: return '%s %s %s' % (self.num(d + 1), self.pick('<', '<=', '>', '>=', '==', '~='), self.num(d + 1))
        if r < .82: return '%s %s %s' % (self.string(d + 1), self.pick('==', '~=', '<', '<='), self.string(d + 1))
        if r < .9 and self.tabs: return '%s[%s] %s nil' % (self.r.choice(self.tabs), self.index(d + 1), self.pick('==', '~='))
        if r < .94 and len(self.objs) > 1: return '%s == %s' % (self.r.choice(self.objs), self.r.choice(self.objs))
        return '%s %% %d == %d' % (self.num(d + 1), self.r.randint(2, 9), self.r.randint(0, 2))

    def scope(self): return list(self.nums), list(self.strs), list(self.tabs), list(self.objs), list(self.funcs)
    def back(self, s): self.nums, self.strs, self.tabs, self.objs, self.funcs = map(list, s)

    def block(self, n):
        s = self.scope()
        self.level += 1
        for _ in range(n): self.statement()
        self.level -= 1
        self.back(s)

    def settable(self): return [x for x in self.nums if x not in self.fixed]

    def statement(self):
        r = self.r.random()
        self.budget -= 1
        if self.budget < 0: r = r * .3
        own = self.settable()
        if self.c and self.r.random() < .25: return self.c_statement()
        if self.co and self.r.random() < .3: return self.co_statement(own)
        if self.m and self.r.random() < .12: return self.put(self.pick('proxy[%s] = %s', 'raw[%s] = %s', 'deep[%s] = %s', 'lazy[%s] = %s') % (self.index(), self.num()))
        if self.r.random() < .03: return self.put('mod.%s = %s' % (self.pick('a', 'b', 'c.d'), self.num()))
        if self.r.random() < .02: return self.put('%s = %s + (thread(%s) or 0)' % (self.r.choice(own), self.r.choice(own), self.num(1)) if own else 'mod.a = 1')
        if r < .06 or not own:
            v = self.name('n'); self.put('local %s = %s' % (v, self.num())); self.nums.append(v)
        elif r < .24:
            self.put('%s = %s' % (self.r.choice(own), self.pick('%s', '%s', '(%s) %% 1000', '(%s) %% 1024') % self.num()))
        elif r < .28 and self.strs: self.put('%s = %s' % (self.r.choice(self.strs), self.string()))
        elif r < .3: v = self.name('s'); self.put('local %s = %s' % (v, self.string())); self.strs.append(v)
        elif r < .4 and self.tabs:
            t = self.r.choice(self.tabs)
            self.put(self.pick('%s[%s] = %s' % (t, self.index(), self.num()), '%s[#%s + 1] = %s' % (t, t, self.num()), 'insert(%s, %s)' % (t, self.num()),
                               '%s[#%s] = nil' % (t, t), 'if #%s > 30 then %s = {} end' % (t, t), 'remove(%s)' % t, '%s[%s] = %s' % (t, self.string(), self.num())))
        elif r < .46 and self.objs:
            o = self.r.choice(self.objs)
            self.put(self.pick('%s.%s = %s' % (o, self.pick('x', 'y', 'z', 'w'), self.num()), '%s:set(%s)' % (o, self.num()), '%s = %s + %s' % (o, o, self.r.choice(self.objs))))
        elif r < .5:
            v = self.name('t')
            self.put('local %s = {%s}' % (v, ', '.join([self.num(2) for _ in range(self.r.randint(0, 4))] + self.pick([], ['x = ' + self.num(2)])))); self.tabs.append(v)
        elif r < .53:
            v = self.name('o'); self.put('local %s = new(%s, %s)' % (v, self.num(1), self.num(1))); self.objs.append(v)
        elif r < .65:
            self.put('if %s then' % self.cond()); self.block(self.r.randint(1, 3))
            if self.r.random() < .3: self.put('elseif %s then' % self.cond()); self.block(self.r.randint(1, 2))
            if self.r.random() < .5: self.put('else'); self.block(self.r.randint(1, 3))
            self.put('end')
        elif r < .83 and self.inside < 3: self.loop()
        elif r < .88 and self.inside < 2 and self.level < 4: self.function()
        elif r < .9: self.put('emit(%s)' % self.num())
        elif r < .92 and self.inside: self.put('if %s then break end' % self.cond())
        elif r < .94:
            a, b = self.r.choice(own), self.r.choice(own)
            self.put('%s, %s = %s, %s' % (a, b, b, self.num(1)) if a != b else '%s = %s + 1' % (a, a))
        elif r < .96:
            self.put('do local ok, m = pcall(function() %s = %s; if %s then error("e" .. %s) end; return %s end); emit(ok, m) end' % (self.r.choice(own), self.num(1), self.cond(1), self.string(1), self.num(1)))
        elif r < .97: self.put('%s = %s + (select("#", unpack({1, 2, %s})))' % (self.r.choice(own), self.r.choice(own), self.pick('3', 'nil', self.num(2))))
        elif r < .98: self.put('do local a, b = unpack({%s, %s}); %s = a + (b or 1) end' % (self.num(2), self.num(2), self.r.choice(own)))
        elif self.strs: self.put('for w in gmatch(%s, "%%w") do %s = %s + byte(w) end' % (self.r.choice(self.strs), own[0], own[0]))
        else: self.put('%s = %s + 1' % (own[0], own[0]))

    def co_statement(self, own):
        r = self.r.random()
        if r < .25 and own: self.put('%s = tonumber((pass(%s))) or 3' % (self.r.choice(own), ', '.join(self.num(2) for _ in range(self.r.randint(0, 3)))))
        elif r < .35 and len(own) > 1: self.put('do local a, b, c = pass(%s, %s); %s = a or 4; emit(b, c) end' % (self.num(2), self.pick('nil', self.string(2)), self.r.choice(own)))
        elif r < .65 and self.makers and own: self.put('%s = go(%s, %s)' % (self.r.choice(own), self.r.choice(self.makers), self.num(2)))
        elif r < .8 and self.inside < 2: self.maker('for %s in wrap(function(%s)', 'end) do')
        elif r < .82: self.put('emit(pcall(sort, {3, 1, 2, 5}, function(a, b) %s return a < b end))' % self.pick('', 'pass(a)', 'if %s then pass(b) end' % self.cond(2)))
        elif r < .84: self.put('collectgarbage()')
        elif len(self.makers) < 4 and self.inside < 2 and self.level < 4: self.maker('makers[%s] = function(%s)', 'end')
        else: self.put('emit(running() == nil)')

    def maker(self, head, end):
        s, a, k = self.scope(), self.name('a'), str(len(self.makers) + 1)
        inside, self.inside, keep = self.inside, 1, set(self.fixed)
        v = k if head[0] == 'm' else self.name('v')
        self.put(head % (v, a)); self.put('  %s = %s or 1' % (a, a)); self.nums.append(a)
        self.level += 1
        for _ in range(self.r.randint(1, 2)):
            if self.r.random() < .8: self.loop()
            else: self.statement()
            self.put(self.pick('pass(%s)', '%s = pass(%%s) or 2' % a, '%s = tonumber((pass(%%s))) or 2' % a) % self.num(2))
        self.level -= 1
        self.put(self.pick('  return %s' % self.num(1), '')); self.put(end)
        self.inside, self.fixed = inside, keep
        self.back(s)
        if v == k: self.makers.append(k); return
        self.nums.append(v); self.fixed.add(v); self.inside += 1
        self.block(self.r.randint(1, 3))
        self.put('end'); self.inside -= 1; self.back(s)

    def loop(self):
        self.inside += 1
        s, n = self.scope(), [180 if self.co else 60, 12, 5][self.inside - 1]
        r = self.r.random()
        times = self.r.randint(2, n)
        if r < .5:
            v = self.name('i')
            head = self.pick('1, %d' % times, '1, %d' % times, '%d, 1, -1' % times, '0, %d, 2' % times, '1, %d, 0.5' % (times // 2 + 1), '1, min(%d, #%s)' % (times, self.r.choice(self.tabs)) if self.tabs else '1, 9')
            self.put('for %s = %s do' % (v, head)); self.nums.append(v); self.fixed.add(v)
        elif r < .65:
            v = self.name('w'); self.put('local %s = 0' % v); self.nums.append(v); self.fixed.add(v); self.put('while %s < %d%s do' % (v, times, self.pick('', ' and ' + self.cond(2)))); self.put('  %s = %s + 1' % (v, v))
            self.put('  local n0 = %s' % v)
        elif r < .72:
            v = self.name('w'); self.put('local %s = 0' % v); self.nums.append(v); self.fixed.add(v); self.put('repeat'); self.put('  %s = %s + 1' % (v, v)); self.block(self.r.randint(1, 5))
            self.put('until %s >= %d' % (v, times)); self.inside -= 1; self.back(s); return
        elif self.tabs:
            t, k, v = self.r.choice(self.tabs), self.name('k'), self.name('v')
            self.put('for %s, %s in %s(%s) do' % (k, v, self.pick('ipairs', 'ipairs', 'pairs'), t)); self.put('  if type(%s) ~= "number" then %s = #%s end' % (k, k, k)); self.nums += [k, v]; self.fixed |= {k}
            self.tabs = [x for x in self.tabs if x != t]
        else:
            v = self.name('i'); self.put('for %s in range(%d) do' % (v, times)); self.nums.append(v); self.fixed.add(v)
        self.block(self.r.randint(1, 5))
        self.put('end')
        self.inside -= 1
        self.back(s)

    def function(self):
        f, n = self.name('f'), self.r.randint(0, 3)
        s, args = self.scope(), [self.name('a') for _ in range(n)]
        inside, self.inside = self.inside, 1
        dots = self.r.random() < .15
        self.put('local function %s(%s)' % (f, ', '.join(args + (['...'] if dots else []))))
        for a in args: self.put('  %s = %s or 0' % (a, a))
        if dots and n: self.put('  %s = %s + select("#", ...)' % (args[0], args[0]))
        self.nums += args
        if self.r.random() < .3 and n: self.put('  if %s > %s then return %s end' % (args[0], self.literal(), self.num(2)))
        if self.r.random() < .25 and n: self.put('  if %s > 0 and %s < 40 then return %s(%s) %s end' % (args[0], args[0], f, ', '.join([args[0] + ' - 1'] + args[1:]), self.pick('', '+ 1', '* 0.5')))
        keep, self.fixed = self.fixed, set(self.fixed)
        self.block(self.r.randint(1, 5))
        self.fixed = keep
        self.put('  return %s' % self.num(1))
        self.put('end')
        self.inside = inside
        self.back(s)
        self.funcs.append((f, n + (1 if dots else 0)))

    def program(self):
        self.put(HEAD % (self.r.choice([1, 2, 3, 5]), self.r.choice([1, 2, 4])))
        if self.c:
            self.put(C_HEAD)
            for i in range(2): self.put('local l%d = %s' % (i, self.pick('5LL', '7ULL', '-1LL', '0x7fffffffffffLL'))); self.longs.append('l%d' % i)
        if self.co: self.put(CO_HEAD)
        if self.m: self.put(META_HEAD)
        if self.c and self.r.random() < .6: self.put(self.pick(TYPE_HEAD, NEW_HEAD) % self.pick('double', 'double', 'float', 'int32_t', 'int16_t'))
        for _ in range(self.r.randint(1, 3)):
            v = self.name('n'); self.put('local %s = %s' % (v, self.literal())); self.nums.append(v)
        self.put('local s0 = "abc"'); self.strs.append('s0')
        self.put('local t0 = {%s}' % ', '.join(self.literal() for _ in range(self.r.randint(0, 9)))); self.tabs.append('t0')
        self.put('local o0 = new(1, 2)'); self.objs.append('o0')
        for _ in range(self.r.randint(3, 9)): self.statement()
        self.loop()
        names = self.nums + self.strs
        self.put('emit(%s)' % ', '.join(names))
        for t in self.tabs: self.put('dump(%s)' % t)
        for o in self.objs: self.put('emit(%s.x, %s.y, %s.z)' % (o, o, o))
        if self.c: self.put('emit(%s) c_dump()' % ', '.join(self.longs))
        self.put('emit(mod.a, mod.b, mod.c.d)')
        if self.m: self.put('emit(events) dump(kept) dump(raw) dump(lazy)')
        self.put('print(table.concat(out, "\\n"))')
        return '\n'.join(self.out) + '\n'



META_HEAD = '''local events, kept = 0, {}
class.__sub = function(a, b) return new(a.x - b.x, a.y) end
class.__mul = function(a, b) if type(a) == "number" then return new(a, b.y) end if type(b) == "number" then return new(a.x, b) end return a end
class.__div = function(a, b) if a.x < b.x then return b / a end return a end
class.__unm = function(a) if a.x % 3 == 0 then return a end return new(-a.x, a.y) end
class.__len = function(a) return a.y % 10 end
class.__lt = function(a, b) if a.y % 2 == 0 then return a.x < b.x end return a.y end
class.__concat = function(a, b) return type(a) ~= "string" and a.x .. b or a .. b.x end
class.__call = function(self, n, ...) events = events + select("#", ...) if n > 5 then return self.x end return self:get(n) end
local lazy = setmetatable({}, {__index = function(t, k) events = events + 1 if type(k) ~= "number" then return #k end if k % 4 == 1 then return nil end if k % 4 == 2 and k > 0 and k < 50 then t[k] = k end return k end})
local proxy = setmetatable({}, {__index = kept, __newindex = function(t, k, v) if k == nil or k ~= k then return end if type(v) == "number" and v % 2 == 0 then kept[k] = v else events = events - 1 end end})
local deep = setmetatable({}, {__index = proxy, __newindex = proxy})
local raw = setmetatable({}, {__index = rawget, __newindex = function(t, k, v) if k ~= nil and k == k then rawset(t, k, v) end end})
'''

TYPE_HEAD = '''do local T = ffi.metatype("struct { double x, y; %s z; double w; }", class) new = function(x, y) return T(x, y, 3) end end'''
NEW_HEAD = '''class.__new = function(T, x, y) return ffi.new(T, x, y, 3) end new = ffi.metatype("struct { double x, y; %s z; double w; }", class)'''

CO_HEAD = '''local create, resume, yield, wrap, status, running, sort = coroutine.create, coroutine.resume, coroutine.yield, coroutine.wrap, coroutine.status, coroutine.running, table.sort
local cos, makers = {}, {}
local function pass(...) if running() then return yield(...) end return ... end
local function go(k, x)
  local c = cos[k]
  if not c or status(c) == "dead" then c = create(makers[k]) cos[k] = c end
  if status(c) ~= "suspended" then return 1 end
  local ok, a, b = resume(c, x, k)
  if not ok then emit(a) return 5 end
  return type(a) == "number" and a or type(b) == "number" and b or 2
end'''

HEAD = '''if jit then jit.opt.start("hotloop=%d", "hotexit=%d") end
local floor, ceil, abs, sqrt, sin, cos, max, min = math.floor, math.ceil, math.abs, math.sqrt, math.sin, math.cos, math.max, math.min
local band, bor, bxor, bnot, tobit, bswap = bit.band, bit.bor, bit.bxor, bit.bnot, bit.tobit, bit.bswap
local lshift, rshift, arshift, rol, ror = bit.lshift, bit.rshift, bit.arshift, bit.rol, bit.ror
local sub, byte, format, gmatch, insert, remove = string.sub, string.byte, string.format, string.gmatch, table.insert, table.remove
local out, total = {}, 0
local function show(v) if type(v) == "number" then return v ~= v and "nan" or format("%%.14g", v) end return tostring(v) end
local function emit(...)
  total = total + 1
  if total > 3000 then if total > 200000 then print(table.concat(out, "\\n")) os.exit(0) end return end
  local l = {}
  for i = 1, select("#", ...) do l[i] = show((select(i, ...))) end
  out[#out + 1] = table.concat(l, " ")
end
local function dump(t)
  local l = {}
  for k, v in pairs(t) do l[#l + 1] = show(k) .. "=" .. show(v) end
  table.sort(l)
  out[#out + 1] = table.concat(l, " ")
end
local function range(n) local i = 0 return function() i = i + 1 if i <= n then return i end end end
local class = {z = 3}
class.__index = class
local new
class.__add = function(a, b) return new(a.x + b.x, a.y) end
class.__eq = function(a, b) return a.x == b.x end
function class:get(n) return self.x + n * self.y end
function class:set(n) self.x = n %% 100; self.y = self.y + 1 end
function new(x, y) return setmetatable({x = x, y = y}, class) end
local mod = {a = 1, b = 2.5, c = {d = 3}}
local thread = coroutine.wrap(function(x) while true do x = coroutine.yield(x > 5 and x %% 7 or nil) end end)
'''

C_HEAD = '''local ffi = require "ffi"
local cast, C = ffi.cast, ffi.C
ffi.cdef[[int abs(int); double fabs(double); typedef struct point { double x, y; int32_t n; uint8_t b; bool f; struct { float x; int16_t y; } at; int v[4]; int64_t l; struct point *next; } point;]]
local i8, u8, i16, u16, i32, u32 = ffi.new("int8_t[16]"), ffi.new("uint8_t[16]"), ffi.new("int16_t[16]"), ffi.new("uint16_t[16]"), ffi.new("int32_t[?]", 16), ffi.new("uint32_t[16]")
local f32, f64, i64, u64, lt = ffi.new("float[16]"), ffi.new("double[?]", 16), ffi.new("int64_t[16]"), ffi.new("uint64_t[16]"), {}
local pt, pts, p32 = ffi.new("point"), ffi.new("point[16]"), ffi.cast("int32_t *", i32)
local new_point = ffi.metatype("struct { double x, y; }", {__index = {z = 1}})
local pp = pts + 3
pt.next = pt
local function c_dump()
  for i = 0, 15 do emit(i8[i], u8[i], i16[i], u16[i], i32[i], u32[i], f32[i], f64[i], i64[i], u64[i]) emit(pts[i].x, pts[i].y, pts[i].n, pts[i].b, pts[i].f, pts[i].at.x, pts[i].v[i % 4], pts[i].l) end
  emit(pt.x, pt.y, pt.n, pt.b, pt.f, pt.at.x, pt.at.y, pt.v[2], pt.l, pp - pts)
  dump(lt)
end'''


def command(p, f): p = p.split(':'); return [os.path.abspath(p[0])] + p[1:] + [f]


def run(c):
    try: p = subprocess.run(c, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=5)
    except subprocess.TimeoutExpired: return b'too long'
    return p.stdout + (b'' if p.returncode >= 0 else b'signal %d' % -p.returncode)


def plain(s): return re.sub(rb'(?<![\w.])-0(?![\w.])', b'0', s)


def main(argv):
    n, seed, jobs, keep, ref, off, prog = 1000, None, 4, os.path.join(ROOT, 'build/fuzz'), None, None, None
    while argv:
        a = argv.pop(0)
        if a == '-n': n = int(argv.pop(0))
        elif a == '-seed': seed = int(argv.pop(0))
        elif a == '-j': jobs = int(argv.pop(0))
        elif a == '-keep': keep = argv.pop(0)
        elif a == '-ref': ref = argv.pop(0)
        elif a == '-off': off = argv.pop(0)
        elif a.startswith('-'): return print(__doc__.strip())
        else: prog = a
    if not prog: return print(__doc__.strip())
    seed = random.randrange(10**9) if seed is None else seed
    os.makedirs(keep, exist_ok=True)
    off = off or prog.split(':')[0]

    def one(i):
        f = os.path.join(keep, 'f%d.lua' % i)
        with open(f, 'w') as o: o.write(Gen(i).program())
        a, b = run(command(off, f)), run(command(prog, f))
        c = run(command(ref, f)) if ref else a
        # the original keeps some numbers as integers, which have no -0
        if a == b and plain(a) == plain(c) or b'too long' in a or b'too long' in c: os.remove(f); return b'too long' in a, None
        return False, '%s: %s%s' % (f, 'compiled differs ' if a != b else '', 'interpreted differs from the original' if plain(a) != plain(c) else '')
    long = bad = 0
    with ThreadPoolExecutor(jobs) as pool:
        for slow, m in pool.map(one, range(seed, seed + n)):
            long += slow
            if m: bad += 1; print(m, flush=True)
    print('%d programs from seed %d: %d differ, %d take too long' % (n, seed, bad, long))
    return bad != 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
