#!/usr/bin/env python3
"""luatex and luahbtex against the release: DVI, PDF, log, terminal, exit code and every other file.

`python3 tools/parity/luatex.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--calls N] [--engine luajittex]`
With `--engine luajittex` it is luajittex and luajithbtex against the native build in `bin/ref`, here and in the other suites called luatex_*.
Every line of `luatex-docs/NAME.tex` after its line `%%` is a document of its own (cases `NAME-...`), with a format that each program made itself;
`luatex_made.py` makes more of these: `vf-...` with virtual fonts and `callback-...`; `luatex_images.py` makes `image-...` `luatex_pdfe.py` `pdfe-...`, `luatex_fonts.py` `wide-...`, `luatex_defined.py` `define-...` with fonts made in Lua and `luatex_boot.py` `boot-...` and `used-...` with scripts that start TeX and nodes in use.
Every function of the Lua libraries gets good and bad arguments (cases `lib-...`), one process for each function.
A call that ends the release by a signal is left out and counted; Blood does not copy crashes.
Addresses of Lua objects are hidden, and the size of memory in a format's log.
"""
import argparse, difflib, gzip, os, re, resource, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BIN = os.path.join(ROOT, 'texlive-release/bin')
RELEASE = os.path.join(BIN, 'universal-darwin')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'C', 'max_print_line': '2000', 'VARTEXFONTS': './made'}
sys.path.insert(0, HERE)
import luatex_boot, luatex_defined, luatex_fonts, luatex_images, luatex_made, luatex_pdfe, tex

LUAJIT = False


def engine_option(ap):
    ap.add_argument('--engine', default='luatex', choices=['luatex', 'luajittex'], help='luajittex: its programs stand for those of LuaTeX, and the native build for the release')


def use_engine(name):
    global LUAJIT, RELEASE
    if name == 'luajittex':
        LUAJIT, RELEASE = True, os.path.join(BIN, 'ref')


def command(bin_dir, prog):
    """How a program of LuaTeX is called, or what stands for it with LuaJIT, where all formats belong to one program."""
    if not LUAJIT:
        return [os.path.join(bin_dir, prog)]
    if prog == 'luahbtex':
        return [os.path.join(bin_dir, 'luajithbtex')]
    return [os.path.join(bin_dir, 'luajittex'), '-progname=' + prog]


INI = tex.INI_PRE + '\\directlua{tex.enableprimitives("",tex.extraprimitives())}\n'
LIBS = 'tex token texio status callback lang node node.direct font vf pdf img pdfscanner sio fio'.split()
# these end the job, wait for the terminal, or belong to parts tested elsewhere
SKIP = {'tex.finish', 'tex.runtoks', 'node.direct', 'node.usedlist', 'node.direct.usedlist'}

