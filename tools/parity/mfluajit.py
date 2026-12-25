"""MFLuaJIT parity suite: all MFLua tests plus LuaJIT 2.1 dialect, bit, jit, ffi, and string.buffer."""
from mflua import CLOCK, cases as mflua_cases, end_script, mask

LUAJIT_SCRIPT = r'''
print("VER", _VERSION)
print("JIT_VER", jit.version)
print("BIT", bit.band(0xff, 0x0f), bit.bor(0x10, 0x05), bit.bxor(0xff, 0xaa),
      bit.lshift(1, 8), bit.rshift(256, 4), bit.arshift(-16, 2), bit.rol(1, 3), bit.tohex(0xdeadbeef, 8))
print("BIT32", bit32.band(0xff, 0x0f), bit32.extract(0xabcd, 4, 8))
print("NUMS", tostring(1), tostring(1.0), tostring(1.5), tostring(0/0 == 0/0))
print("UNPACK", table.concat({unpack({10, 20, 30})}, ","))
local env = {x = 99}
local function f() return x end
setfenv(f, env)
print("ENV", f(), getfenv(f).x)
local p = newproxy(true)
getmetatable(p).__tostring = function() return "proxy_ok" end
print("PROXY", tostring(p))
local ffi = require("ffi")
ffi.cdef[[
  typedef struct { int32_t x; int32_t y; } pt_t;
]]
local pt = ffi.new("pt_t", {10, 25})
print("FFI", ffi.sizeof("pt_t"), pt.x, pt.y, pt.x + pt.y)
local arr = ffi.new("uint16_t[4]", {1, 2, 3, 4})
print("FFI_ARR", arr[0], arr[3], ffi.sizeof(arr))
ffi.cdef("int snprintf(char *, size_t, const char *, ...); void qsort(void *, size_t, size_t, int (*)(const int *, const int *)); double cbrt(double);")
local text = ffi.new("char[40]")
print("FFI_CALL", ffi.C.snprintf(text, 40, "%d %s %.2f", ffi.new("int", 7), "seven", 7.5), ffi.string(text), ffi.load("m").cbrt(27))
local some = ffi.new("int[5]", 4, 2, 5, 1, 3)
ffi.C.qsort(some, 5, 4, function(x, y) return x[0] - y[0] end)
print("FFI_BACK", some[0], some[1], some[2], some[3], some[4])
print("FFI_ERROR", pcall(ffi.C.qsort, some, 5, 4, function() error("stop", 0) end))
local buf = require("string.buffer")
local b = buf.new()
b:put("hello"):put(" "):put("jit")
print("BUF", #b, b:get())
local enc = buf.encode({a = 1, b = "two", c = {3, 4}})
local dec = buf.decode(enc)
print("BUF_SER", dec.a, dec.b, dec.c[1], dec.c[2])
'''


def cases():
    for c in mflua_cases():
        yield c
    yield 'luajit-dialect-libs', {'mflua.lua': end_script(LUAJIT_SCRIPT)}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
