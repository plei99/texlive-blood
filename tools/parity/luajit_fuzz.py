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
        self.level, self.budget, self.inside = 0, self.r.randint(8, 40), 0

    def name(self, p):
        self.count += 1
        return '%s%d' % (p, self.count)

    def put(self, s): self.out.append('  ' * self.level + s)
    def pick(self, *l): return self.r.choice(l)

    def literal(self):
        return self.pick('0', '1', '2', '3', '7', '10', '0.5', '-1', '1.5', '100', '255', '-3', '1e3', '2^31', '-2^31', '0.1', '65536', '1e15', '-0.25',
                         str(self.r.randint(-1000, 1000)), str(self.r.randint(1, 60)))

    def num(self, d=0):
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

    def loop(self):
        self.inside += 1
        s, n = self.scope(), [60, 12, 5][self.inside - 1]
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
        self.put('print(table.concat(out, "\\n"))')
        return '\n'.join(self.out) + '\n'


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
class.__add = function(a, b) return setmetatable({x = a.x + b.x, y = a.y}, class) end
class.__eq = function(a, b) return a.x == b.x end
function class:get(n) return self.x + n * self.y end
function class:set(n) self.x = n %% 100; self.y = self.y + 1 end
local function new(x, y) return setmetatable({x = x, y = y}, class) end
'''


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