CALLS = r'''
local name, count, skip = NAME, COUNT, {SKIPPED}
local f = _G
for w in name:gmatch("[^.]+") do f = f[w] end
local out = io.open("calls.txt", "w")
local seed = 0
for i = 1, #name do seed = (seed * 31 + name:byte(i)) % 2147483647 end
local function rnd(n) seed = (seed * 16807) % 2147483647 return seed % n + 1 end
local glyph, glue, copy = 0, 0, function(n) return n end
if NODES then
  glyph = node.new("glyph") glyph.font = 1 glyph.char = 65
  glue = node.new("glue") glue.width = 65536
  copy = node.copy
end
local pool = {
  function() return nil end, function() return true end, function() return false end, function() return 0 end,
  function() return 1 end, function() return -1 end, function() return 7 end, function() return 65 end, function() return 255 end, function() return 300 end,
  function() return 3.7 end, function() return 2^40 end, function() return 1/0 end, function() return -2147483648 end, function() return 1114112 end,
  function() return "" end, function() return "abc" end, function() return "relax" end, function() return "count" end, function() return "hsize" end,
  function() return "parskip" end, function() return "global" end, function() return "zork" end, function() return "12" end, function() return "3pt" end,
  function() return "everypar" end, function() return "tenrm" end, function() return "\255\254x" end, function() return "log" end, function() return "term and log" end,
  function() return "thinmuskip" end, function() return "vmode" end, function() return "hyphenate" end, function() return "textfont" end,
  function() return {} end, function() return {1, 2, 3} end, function() return {"a", "b"} end, function() return {width = 65536, stretch = 7} end,
  function() return print end, function() return copy(glyph) end, function() return copy(glue) end, function() return lang.new() end, function() return token.create("hbox") end,
}
local direct = name:match("^node%.direct")
local later
if name:match("^node%.") then
  -- nodes of every type with fields set at random, and lists of them
  local fields = "width height depth shift char font lang left right kern penalty value stretch shrink stretch_order shrink_order glue_set glue_sign glue_order level index class cost xoffset yoffset expansion_factor surround pen_inter user_id stream mode objnum fam options data"
  local function one(id, sub)
    local n = node.new(id, sub)
    for w in fields:gmatch("%S+") do
      if rnd(3) == 1 and node.has_field(n, w) and not (w == "data" and id ~= 29) and not (w == "value" and (id == 8 or id == 38 or id == 40)) and w ~= "options" and w ~= "font" then
        n[w] = (w:match("order") or w == "glue_sign") and rnd(3) - 1 or w == "glue_set" and rnd(100) / 16 or w == "char" and 64 + rnd(60) or w == "fam" and rnd(4) - 1 or w == "class" and 3 or (rnd(5) - 2) * 21845
      end
    end
    if rnd(3) == 1 and n.attr == nil and node.has_field(n, "attr") then node.set_attribute(n, rnd(4), rnd(9)) end
    if id == 29 then n.font = rnd(5) == 1 and 0 or 1 n.char = 64 + rnd(60) n.subtype = rnd(4) - 1 end
    if id == 10 then n.dir = rnd(2) == 1 and "+TRT" or "-TRT" end
    return n
  end
  local plain = {29, 29, 29, 29, 12, 13, 14, 2, 11, 7, 8, 6}
  local function list(k)
    local head, last
    for i = 1, k do
      local id = plain[rnd(#plain)]
      local n = one(id, id == 8 and 7 or id == 12 and rnd(10) - 1 or id == 13 and rnd(3) - 1 or nil)
      if id == 7 then
        if rnd(2) == 1 then n.pre = one(29) end
        if rnd(3) == 1 then n.post = one(29) end
        if rnd(2) == 1 then local g = one(29) g.next = one(29) node.slide(g) n.replace = g end
      end
      if last then last.next = n n.prev = last else head = n end
      last = n
    end
    return head
  end
  local function box(id) local b = one(id) if rnd(4) > 1 then b.list = id == 0 and list(rnd(4)) or one(({0, 1, 2, 12, 13})[rnd(5)]) end return b end
  local function some()
    local r = rnd(12)
    if r <= 4 then return list(rnd(6)) end
    if r <= 6 then return box(rnd(2) - 1) end
    if r == 7 then return node.hpack(list(rnd(5)), rnd(200) * 65536, "exactly") end
    if r == 8 then local g = one(12, 100) g.leader = box(0) return g end
    if r == 9 then local w = ({0, 1, 2, 3, 7, 8, 9, 16, 18, 19, 20, 21, 22, 24, 29, 30, 31, 32})[rnd(18)] return one(8, w) end
    if r == 10 then local n = one(18) n.nucleus = node.new(23) if rnd(2) == 1 then n.sub = node.new(23) end return n end
    local id = ({0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 33, 34, 38, 39, 41})[rnd(34)]
    return one(id)
  end
  local function wrap(n) return direct and node.direct.todirect(n) or n end
  local usual = pool
  local lists = {}
  pool = {}
  for i = 1, 60 do pool[#pool + 1] = function() local n = some() lists[#lists + 1] = n return wrap(n) end end
  for i = 1, 40 do pool[#pool + 1] = function()
    if #lists == 0 then return nil end
    local n = lists[#lists]
    for k = 1, rnd(3) - 1 do n = n.next or n end
    return wrap(n)
  end end
  -- `node.direct` takes any number for a node, and the release then reads or writes whatever is there
  local plain_values = {1, 2, 3, 16, 17, 33, 35, 39}
  local takes_numbers = ("setwidth setheight setdepth setwhd setshift setkern setpenalty setchar setfont setsubtype setfam setoffsets setexpansion setdata setlang setglue setdirection setdir hpack vpack set_attribute unset_attribute has_attribute find_attribute get_attribute uses_font count is_char"):find((name:match("[^.]+$")))
  for i = 1, 30 do pool[#pool + 1] = usual[direct and plain_values[rnd(#plain_values)] or rnd(28)] end
  if takes_numbers then later = function() return usual[rnd(28)]() end end
  for _, w in ipairs{"exactly", "additional", "TLT", "TRT", "+TRT", "display", "cramped", "width", "subtype", "head", "list", "glue", "glyph", "whatsit", "kern", "next", "char", "dir", "data", "attr"} do pool[#pool + 1] = function() return w end end
end
local function look(n, depth)
  local r = tostring(n)
  local id = n.id
  for _, w in ipairs{"width", "height", "depth", "char", "font", "lang", "attr", "kern", "penalty", "shift", "glue_set", "glue_sign", "glue_order", "dir", "stretch", "shrink", "leader", "value", "expansion_factor", "surround", "level"} do
    local ok, v = pcall(function() if id == 8 and w == "value" then return nil end return n[w] end)
    if ok and v ~= nil then r = r .. " " .. w .. "=" .. tostring(v) end
  end
  if n.attr then local a = n.attr.next while a do r = r .. " [" .. a.number .. "]=" .. a.value a = a.next end end
  if depth < 4 then
    for _, w in ipairs{"pre", "post", "replace", "nucleus", "sub", "components"} do local ok, v = pcall(function() return n[w] end) if ok and type(v) == "userdata" then r = r .. " " .. w .. ":" .. look(v, depth + 1) end end
    if id < 2 or id == 24 or id == 25 or id == 5 or id == 3 then local v = n.head local k = 0 while v and k < 20 do r = r .. " (" .. look(v, depth + 1) .. ")" v = v.next k = k + 1 end end
  end
  return r
end
local function show(v, depth)
  local t = type(v)
  if name:match("^node%.") and (t == "userdata" and node.is_node(v)) then
    local r, k = look(v, 0), 0
    v = v.next
    while v and k < 20 do r = r .. "\n   -> " .. look(v, 0) v = v.next k = k + 1 end
    return r
  end
  if t == "table" and depth < 3 then
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    for i, k in ipairs(keys) do keys[i] = tostring(k) .. "=" .. show(v[k], depth + 1) end
    return "{" .. table.concat(keys, ",") .. "}"
  end
  if t == "string" then return string.format("%q", v) end
  if t == "userdata" and token.is_token(v) then return "token " .. tostring(v.cmdname) .. " " .. tostring(v.csname) .. " " .. tostring(v.index) end
  return (math.type and math.type(v) or t) .. ":" .. tostring(v)
end
-- with too few arguments these give back what lies on the stack
local least = ({["node.direct.insert_before"] = 3, ["node.direct.insert_after"] = 3, ["node.direct.setglue"] = 4LEAST})[name] or 0
local call
function call(i, ...)
  out:write(i, " ") out:flush()
  if skip[i] then out:write("left out\n") return end
  local n = select("#", ...)
  if n < least then n = n + 1 return call(i, table.unpack({[n] = 0, ...}, 1, n)) end
  for k = 1, n do out:write(k > 1 and ", " or "(", show((select(k, ...)), 0)) end
  out:write(") -> ") out:flush()
  local r = table.pack(pcall(f, ...))
  for k = 1, r.n do out:write(show(r[k], 0), " ") end
  out:write("\n") out:flush()
end
if type(f) ~= "function" then out:write(show(f, 0), "\n") return end
if tex then tex.init_rand(5) end
call(0)
for i = 1, #pool do call(i, pool[i]()) end
for i = #pool + 1, count do
  local n = rnd(4) + 1
  local a = {}
  for k = 1, n do a[k] = (k > 1 and later and rnd(3) == 1 and later or pool[rnd(#pool)])() end
  call(i, table.unpack(a, 1, n))
end
out:write("end\n") out:close()
'''


