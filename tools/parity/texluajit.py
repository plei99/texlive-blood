"""texluajit: LuaJIT 2.1 dialect, CLI (texluajit and texluajit --luaconly / texluajitc), stdlibs, bit, jit, string.buffer, ffi, bytecode, and errors."""
import io, os, random, re, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TESTS = os.path.join(ROOT, 'tools/parity/lua')

# Scripts from tools/parity/lua that are valid Lua 5.1 / LuaJIT 2.1 (no 5.3-only operators or utf8 lib).
COMPAT_SCRIPTS = [
    'arguments', 'deflate-long', 'errors-traceback', 'gc', 'gzip',
    'lfs', 'loading', 'lpeg', 'luatex', 'metamethods', 'mime',
    'numbers', 'os', 'patterns', 'unicode', 'zip', 'zlib',
]
UNORDERED = {'os', 'luatex'}
SORTED = '''local lines = {} local function print(...) local t = table.pack(...) for i = 1, t.n do t[i] = tostring(t[i]) end lines[#lines + 1] = table.concat(t, "\\t") end
%s
table.sort(lines) io.write(table.concat(lines, "\\n"), "\\n")
'''

COMMANDS = {
    'none': [],
    'version': ['--version'],
    'version-one-dash': ['-version'],
    'help': ['--help'],
    'credits': ['--credits'],
    'missing': ['nothing.lua'],
    'missing-lua': ['--lua=nothing.lua'],
    'args': ['a.lua', 'one', '--two', '-3', ''],
    'options': ['--fmt=x', '--progname', 'foo', '--shell-escape', 'a.lua', 'x'],
    'lua-option': ['--lua=a.lua', 'x', 'y'],
    'lua-apart': ['--lua', 'a.lua', 'x'],
    'luaonly': ['--luaonly', 'a.lua', 'x'],
    'jiton': ['--jiton', 'j.lua'],
    'jithash-lua51': ['--jithash=lua51', 'j.lua'],
    'jithash-luajit20': ['--jithash=luajit20', 'j.lua'],
    'unknown': ['--nonsense', 'a.lua'],
    'dashes': ['--', 'a.lua', 'z'],
    'nosocket': ['--nosocket', 'a.lua'],
    'safer': ['--safer', 'a.lua'],
    'directory': ['sub'],
    'no-suffix': ['a'],
}

CLOSE = 'local u = newproxy(true) getmetatable(u).__gc = function() print("closed") end x = u'
LUACONLY_COMMANDS = {
    'version': ['--luaconly', '-v'],
    'exec': ['--luaconly', '-e', 'print(1+2, _VERSION, jit.version, jit.status())'],
    'exec-multi': ['--luaconly', '-e', 'a=10', '-e', 'print(a*4+2)'],
    'exec-joff': ['--luaconly', '-joff', '-e', 'print(jit.status())'],
    'exec-jon': ['--luaconly', '-joff', '-jon', '-e', 'print(jit.status())'],
    'exec-opt': ['--luaconly', '-O0', '-e', 'print(jit.status())'],
    'exec-opt3': ['--luaconly', '-O3', '-e', 'print(jit.status())'],
    'exec-opt-minus': ['--luaconly', '-O-fold', '-e', 'print(jit.status())'],
    'exec-opt-param': ['--luaconly', '-Ohotloop=10', '-e', 'print(jit.status())'],
    'require-bit': ['--luaconly', '-l', 'bit', '-e', 'print(bit.tohex(bit.band(0xff, 0x0f)))'],
    'require-ffi': ['--luaconly', '-l', 'ffi', '-e', 'print(ffi.os, ffi.arch, ffi.sizeof("int"))'],
    'require-buf': ['--luaconly', '-l', 'string.buffer', '-e', 'print(require("string.buffer").new():put("ok"):get())'],
    'noenv': ['--luaconly', '-E', '-e', 'print("clean")'],
    'script-args': ['--luaconly', 'c.lua', 'x', 'y'],
    'dashes': ['--luaconly', '--', 'c.lua', 'z'],
    'bad-opt': ['--luaconly', '-Z'],
    'bad-jit-cmd': ['--luaconly', '-j', 'nonexistent_cmd'],
    'bad-opt-flag': ['--luaconly', '-Ononsenseflag'],
    'close': ['--luaconly', '-e', CLOSE],
    'close-exit': ['--luaconly', '-e', CLOSE + ' os.exit(3)'],
    'close-exit-true': ['--luaconly', '-e', CLOSE + ' os.exit(3, true)'],
    'close-other-code': ['--luaconly', '-e', 'local u = newproxy(true) getmetatable(u).__gc = function() print("closed") os.exit(7) end x = u'],
    'close-error': ['--luaconly', '-e', 'local u = newproxy(true) getmetatable(u).__gc = function() error("late") end x = u'],
    'pure-no-lualibs': ['--luaconly', '-e', 'print(lfs, md5, socket, unicode, string.explode)'],
}

