"""texlua: the scripts of cmd/lua_cmd/tests, the command line, error messages, and the release's own Lua programs."""
import io, os, random, re, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TESTS = os.path.join(ROOT, 'cmd/lua_cmd/tests')
SCRIPTS = os.path.join(ROOT, 'texlive-release/texmf-dist/scripts')

# these print what `pairs` gives, whose order differs from run to run
UNORDERED = {'os', 'luatex'}
SORTED = '''local lines = {} local function print(...) local t = table.pack(...) for i = 1, t.n do t[i] = tostring(t[i]) end lines[#lines + 1] = table.concat(t, "\\t") end
%s
table.sort(lines) io.write(table.concat(lines, "\\n"), "\\n")
'''

ERRORS = {
    'syntax': ['x = = 1', 'for i=1 do end', 'if x then', 'local function end', 'x = "abc', 'x = [[abc', 'goto nowhere', 'break', '::a:: ::a::',
               'return 1 2', 'x = 0x', "x = '\\400'", "x = '\\xzz'", 'local a <const> = 1', 'f(', 'a.b:c = 1', '--[[ no end', 'x = }', 'x = 1e', 'print("a\nb")', '\x01', 'x = ~', 'local t = {1,2', "x = '\\u{110000000}'"],
    'running': ['error("text")', 'error("text", 0)', 'error("text", 2)', 'error({})', 'error()', 'error(setmetatable({}, {__tostring = function() return "own" end}))', 'error(12)',
                'local t = nil; t.x = 1', 'local t = {} t.a.b = 1', 'undefined()', 'local s = "a" .. {}', 'x = 1 + nil', 'x = {} < {}', 'x = 1 < "a"', 'x = #5', 'x = 1 // 0', 'x = 1 & 1.5', 'x = "a" + 1',
                'string.rep()', '("x"):rep({})', 'require "nothing.here"', 'dofile "nothing.lua"', 'local function f() error("deep") end local function g() f() end g()',
                'coroutine.wrap(function() error("inside") end)()', 'for i = 1, 10, 0 do end', 'for i = "a", 2 do end', 'setmetatable({}, {__index = function(t, k) error("index " .. k) end}).abc()', 'os.exit(true)', 'os.exit(false)', 'os.exit(7)', 'io.write("no line end") os.exit(3, true)',
                'io.stderr:write("to stderr\\n")', 'local t = setmetatable({}, {__gc = function() print("closing") end}) t = nil', 'assert(false)', 'assert(nil, "message")', 'assert(false, {})', 'return 5', 'print(...) print(select("#", ...))'],
}
COMMANDS = {
    'none': [], 'version': ['--version'], 'version-one-dash': ['-version'], 'help': ['--help'], 'credits': ['--credits'], 'missing': ['nothing.lua'], 'missing-lua': ['--lua=nothing.lua'],
    'args': ['a.lua', 'one', '--two', '-3', ''], 'options': ['--fmt=x', '--progname', 'foo', '--shell-escape', 'a.lua', 'x'], 'lua-option': ['--lua=a.lua', 'x', 'y'], 'lua-apart': ['--lua', 'a.lua', 'x'],
    'luaonly': ['--luaonly', 'a.lua', 'x'], 'unknown': ['--nonsense', 'a.lua'], 'dashes': ['--', 'a.lua', 'z'], 'nosocket': ['--nosocket', 'a.lua'], 'safer': ['--safer', 'a.lua'], 'directory': ['sub'], 'no-suffix': ['a'],
}


def scripts():
    yield 'luaotfload/luaotfload-tool.lua', [['--help'], ['--version'], ['--bisect=status'], ['--nonsense'], []]
    yield 'make4ht/make4ht', [['--help'], ['--version'], [], ['nothing.tex'], ['-m', 'draft', '-a', 'debug', 'nothing.tex']]
    yield 'tex4ebook/tex4ebook', [['--help'], ['--version'], [], ['-f', 'epub', 'nothing.tex']]
    yield 'lwarp/lwarpmk.lua', [[], ['print'], ['html'], ['cleanall'], ['nonsense'], ['--help']]
    yield 'extractbb/extractbb.lua', [['--version'], [], ['nothing.png'], ['-O', 'a.pdf']]
    yield 'texlive/rungs.lua', [['--version']]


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
    zips = {'luazip.zip': archive(zipfile.ZIP_DEFLATED, ['a.txt', 'empty', 'dir/b.txt']), 'a3.zip': archive(zipfile.ZIP_STORED, ['a.txt', 'none', 'c']), 'a3.ext3': archive(zipfile.ZIP_DEFLATED, ['only.txt'])}
    for f in sorted(os.listdir(TESTS)):
        name = f[:-4]
        with open(os.path.join(TESTS, f), 'rb') as h:
            text = h.read()
        if name in UNORDERED:
            text = SORTED.encode() % text
        yield name, dict({f: text}, **(zips if name == 'zip' else {})), [f], {}
    for kind, all in ERRORS.items():
        for i, text in enumerate(all):
            yield '%s-%d' % (kind, i + 1), {'a.lua': 'print "start"\n' + text + '\n'}, ['a.lua', 'p', 'q'], {}
    show = {'a.lua': 'for i = -9, 9 do if arg[i] then print(i, arg[i]) end end print(..., socket ~= nil, lfs ~= nil)', 'sub/b.lua': ''}
    for name, args in COMMANDS.items():
        yield 'command-' + name, show, args, {}
    yield 'command-shebang', {'a.lua': '#!/usr/bin/env texlua\nprint("ran", debug.getinfo(1).currentline)'}, ['a.lua'], {}
    yield 'command-luatexdir', {'d/s.lua': 'print("found", arg[0], lua.startupfile)'}, ['s.lua'], {'LUATEXDIR': 'd'}
    yield 'command-modules', {'a.lua': 'print(require("m").x, require("p.q")) print(package.loaded.m)', 'm.lua': 'print(...) return {x = 5}', 'p/q.lua': 'print(...)'}, ['a.lua'], {}
    for script, runs in scripts():
        for i, args in enumerate(runs):
            yield 'program-%s-%d' % (os.path.basename(script), i + 1), {'a.pdf': b'%PDF-1.4\n', 'x.tex': 'x'}, [os.path.join(SCRIPTS, script)] + args, {'TEXMFVAR': 'var', 'TEXMFCACHE': 'var'}


def mask(b):
    b = re.sub(rb'0x[0-9a-f]{6,}', b'ADDRESS', b)
    # the same functions; which name an error shows changes from run to run
    return b.replace(b"'ffi.number'", b"'tonumber'").replace(b"'loadstring'", b"'load'").replace(b"'socket.core.", b"'socket.").replace(b"'mime.core.", b"'mime.")