# LuaJIT has something else than 5.3 there
LEAST = ', ["tex.scantoks"] = 3' + ''.join(', ["%s"] = 2' % n for n in ('tex.setattribute', 'tex.setcount', 'tex.setdimen', 'tex.setskip', 'tex.setmuskip', 'tex.settoks', 'tex.setbox', 'node.direct.setbox'))


def clean(data, *hidden):
    for h in hidden:
        data = data.replace(h.encode(), b'WORK')
    data = re.sub(rb'0x[0-9a-f]{6,}', b'0xADDRESS', data)
    # two names of one function: the release takes the one that its table with a random order has first
    data = re.sub(rb"to 'tex\.is(mu)?(skip|glue)'", rb"to 'tex.is\1skip'", data)
    data = re.sub(rb"to '([sf]io\.read(cardinal|integer)1)le'", rb"to '\1'", data)
    data = data.replace(b"to 'os.kpsepopen'", b"to 'io.popen'")
    # the size of Lua's heap, and numbers that the release takes from its own machine code
    data = re.sub(rb'(luastate_bytes|dvi_gone|dvi_ptr)=(?:integer|number):-?\d+', rb'\1=N', data)
    # the subtype of such a node is never set
    data = re.sub(rb': attribute_list -?\d+>', b': attribute_list>', data)
    # characters and commands that don't exist get names and category codes from beyond the tables
    data = re.sub(rb'token \w+ nil (nil|0)', b'token of no kind', data)
    data = re.sub(rb'\nwarning  \(token lib\): not a good token, catcode 9 can not be returned, so 12 will be used\n', b'', data)
    # made of the time and the directory
    data = re.sub(rb'/ID \[ <[0-9A-F]{32}> <[0-9A-F]{32}> \]', b'/ID', data)
    # the place of an image among Lua's references, and references that wait for the garbage collector
    data = re.sub(rb'<img ([^\n>]+) : \d+ >', rb'<img \1 : N >', data)
    data = re.sub(rb'ref_count=\d+', b'ref_count=N', data)
    if LUAJIT:
        # an image and its data are collected in any order
        data = data.replace(b'ERROR in finalizer: disposing image dict that has references\n', b'')
        # os.kpsepopen makes a file that LuaJIT does not know as one
        data = data.replace(b"ERROR in finalizer: bad argument #1 to '?' (FILE* expected, got userdata)\n", b'')
    # where the formats are
    data = re.sub(rb'(INPUT \S*/)(universal-darwin|luatex\w+|release|new|ref|jt\w*)/', rb'\1BIN/', data)
    # argument 0 is whatever lies on the stack
    return re.sub(rb"(argument #0 to [^(]*\([^()]*got )[^)]*", rb"\1?", data)