ERRORS = {
    'syntax': [
        'x = = 1', 'for i=1 do end', 'if x then', 'local function end',
        'x = "abc', 'x = [[abc', 'goto nowhere', 'break', '::a:: ::a::',
        'return 1 2', 'x = 0x', "x = '\\400'", "x = '\\xzz'", 'f(',
        'a.b:c = 1', '--[[ no end', 'x = }', 'x = 1e', 'print("a\nb")',
        'x = 1 // 2', 'x = 1 & 2', 'x = 1 | 2', 'x = 1 << 2', 'x = ~1',
        'local t = {1,2', "x = '\\u{110000}'",
    ],
    'running': [
        'error("text")', 'error("text", 0)', 'error("text", 2)', 'error({})', 'error()',
        'error(12)', 'local t = nil; t.x = 1', 'local t = {} t.a.b = 1', 'undefined()',
        'local s = "a" .. {}', 'x = 1 + nil', 'x = {} < {}', 'x = 1 < "a"', 'x = #5',
        'x = "a" + 1', 'x = 1 + 2i', 'string.rep()', '("x"):rep({})',
        'require "nothing.here"', 'dofile "nothing.lua"',
        'local function f() error("deep") end local function g() f() end g()',
        'coroutine.wrap(function() error("inside") end)()',
        'for i = "a", 2 do end',
        'setmetatable({}, {__index = function(t, k) error("index " .. k) end}).abc()',
        'os.exit(true)', 'os.exit(false)', 'os.exit(7)',
        'io.write("no line end") os.exit(3, true)',
        'io.stderr:write("to stderr\\n")',
        'assert(false)', 'assert(nil, "message")', 'assert(false, {})',
        'return 5', 'print(...) print(select("#", ...))',
    ],
}

SNIPPETS = {
    'arith-grid': r'''
local vals = {0, -0.0, 1, -1, 2, -2, 3, 7, 10, 0.5, -0.5, 1.5, -1.5, 1e10, 1e-10, 2^31-1, -2^31, 2^32, 2^52, 1/0, -1/0, 0/0}
local out = {}
for i = 1, #vals do
  local a = vals[i]
  out[#out+1] = string.format("u:%s", tostring(-a))
  for j = 1, #vals do
    local b = vals[j]
    out[#out+1] = string.format("%d,%d:%s|%s|%s|%s|%s|%s|%s|%s|%s",
      i, j, tostring(a+b), tostring(a-b), tostring(a*b), tostring(a/b), tostring(a%b),
      tostring(a==b), tostring(a<b), tostring(a<=b), tostring(a~=b))
  end
end
print(#out, out[1], out[25], out[100], out[250], out[#out])
local h = 0
for i = 1, #out do
  local s = out[i]
  for k = 1, #s do h = (h * 31 + string.byte(s, k)) % 2147483647 end
end
print("arith_hash", h)
''',
    'compiled': r'''
jit.opt.start("hotloop=2", "hotexit=1")
local function f(t, i) if i == 40 then error("at " .. i) end return t[i % 7 + 1] end
local t, s = {1, 2.5, -3, 4, 2^31, 0.1, 7}, 0
print(pcall(function() for i = 1, 100 do s = s + f(t, i) end end)) print(s)
local n = 2147483600 for i = 1, 100 do n = n + 1 end print(n)
local co = coroutine.wrap(function() for i = 1, 100 do coroutine.yield(i * i) end end)
for i = 1, 100 do s = s + co() end print(s)
local m = setmetatable({}, {__index = function(_, k) return k * 2 end, __add = function(a, b) return b + 1 end})
for i = 1, 100 do s = s + m[i] + (m + i) end print(s)
local ffi = require("ffi")
local a = ffi.new("uint8_t[16]") for i = 0, 1000 do a[i % 16] = a[i % 16] + i end
local x = 0ULL for i = 0, 15 do x = x * 31 + a[i] end print(x)
local text = {} for i = 1, 50 do text[#text + 1] = ("x"):rep(i % 5) .. i end print(table.concat(text))
''',
    'numbers': r'''
print(0, -0.0, 1.0, 1.5, 1e14, 1e13, 1e-4, 1e-5, 1/0, -1/0, 0/0)
print(0x1p4, 0x1.8p2, 0x0.1p4, 0b0, 0b101010, 0B11111111)
local tests = {"0", "-0", "42", " 3.14 ", "1e10", "0xff", "0x1.8p+1", "0b1010", "inf", "-inf", "nan", "1LL", "", "abc", " 123abc "}
for _, s in ipairs(tests) do print("tonum", s, tostring(tonumber(s))) end
for b = 2, 36 do
  print("base", b, tostring(tonumber("10", b)), tostring(tonumber("101", b)))
end
print("numbase", tonumber(111, 2), tonumber(77, 8), tonumber(10, 16))
print("cdnum", tonumber(123LL), tonumber(-45LL), tonumber(99ULL), tonumber(2i))
''',
    'format-grid': r'''
local fmts = {"%d", "%i", "%u", "%o", "%x", "%X", "%08x", "%-6d", "%+d", "% d", "%#x", "%#o"}
local nums = {0, 1, -1, 42, -42, 1.9, -1.9, 255, 65535, 2147483647, -2147483648}
for _, f in ipairs(fmts) do
  local row = {}
  for _, n in ipairs(nums) do row[#row+1] = string.format(f, n) end
  print(f, table.concat(row, ","))
end
local ffmts = {"%f", "%.2f", "%8.3f", "%e", "%.4e", "%E", "%g", "%G", "%.14g"}
local fnums = {0, -0.0, 1, -1, 3.14159265358979, 1e-6, 1e12, 1/0, -1/0, 0/0}
for _, f in ipairs(ffmts) do
  local row = {}
  for _, n in ipairs(fnums) do row[#row+1] = string.format(f, n) end
  print(f, table.concat(row, ","))
end
print("q", string.format("%q|%q|%q|%q|%q|%q", "a\"b\\c\nd\0e", 1.5, true, false, nil, 0))
print("p", string.format("%p|%p|%p", nil, true, 42))
print("c", string.format("%c%c%c", 65, 66, 67))
print(pcall(string.format, "%d"), pcall(string.format, "%x %s", 1))
print("s", string.format("%5s|%-5s|%.2s", "ab", "ab", "abcdef"))
print("cd", string.format("%d|%u|%x|%X|%o", -5LL, 100ULL, 0x123456789abcdef0LL, 0xdeadbeefcafebabeULL, 64LL))
''',
    'patterns-escapes': r'''
print("\x41\x42\x43", "\u{41}\u{3b1}\u{1f600}", "a\z
   b")
print(string.find("hello world", "(%w+) (%w+)"))
print(string.match("2026-12-25", "(%d+)%-(%d+)%-(%d+)"))
print(string.gsub("foo bar baz", "%w+", string.upper, 2))
print(string.gsub("a(b(c)d)e", "%b()", "[%0]"))
local words = {}
for w in string.gmatch("one,two;three:four", "%f[%a]%a+") do words[#words+1] = w end
print(table.concat(words, "|"))
print(string.rep("ab", 4, "-"))
print(string.reverse("abcdef"), string.lower("AbC"), string.upper("AbC"))
print(string.byte("ABC", 1, -1))
print(string.char(72, 105, 33))
''',
    'tables-order': r'''
local t = {10, 20, 30, 40}
print("getn", table.getn(t), "maxn", table.maxn(t), "#t", #t)
t[10] = 100
print("maxn2", table.maxn(t))
table.insert(t, 2, 15)
print("rem", table.remove(t, 2), table.concat(t, ",", 1, 4))
local f1 = {}
table.foreachi({3, 1, 4}, function(i, v) f1[#f1+1] = i.."="..v end)
print("foreachi", table.concat(f1, ";"))
local p = table.pack(1, nil, 3)
print("pack", p.n, p[1], p[2], p[3], table.unpack(p, 1, p.n))
local m = {1, 2, 3, 4, 5}
table.move(m, 1, 3, 3)
print("move", table.concat(m, ","))
local tnew = require("table.new")
local tclear = require("table.clear")
local nt = tnew(8, 4)
for i = 0, 7 do nt[i] = i * 10 end
local ord = {}
for k, v in pairs(nt) do ord[#ord+1] = k..":"..v end
print("num_pairs_0_7", table.concat(ord, ","))
tclear(nt)
print("after_clear", next(nt), #nt)
local ht = {}
for i = 1, 20 do ht[i * 100] = i end
local hord = {}
for k, v in pairs(ht) do hord[#hord+1] = k..":"..v end
print("hash_num_order", table.concat(hord, ","))
local s = {5, 1, 4, 2, 3}
table.sort(s)
print("sort", table.concat(s, ","))
''',
    'math-prng': r'''
local seq = {}
for i = 1, 10 do seq[#seq+1] = string.format("%.12g", math.random()) end
print("def", table.concat(seq, ","))
for _, seed in ipairs({0, 1, 42, -1, 123456.75}) do
  math.randomseed(seed)
  local r = {}
  for i = 1, 6 do r[#r+1] = string.format("%.12g", math.random()) end
  for i = 1, 4 do r[#r+1] = tostring(math.random(100)) end
  for i = 1, 4 do r[#r+1] = tostring(math.random(-50, 50)) end
  print("seed", seed, table.concat(r, ","))
end
print("math", math.pow(2, 10), math.log10(1000), math.log(8, 2), math.ldexp(1.5, 3))
local m, e = math.frexp(12); print("frexp", m, e)
local ip, fp = math.modf(-3.25); print("modf", ip, fp)
print("trig", string.format("%.10g %.10g %.10g", math.atan2(1, 1), math.sinh(1), math.cosh(1)))
''',
    'compat51': r'''
print("_VERSION", _VERSION)
print("unpack", unpack({10, 20, 30}, 2, 3))
print("loadstring", assert(loadstring("return 6*7"))())
print("rawlen", rawlen("hello"), rawlen({1, 2, 3}))
local env = { x = 99 }
local function f() return x end
setfenv(f, env)
print("fenv", f(), getfenv(f) == env)
local p1 = newproxy(true)
getmetatable(p1).__tostring = function() return "proxy1" end
local p2 = newproxy(p1)
print("proxy", tostring(p1), tostring(p2), getmetatable(p1) == getmetatable(p2))
local ok, res = xpcall(function(a, b) return a + b end, tostring, 20, 22)
print("xpcall_args", ok, res)
local t = setmetatable({}, {
  __pairs = function() local i=0 return function() i=i+1 if i<=2 then return "k"..i, i*10 end end end,
  __ipairs = function() local i=0 return function() i=i+1 if i<=2 then return i, i*100 end end end,
  __len = function() return 77 end,
})
for k, v in pairs(t) do print("mp", k, v) end
for i, v in ipairs(t) do print("mi", i, v) end
print("mlen", #t)
local gsum = 0
for i = 1, 5 do
  if i == 3 then goto skip end
  gsum = gsum + i
  ::skip::
end
print("goto", gsum)
local co = coroutine.create(function(a)
  local b = coroutine.yield(a + 1)
  return b * 2
end)
print("co1", coroutine.status(co), coroutine.resume(co, 10))
print("co2", coroutine.status(co), coroutine.resume(co, 21))
print("co3", coroutine.status(co))
''',
    'bit': r'''
local xs = {0, 1, -1, 0x12345678, 0x80000000, 0xffffffff, -0x80000000}
for _, x in ipairs(xs) do
  print(bit.tobit(x), bit.bnot(x), bit.bswap(x), bit.tohex(x), bit.tohex(x, -4), bit.tohex(x, 0))
end
print(bit.band(0xff, 0x3c, 0x0f), bit.bor(1, 2, 4, 8), bit.bxor(0xaa, 0x55))
print(bit.lshift(1, 31), bit.rshift(-1, 1), bit.arshift(-1, 1), bit.rol(0x12345678, 8), bit.ror(0x12345678, 8))
print(bit.tobit(0x123456789abcdef0LL), bit.tohex(0x123456789abcdef0LL), bit.tohex(0x123456789abcdef0ULL, -16))
print(bit.band(0x123456789abcdef0LL, 0xffffffff00000000LL), bit.bswap(0x0102030405060708LL))
print(bit.lshift(1LL, 40), bit.rshift(-1LL, 4), bit.arshift(-16LL, 2), bit.rol(1ULL, 63), bit.ror(1ULL, 1))
''',
    'jit-control': r'''
print(jit.version, jit.version_num, jit.os, jit.arch)
print("status", jit.status())
jit.on()
print("on", jit.status())
jit.off()
print("off", jit.status())
jit.opt.start(2)
jit.opt.start("-fold", "+cse", "hotloop=56")
print("sec", jit.security("prng"), jit.security("strhash"), jit.security("strid"), jit.security("mcode"))
local ju = require("jit.util")
local function sample(a, b) local c = a + b; return c end
local info = ju.funcinfo(sample)
print("funcinfo", info.params, info.isvararg, info.nconsts >= 0, info.bytecodes > 0, info.linedefined > 0)
local up = 42
local function cl() return up end
print("uvname", ju.funcuvname(cl, 0))
''',
    'string-buffer': r'''
local buf = require("string.buffer")
local b = buf.new()
b:put("hello", " ", 123, "!"):putf(" %04x", 0xab)
print("len", #b, "str", tostring(b))
print("get3", b:get(3), "left", #b)
b:skip(2)
print("rest", b:get(), "empty", #b)
b:set("abcdef")
print("set", b:get(2), b:get())
b:put("temp"):reset()
print("reset", #b)
local cases = {nil, true, false, 0, -42, 3.14159, "", "hello\0world", {10, 20, 30}, {a = 1, b = {true, "x"}}}
for i = 1, #cases do
  local enc = buf.encode(cases[i])
  local dec = buf.decode(enc)
  if type(cases[i]) == "table" then
    print("ser", i, type(dec), dec[1], dec[2], dec[3], dec.a, dec.b and dec.b[2])
  else
    print("ser", i, tostring(dec), dec == cases[i])
  end
end
print("ser64", buf.decode(buf.encode(12345678901234LL)), buf.decode(buf.encode(999ULL)))
''',
    'cdata64-complex': r'''
print(type(1LL), type(1ULL), type(1i), getmetatable(1LL))
print(1LL + 2LL, 10LL - 3LL, 6LL * 7LL, 43LL / 10LL, 43LL % 10LL, (-43LL) / 10LL, (-43LL) % 10LL)
print(2LL ^ 10LL, 2ULL ^ 63ULL, -5LL, 1LL / 0LL, 1LL % 0LL, 1ULL / 0ULL, 1ULL % 0ULL)
print(1LL == 1, rawequal(1LL, 1LL), -1LL == 0xffffffffffffffffULL, -1LL < 0ULL, 1LL < 1.5, 1LL == 1.5)
print(0x7fffffffffffffffLL + 1LL, 0ULL - 1ULL)
local c = 3.5i
print("cx", c, c.re, c.im, c[0], c[1], c[2], c == 3.5i, c == 0)
''',
    'ffi-types': r'''
local ffi = require("ffi")
print("abi", ffi.os, ffi.arch, ffi.abi("64bit"), ffi.abi("le"), ffi.abi("be"), ffi.abi("fpu"))
ffi.cdef[[
  typedef struct { int8_t a; int32_t b; double c; } S1;
  typedef union { uint32_t u; float f; uint8_t b[4]; } U1;
  typedef struct { unsigned a:3; unsigned b:5; int c:8; } BF;
  typedef enum { E_ZERO, E_FIVE = 5, E_SIX } E1;
  struct Outer { struct { int x; int y; }; int z; };
]]
print("sz", ffi.sizeof("S1"), ffi.alignof("S1"), ffi.offsetof("S1", "a"), ffi.offsetof("S1", "b"), ffi.offsetof("S1", "c"))
print("bf", ffi.sizeof("BF"), ffi.offsetof("BF", "a"), ffi.offsetof("BF", "b"), ffi.offsetof("BF", "c"))
local s = ffi.new("S1", {a = -5, b = 1000, c = 2.5})
print("s", s.a, s.b, s.c)
local u = ffi.new("U1")
u.f = 1.0
print("u", u.u, u.b[0], u.b[1], u.b[2], u.b[3])
local bf = ffi.new("BF", 5, 19, -7)
print("bfv", bf.a, bf.b, bf.c)
local o = ffi.new("struct Outer", {x = 1, y = 2, z = 3})
print("outer", o.x, o.y, o.z)
print("enum", ffi.C.E_ZERO, ffi.C.E_FIVE, ffi.C.E_SIX)
local arr = ffi.new("int[?]", 5, 10, 20, 30, 40, 50)
print("vla", ffi.sizeof(arr), arr[0], arr[4])
local p = arr + 2
print("ptr", p[0], p[-1], p[1], p - arr, p > arr, p == arr + 2, ffi.cast("void*", 0) == nil)
local buf = ffi.new("char[16]")
ffi.copy(buf, "hello world")
print("str", ffi.string(buf), ffi.string(buf, 5))
ffi.fill(buf, 4, 65)
print("fill", ffi.string(buf, 5))
ffi.errno(22)
print("errno", ffi.errno())
ffi.errno(0)
print("istype", ffi.istype("int", ffi.new("int")), ffi.istype("const int *", ffi.typeof("unsigned int *")), ffi.istype("S1", ffi.typeof("S1 *")))
''',
    'ffi-metatype': r'''
local ffi = require("ffi")
ffi.cdef[[ typedef struct { double x, y; } Vec2; ]]
local Vec2
Vec2 = ffi.metatype("Vec2", {
  __add = function(a, b) return Vec2(a.x + b.x, a.y + b.y) end,
  __sub = function(a, b) return Vec2(a.x - b.x, a.y - b.y) end,
  __unm = function(a) return Vec2(-a.x, -a.y) end,
  __len = function(a) return math.sqrt(a.x*a.x + a.y*a.y) end,
  __eq = function(a, b) return a.x == b.x and a.y == b.y end,
  __tostring = function(a) return string.format("(%g,%g)", a.x, a.y) end,
  __index = { dot = function(a, b) return a.x*b.x + a.y*b.y end },
})
local a = Vec2(3, 4)
local b = Vec2(1, 2)
local c = a + b
print("mt", tostring(a), tostring(c), tostring(c - b), tostring(-b), #a, a:dot(b), c - b == a, a == b)
''',
    'ffi-clib': r'''
local ffi = require("ffi")
ffi.cdef[[
  size_t strlen(const char *s);
  int strcmp(const char *a, const char *b);
  int strncmp(const char *a, const char *b, size_t n);
  char *strcpy(char *dst, const char *src);
  char *strcat(char *dst, const char *src);
  void *memset(void *s, int c, size_t n);
  int memcmp(const void *a, const void *b, size_t n);
  char *strchr(const char *s, int c);
  char *strstr(const char *hay, const char *ned);
  int atoi(const char *s);
  long strtol(const char *s, char **endp, int base);
  double sqrt(double x);
  size_t my_len(const char *s) asm("strlen");
]]
print("strlen", ffi.C.strlen("hello"), ffi.C.my_len("world!"))
print("strcmp", ffi.C.strcmp("abc", "abc") == 0, ffi.C.strcmp("abc", "abd") < 0, ffi.C.strncmp("abcdef", "abcxyz", 3) == 0)
local b = ffi.new("char[32]")
ffi.C.strcpy(b, "foo")
ffi.C.strcat(b, "bar")
print("strcat", ffi.string(b))
local p = ffi.C.strchr(b, string.byte("b"))
print("strchr", ffi.string(p))
local q = ffi.C.strstr(b, "oba")
print("strstr", ffi.string(q))
ffi.C.memset(b, 65, 4)
print("memset", ffi.string(b, 6), ffi.C.memcmp(b, "AAAAar", 6) == 0)
print("conv", ffi.C.atoi("  -42 "), ffi.C.strtol("0x1f", nil, 0), ffi.C.sqrt(81))
''',
    'bytecode': r'''
local function make(k)
  local function fib(n)
    if n < 2 then return n end
    return fib(n - 1) + fib(n - 2)
  end
  local function pair(a, b) return a + b + k, a * b end
  return function(...)
    local args = {...}
    local s = 0
    for i = 1, #args do s = s + args[i] end
    local x, y = pair(fib(8), s)
    return x, y, 10LL + 20LL, (3i).im
  end
end
for _, strip in ipairs({false, true}) do
  local d = string.dump(make, strip)
  assert(d:sub(1, 4) == "\27LJ\2")
  local f = assert(loadstring(d))
  local g = f(5)
  print("bc", strip, g(1, 2, 3, 4))
end
''',
}