# around programs that read damaged files, for which the original may take any amount of memory; what they say on stderr stays apart
LIMITED = [sys.executable, os.path.join(ROOT, 'tools/limited'), '-m', '4', '-f', '0.09', '/bin/sh', '-c', 'exec "$@" 2>.errors', 'sh']


def limit():
    """A program that runs away must not fill the disk."""
    resource.setrlimit(resource.RLIMIT_FSIZE, (100 << 20, 100 << 20))


def run(bin_dir, prog, files, args, times=1, formats=None, stdin=b'', after=None, seconds=60, more={}, limited=False):
    with tempfile.TemporaryDirectory() as top:
        d = os.path.realpath(top)
        for name, data in files.items():
            p = os.path.join(d, name)
            if data is None:
                os.makedirs(p, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                f.write(data.encode('utf-8', 'surrogateescape') if isinstance(data, str) else data)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        e.update(ENV, PATH=RELEASE + ':' + os.path.join(BIN, 'universal-darwin') + ':/usr/bin:/bin')
        e.update(more)
        if formats:
            e['TEXFORMATS'] = formats + '$SELFAUTOLOC'
        got = {'terminal': b''}
        for args in [args] * times + ([after] if after else []):
            try:
                r = subprocess.run((LIMITED if limited else []) + command(bin_dir, prog) + args, cwd=d, env=e, input=stdin, capture_output=True, timeout=seconds, preexec_fn=limit)
                errors = r.stderr
                if limited and os.path.exists(os.path.join(d, '.errors')):
                    with open(os.path.join(d, '.errors'), 'rb') as f:
                        errors = f.read()
                    os.remove(f.name)
                got['terminal'] += r.stdout + b'\n-- status %d --\n' % r.returncode + errors
                got['status'] = b'%d' % r.returncode
            except subprocess.TimeoutExpired:
                got['terminal'] += b'timeout'
                got['status'] = b'timeout'
                break
        for base, _, names in os.walk(d):
            for n in names:
                p = os.path.join(base, n)
                rel = os.path.relpath(p, d)
                if not n.endswith('.fmt') and rel not in files:
                    with open(p, 'rb') as f:
                        got[rel] = f.read()
                    if got[rel][:2] == b'\x1f\x8b':  # Blood packs in its own way
                        got[rel] = gzip.decompress(got[rel])
        hidden = [d, bin_dir, RELEASE] + list(more.values()) + ([formats + bin_dir] if formats else [])
        return {k: clean(v, *hidden) for k, v in got.items()}


def ended_by_signal(got):
    return got['status'] == b'timeout' or int(got['status']) < 0 or int(got['status']) > 128  # as tools/limited says it


# LuaJIT's own libraries and the others that need no TeX: `-k std-NAME`
STANDARD = 'string table math bit bit32 os debug unicode.utf8 unicode.ascii unicode.grapheme unicode.latin1 lpeg md5 sha2 lfs kpse coroutine lua zlib'
# these give the time or a new name, change the system or the state that the calls are made in, or wait
SKIP |= set("""string.dump os.exit os.exec os.spawn os.execute os.clock os.time os.tmpname os.getenv os.sleep os.gettimeofday os.times os.tmpdir os.kpsepopen os.socketgettime
    os.socketsleep os.remove os.rename os.setenv os.uname os.selfdir math.random math.randomseed lfs.chdir lfs.dir lfs.mkdir lfs.rmdir lfs.lock lfs.lock_dir lfs.touch lfs.link kpse.new
    kpse.set_program_name zlib.version debug.debug debug.sethook debug.setmetatable debug.getregistry debug.traceback debug.setlocal debug.setupvalue debug.upvaluejoin debug.setfenv
    debug.upvalueid coroutine.wrap coroutine.running table.move""".split())


def library_functions(libs=LIBS):
    text = 'for _, l in ipairs{%s} do local k = {} local t = _G for w in l:gmatch("[^.]+") do t = t[w] end for n in pairs(t) do k[#k+1] = tostring(n) end table.sort(k) for _, n in ipairs(k) do print(l .. "." .. n) end end' % ','.join('"%s"' % l for l in libs)
    got = run(RELEASE, 'luatex', {'l.lua': text, 'l.tex': INI + '\\directlua{dofile("l.lua")}\\end\n'}, ['-ini', '-interaction=batchmode', 'l.tex'])
    names = [n for n in got['terminal'].decode().split('\n') if re.fullmatch(r'(%s)\.\w+' % '|'.join(libs).replace('.', r'\.'), n)]
    return [n for n in names if n not in SKIP]


def library_case(name, calls, nodes):
    """The files for a function, without the calls that end the release by a signal, and how many those are."""
    left_out = []
    while True:
        lua = CALLS.replace('NAME', '"%s"' % name, 1).replace('COUNT', str(calls), 1).replace('NODES', nodes, 1).replace('LEAST', LEAST if LUAJIT else '', 1).replace('SKIPPED', ','.join('[%d]=true' % i for i in left_out), 1)
        files = {'c.lua': lua, 'c.tex': INI + '\\def\\zork#1{x#1}\\scrollmode\\directlua{dofile("c.lua")}\\end\n'}
        args = ['-ini', '-interaction=nonstopmode', 'c.tex']
        got = run(RELEASE, 'luatex', files, args, seconds=5)
        text = got.get('calls.txt', b'').decode('latin-1')
        if not ended_by_signal(got) or text.endswith('end\n') or not text or len(left_out) > 60:
            return files, args, left_out, got
        number = text.split('\n')[-1].split(' ')[0]
        if not number:
            return files, args, left_out, got
        left_out.append(int(number))


def documents():
    for name, files, args, _ in tex.tex_ini_cases():
        yield 'dvi-' + name[8:], 'dviluatex', files, [a for a in args if not a.startswith('-output-comment')], 1


def full_documents():
    """tex.py's other documents: prompts and answers, e-TeX, SyncTeX, formats made and used, plain TeX."""
    for c in tex.full_cases():
        if c['prog'] == 'latex' or c['name'].startswith('tex-ini'):
            continue
        steps = c.get('two_step') or [(c['prog'], c['args'], c.get('stdin', b''))]
        args = [[a for a in s[1] if not a.startswith(('-output-comment', '-output-format=dvi'))] for s in steps]
        yield 'full-' + c['name'], c['files'], args, steps[0][2]


def random_documents(count):
    for seed in range(count):
        yield 'random-%d' % seed, {'x.tex': luatex_made.random_document(seed)}, [['-interaction=nonstopmode', 'x.tex']], b''


def books():
    for name, files, stdin in luatex_made.books():
        yield 'book-' + name, files, [['x.tex'] if stdin else ['-interaction=nonstopmode', 'x.tex']], stdin


def lines():
    """The documents of one line each: name, what comes before, the line, other files, arguments."""
    docs = os.path.join(HERE, 'luatex-docs')
    sets = [(f[:-4],) + tuple(open(os.path.join(docs, f)).read().split('%%\n')) for f in sorted(os.listdir(docs))]
    sets = [(name, pre, [l for l in body.split('\n') if l.strip()], {}) for name, pre, body in sets]
    sets += [('vf',) + luatex_made.virtual_fonts(), ('callback',) + luatex_made.callbacks()]
    for name, pre, all_lines, files in sets:
        for i, l in enumerate(all_lines):
            for args in SYNCTEX if name == 'synctex' else ([],):
                yield '-'.join([name, str(i + 1)] + args), dict(files, **{'x.tex': pre + '\\tracingonline=0 ' + l + '\n\\end\n'}), ['-interaction=nonstopmode'] + args + ['x.tex']


SYNCTEX = [], ['-synctex=1'], ['-synctex=-1'], ['-synctex=9', '-output-directory=.'], ['-synctex=1', '-jobname=ab']


SHELL = r"""
local out = io.open("results.txt", "w")
local function show(what, ...)
  out:write(what, ":")
  for i = 1, select("#", ...) do local v = select(i, ...) out:write(" ", io.type(v) or tostring(v)) end
  out:write("\n")
  out:flush() -- a child of the release writes what is in the buffers once more
end
show("escape", status.shell_escape)
show("free", pcall(os.execute))
for i, c in ipairs { "echo hi", "kpsewhich --version", "  kpsewhich plain.tex", 'kpsewhich "plain.tex"', "kpsewhich 'plain.tex'", 'kpsewhich "plain.tex', 'kpsewhich "plain.tex"x',
    'kpsewhich --progname="tex" plain.tex', "kpsewhich a;echo b", "", " ", "\tkpsewhich\tplain.tex", "./kpsewhich plain.tex", "no-such-program", "kpsewhich\0x", "false" } do if i == PART then
  show("check " .. c, kpse.check_permission(c))
  show("execute " .. c, pcall(os.execute, c))
  local ok, f, m = pcall(io.popen, c)
  show("popen " .. c, ok, f, m)
  if ok and f then show("read", f:read("a")) show("close", f:close()) end
  show("spawn " .. c, pcall(os.spawn, c))
end end
for i, c in ipairs { {}, { "echo", "hi" }, { "kpsewhich", "plain.tex" }, { [0] = "kpsewhich", "x", "plain.tex" }, { [0] = "echo", "kpsewhich", "a" }, { "kpsewhich", 12 }, { "no-such-program" }, { "false" }, 12, true } do if i == PART then
  local name = type(c) == "table" and tostring(c[0]) .. table.concat(c, ",") or tostring(c)
  show("spawn table " .. name, pcall(os.spawn, c))
  show("with environment " .. name, pcall(os.spawn, c, { A = "b", PATH = os.getenv("PATH") }))
  show("exec with 2 " .. name, pcall(os.exec, c, 1))
end end
show("spawn", pcall(os.spawn))
show("exec", pcall(os.exec))
show("exec", pcall(os.exec, "no-such-program"))
show("popen mode", pcall(io.popen, "kpsewhich a", "x"))
show("popen mode", pcall(io.popen, "echo a", "x"))
show("popen mode", pcall(io.popen, "kpsewhich a", {}))
show("popen", pcall(io.popen))
show("popen", pcall(io.popen, {}))
show("popen", pcall(os.kpsepopen, "kpsewhich a", "w"))
show("check", pcall(kpse.check_permission))
show("socket", tostring(socket ~= nil), tostring(debug.sethook ~= nil))
out:close()
EXEC
"""


def shells():
    """What Lua may run with each setting for commands of the system."""
    cases = []
    for name, options in (('usual', []), ('off', ['--no-shell-escape']), ('free', ['--shell-escape']), ('restricted', ['--shell-restricted']), ('safer', ['--safer']), ('free-safer', ['--shell-escape', '--safer'])):
        for i in range(1, 17):
            last = {1: 'print(os.exec("kpsewhich --version"))', 2: 'print(os.exec { [0] = "echo", "kpsewhich", "a" })'}.get(i, '')
            cases.append(('shell-%s%d' % (name, i), {'a.lua': (SHELL.replace('read("a")', 'read("*a")') if LUAJIT else SHELL).replace('EXEC', last).replace('PART', str(i)), 'a.tex': '\\directlua{dofile("a.lua")}\\directlua{print(io.popen, os.execute)}\\end'}, [options + ['-interaction=nonstopmode', 'a.tex']], b''))
    return cases


def engines():
    """What the four engines say about themselves: options, `status`, the banner in the log and formats of another engine."""
    ask = "for _, k in ipairs { 'banner', 'luatex_engine', 'luatex_hashtype', 'luatex_hashchars', 'luatex_version' } do print(k, status[k]) end print(_VERSION, jit and jit.version, jit and jit.status(), utf8 ~= nil, bit32 ~= nil, bit ~= nil, ffi, pcall(require, 'ffi'), package.loaded.ffi, luaharfbuzz ~= nil)"
    files = {'a.lua': ask, 'a.tex': INI + '\\directlua{dofile("a.lua")}\\message{\\luatexbanner}\\end\n', 'f.tex': INI + '\\catcode`\\!=11 \\dump\n', 'g.tex': '\\message{!}\\end\n'}
    options = [['--version'], ['--credits'], ['--help'], ['--luahashchars'], ['--nonsense'], ['--luac', '-v'], ['--luahashchars', '--shell-escape']]
    if LUAJIT:
        options += [['--jiton'], ['--jithash=luajit20'], ['--jithash=lua51'], ['--jithash=other'], ['--jithash=a-name-of-more-than-15'], ['--jithash', 'luajit20', '--jiton', '--luahashchars'], ['--jit'], ['--ji']]
    for prog in 'luatex', 'luahbtex':
        for o in options:
            yield 'engine-%s-tex%s' % (prog, ''.join(o)), prog, files, [o + ['-ini', '-interaction=nonstopmode', 'a.tex']]
            yield 'engine-%s-lua%s' % (prog, ''.join(o)), prog, files, [o + ['--luaonly', 'a.lua']]
        for other in 'luatex', 'luahbtex':
            yield 'engine-%s-format-of-%s' % (prog, other), prog, files, [[other, '-ini', '-interaction=nonstopmode', 'f.tex'], ['-fmt=f', '-interaction=nonstopmode', 'g.tex']]


def make_formats(bin_dir, to):
    """The formats for DVI and PDF, made by the program itself, so that nothing but the program is tested."""
    os.makedirs(to)
    e = dict(os.environ, **ENV)
    for name in 'dviluatex', 'luatex':
        subprocess.run(command(bin_dir, name) + ['-ini', '-interaction=batchmode', name + '.ini'], cwd=to, env=e, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)


def unpacked(data):
    """A PDF file with its streams unpacked, to show where two differ."""
    def stream(m):
        try:
            return m[1] + zlib.decompress(m[2]) + b'\nendstream'
        except zlib.error:
            return m[0]
    return re.sub(rb'(stream\n)(.*?)\nendstream', stream, data, flags=re.S)


def compare(o, name, a, b):
    wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    if wrong:
        print('DIFFERS %s: %s' % (name, ', '.join(wrong)))
        for k in wrong:
            x, y = (r.get(k, b'(no file)') for r in (a, b))
            x, y = ((unpacked(s) if k.endswith('.pdf') else s).decode('latin-1').split('\n') for s in (x, y))
            lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=0, lineterm=''))
            print('\n'.join('    ' + s[:220] for s in (lines if o.v else lines[:o.lines])))
    return bool(wrong)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    ap.add_argument('-j', type=int, default=8)
    ap.add_argument('--calls', type=int, default=160, help='how many calls of each library function')
    ap.add_argument('--random', type=int, default=60, help='how many random documents')
    ap.add_argument('--pdf', action='store_true', help='run the documents with luatex and its format for PDF')
    ap.add_argument('--attr', action='store_true', help='run the documents with attributes set')
    ap.add_argument('--no-nodes', action='store_true', help='leave nodes out of the arguments')
    ap.add_argument('--lines', type=int, default=14, help='how many lines to show of a difference')
    engine_option(ap)
    o = ap.parse_args()
    use_engine(o.engine)
    new = os.path.join(BIN, o.bin)
    prog = 'luatex' if o.pdf else 'dviluatex'

    def library(name):
        files, args, left_out, a = library_case(name, o.calls, 'false' if o.no_nodes else 'true')
        if ended_by_signal(a):
            return 'lib-' + name, a, a, 1  # it broke down after the last call
        return 'lib-' + name, a, run(new, 'luatex', files, args, seconds=20), len(left_out)

    def document(case):
        name, _, files, args, times = case
        first = ('\\outputmode=1 ' if o.pdf else '') + ('\\tracingstats=1 \\attribute5=3 \\attribute8=-2 ' if o.attr else '')
        if first:
            args = args[:-1] + [first + '\\input ' + args[-1]]
        return name, run(RELEASE, prog, files, args, times), run(new, prog, files, args, times), 0
    def line(case):
        name, files, args = case
        a = run(RELEASE, prog, files, args, formats=os.path.join(top, 'release') + ':')
        if ended_by_signal(a):
            return name, a, a, 1
        return name, a, run(new, prog, files, args, formats=os.path.join(top, 'new') + ':'), 0
    def made(case):
        name, files, args, stdin = case
        a, b = (run(d, prog, files, args[0], formats=os.path.join(top, w) + ':', stdin=stdin, after=(args + [None])[1], limited=name.startswith(('pdfe-', 'image-'))) for d, w in ((RELEASE, 'release'), (new, 'new')))
        return (name, a, a, 1) if ended_by_signal(a) else (name, a, b, 0)
    def engine(case):
        name, prog, files, steps = case

        def one(d):
            if len(steps) == 1:
                return run(d, prog, files, steps[0])
            with tempfile.TemporaryDirectory() as w:
                for n, text in files.items():
                    with open(os.path.join(w, n), 'w') as f:
                        f.write(text)
                subprocess.run(command(d, steps[0][0]) + steps[0][1:], cwd=w, env=dict(os.environ, **ENV), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
                return run(d, prog, dict(files, **{'f.fmt': open(os.path.join(w, 'f.fmt'), 'rb').read()}), steps[1])
        return name, one(RELEASE), one(new), 0
    todo = [(library, n) for n in library_functions() if o.k in 'lib-' + n] if 'lib' in o.k or not o.k else []
    if o.k.startswith('std-'):
        todo += [(library, n) for n in library_functions(STANDARD.split()) if o.k[4:] in n]
    todo += [(engine, c) for c in engines() if o.k in c[0]]
    todo += [(document, c) for c in documents() if o.k in c[0]]
    todo += [(line, c) for c in lines() if o.k in c[0]]
    todo += [(made, c) for c in full_documents() if o.k in c[0]]
    todo += [(made, c) for c in books() if o.k in c[0]] if o.k in 'book-' or o.k.startswith('book-') else []
    todo += [(made, c) for c in shells() if o.k in c[0]]
    todo += [(made, c) for c in random_documents(o.random) if o.k in c[0]]
    todo += [(made, c) for c in luatex_images.cases() if o.k in c[0]] if o.k in 'image-' or o.k.startswith('image-') else []
    todo += [(made, c) for c in luatex_defined.cases(luatex_images.dvipdfmx.SAMPLES['image.jpeg']) if o.k in c[0]] if o.k in 'define-' or o.k.startswith('define-') else []
    todo += [(made, c) for c in luatex_boot.cases(luatex_images.dvipdfmx.SAMPLES['image.jpeg']) if o.k in c[0]]
    todo += [(made, c) for c in luatex_fonts.cases() if o.k in c[0]] if o.k in 'wide-' or o.k.startswith('wide-') else []
    todo += [(made, c) for c in luatex_pdfe.cases() if o.k in c[0]] if o.k in 'pdfe-' or o.k.startswith('pdfe-') else []
    bad = left_out = 0
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(o.j) as pool:
        if any(t[0] in (line, made) for t in todo):
            make_formats(RELEASE, os.path.join(top, 'release'))
            make_formats(new, os.path.join(top, 'new'))
        for name, a, b, n in pool.map(lambda t: t[0](t[1]), todo):
            left_out += n
            bad += compare(o, name, a, b)
            sys.stdout.flush()
    print('%d cases, %d differ; %d calls and documents left out that end the release by a signal' % (len(todo), bad, left_out))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