def archive(method, names):
    out = io.BytesIO()
    r = random.Random(5)
    with zipfile.ZipFile(out, 'w', method) as z:
        for i, n in enumerate(names):
            info = zipfile.ZipInfo(n, (2020, 1 + i, 2, 3, 4, 6))
            info.compress_type = method
            z.writestr(info, '' if i == 1 else ''.join('line %d %s\n' % (j, 'abc'[j % 3] * r.randrange(9)) for j in range(4 + 90 * i)))
    return out.getvalue()


def cases():
    zips = {
        'luazip.zip': archive(zipfile.ZIP_DEFLATED, ['a.txt', 'empty', 'dir/b.txt']),
        'a3.zip': archive(zipfile.ZIP_STORED, ['a.txt', 'none', 'c']),
        'a3.ext3': archive(zipfile.ZIP_DEFLATED, ['only.txt']),
    }
    for name in COMPAT_SCRIPTS:
        f = name + '.lua'
        with open(os.path.join(TESTS, f), 'rb') as h:
            text = h.read()
        if name in UNORDERED:
            text = SORTED.encode() % text
        yield 'script-' + name, dict({f: text}, **(zips if name == 'zip' else {})), [f], {}

    for kind, all_errs in ERRORS.items():
        for i, text in enumerate(all_errs):
            yield '%s-%d' % (kind, i + 1), {'a.lua': 'print "start"\n' + text + '\n'}, ['a.lua', 'p', 'q'], {}

    show = {
        'a.lua': 'for i = -9, 9 do if arg[i] then print(i, arg[i]) end end print(..., socket ~= nil, lfs ~= nil)',
        'j.lua': 'print(jit.status())',
        'sub/b.lua': '',
    }
    for name, args in COMMANDS.items():
        yield 'command-' + name, show, args, {}

    yield 'command-shebang', {'a.lua': '#!/usr/bin/env texluajit\nprint("ran", debug.getinfo(1).currentline)'}, ['a.lua'], {}
    yield 'command-luatexdir', {'d/s.lua': 'print("found", arg[0], lua.startupfile)'}, ['s.lua'], {'LUATEXDIR': 'd'}
    yield 'command-modules', {'a.lua': 'print(require("m").x, require("p.q")) print(package.loaded.m)', 'm.lua': 'print(...) return {x = 5}', 'p/q.lua': 'print(...)'}, ['a.lua'], {}

    c_files = {
        'c.lua': 'for i = -5, 5 do if arg[i] then print(i, arg[i]) end end print(...)',
    }
    for name, args in LUACONLY_COMMANDS.items():
        yield 'luaconly-' + name, c_files, args, {}

    for name, code in SNIPPETS.items():
        yield 'jit-' + name, {'s.lua': code.lstrip()}, ['--luaconly', 's.lua'], {}


def mask(b):
    b = re.sub(rb'0x[0-9a-f]{6,}', b'ADDRESS', b)
    # Strip trailing [C]: at ADDRESS frame that LuaJIT's C main appends after main chunk
    b = re.sub(rb'\n\t\[C\]: at ADDRESS(?=\n(?!\t)|$)', b'', b)
    return b.replace(b"'ffi.number'", b"'tonumber'").replace(b"'loadstring'", b"'load'").replace(b"'socket.core.", b"'socket.").replace(b"'mime.core.", b"'mime.")
