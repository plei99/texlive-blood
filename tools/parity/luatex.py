#!/usr/bin/env python3
"""luatex and luahbtex against the release: DVI, PDF, log, terminal, exit code and every other file.

`python3 tools/parity/luatex.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--calls N]`
Every line of `luatex-docs/NAME.tex` after its line `%%` is a document of its own (cases `NAME-...`), with a format that each program made itself;
`luatex_made.py` makes more of these: `vf-...` with virtual fonts and `callback-...`.
Every function of the Lua libraries gets good and bad arguments (cases `lib-...`), one process for each function.
A call that ends the release by a signal is left out and counted; Blood does not copy crashes.
Addresses of Lua objects are hidden, and the size of memory in a format's log.
"""
import argparse, difflib, gzip, os, re, resource, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BIN = os.path.join(ROOT, 'texlive-release/bin')
RELEASE = os.path.join(BIN, 'universal-darwin')
ENV = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'LC_ALL': 'C', 'max_print_line': '2000', 'VARTEXFONTS': './made'}
sys.path.insert(0, HERE)
import luatex_made, tex

INI = tex.INI_PRE + '\\directlua{tex.enableprimitives("",tex.extraprimitives())}\n'
LIBS = 'tex token texio status callback lang'.split()
# these end the job, wait for the terminal, or belong to parts tested elsewhere
SKIP = {'tex.finish', 'tex.runtoks'}

CALLS = r'''
local name, count, skip = NAME, COUNT, {SKIPPED}
local lib, fn = name:match("([^.]+)%.(.+)")
local f = _G[lib][fn]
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
local function show(v, depth)
  local t = type(v)
  if t == "table" and depth < 3 then
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    for i, k in ipairs(keys) do keys[i] = tostring(k) .. "=" .. show(v[k], depth + 1) end
    return "{" .. table.concat(keys, ",") .. "}"
  end
  if t == "string" then return string.format("%q", v) end
  if t == "userdata" and token.is_token(v) then return "token " .. tostring(v.cmdname) .. " " .. tostring(v.csname) .. " " .. tostring(v.index) end
  return (math.type(v) or t) .. ":" .. tostring(v)
end
local function call(i, ...)
  out:write(i, " ") out:flush()
  if skip[i] then out:write("left out\n") return end
  local n = select("#", ...)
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
  for k = 1, n do a[k] = pool[rnd(#pool)]() end
  call(i, table.unpack(a, 1, n))
end
out:write("end\n") out:close()
'''


def clean(data, *hidden):
    for h in hidden:
        data = data.replace(h.encode(), b'WORK')
    data = re.sub(rb'0x[0-9a-f]{6,}', b'0xADDRESS', data)
    # two names of one function: the release takes the one that its table with a random order has first
    data = re.sub(rb"to 'tex\.is(mu)?(skip|glue)'", rb"to 'tex.is\1skip'", data)
    # the size of Lua's heap, and numbers that the release takes from its own machine code
    data = re.sub(rb'(luastate_bytes|dvi_gone|dvi_ptr)=integer:-?\d+', rb'\1=N', data)
    # characters and commands that don't exist get names and category codes from beyond the tables
    data = re.sub(rb'token \w+ nil (nil|0)', b'token of no kind', data)
    data = re.sub(rb'\nwarning  \(token lib\): not a good token, catcode 9 can not be returned, so 12 will be used\n', b'', data)
    # argument 0 is whatever lies on the stack
    return re.sub(rb"(argument #0 to [^(]*\([^()]*got )[^)]*", rb"\1?", data)


def limit():
    """A program that runs away must not fill the disk."""
    resource.setrlimit(resource.RLIMIT_FSIZE, (100 << 20, 100 << 20))


def run(bin_dir, prog, files, args, times=1, formats=None, stdin=b'', after=None):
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
        e.update(ENV, PATH=RELEASE + ':/usr/bin:/bin')
        if formats:
            e['TEXFORMATS'] = formats + '$SELFAUTOLOC'
        got = {'terminal': b''}
        for args in [args] * times + ([after] if after else []):
            try:
                r = subprocess.run([os.path.join(bin_dir, prog)] + args, cwd=d, env=e, input=stdin, capture_output=True, timeout=60, preexec_fn=limit)
                got['terminal'] += r.stdout + b'\n-- status %d --\n' % r.returncode + r.stderr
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
        hidden = [d, bin_dir, RELEASE] + ([formats + bin_dir] if formats else [])
        return {k: clean(v, *hidden) for k, v in got.items()}


def ended_by_signal(got):
    return got['status'] == b'timeout' or int(got['status']) < 0


def library_functions():
    text = 'for _, l in ipairs{%s} do local k = {} for n in pairs(_G[l]) do k[#k+1] = tostring(n) end table.sort(k) for _, n in ipairs(k) do print(l .. "." .. n) end end' % ','.join('"%s"' % l for l in LIBS)
    got = run(RELEASE, 'luatex', {'l.lua': text, 'l.tex': INI + '\\directlua{dofile("l.lua")}\\end\n'}, ['-ini', '-interaction=batchmode', 'l.tex'])
    names = [n for n in got['terminal'].decode().split('\n') if re.fullmatch(r'(%s)\.\w+' % '|'.join(LIBS), n)]
    return [n for n in names if n not in SKIP]


def library_case(name, calls, nodes):
    """The files for a function, without the calls that end the release by a signal, and how many those are."""
    left_out = []
    while True:
        lua = CALLS.replace('NAME', '"%s"' % name, 1).replace('COUNT', str(calls), 1).replace('NODES', nodes, 1).replace('SKIPPED', ','.join('[%d]=true' % i for i in left_out), 1)
        files = {'c.lua': lua, 'c.tex': INI + '\\def\\zork#1{x#1}\\scrollmode\\directlua{dofile("c.lua")}\\end\n'}
        args = ['-ini', '-interaction=nonstopmode', 'c.tex']
        got = run(RELEASE, 'luatex', files, args)
        text = got.get('calls.txt', b'').decode('latin-1')
        if not ended_by_signal(got) or text.endswith('end\n') or not text or len(left_out) > 60:
            return files, args, left_out, got
        left_out.append(int(text.split('\n')[-1].split(' ')[0]))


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


def make_formats(bin_dir, to):
    """The format for DVI, made by the program itself, so that nothing but the program is tested."""
    os.makedirs(to)
    e = dict(os.environ, **ENV)
    subprocess.run([os.path.join(bin_dir, 'dviluatex'), '-ini', '-interaction=batchmode', 'dviluatex.ini'], cwd=to, env=e, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)


def compare(o, name, a, b):
    wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    if wrong:
        print('DIFFERS %s: %s' % (name, ', '.join(wrong)))
        for k in wrong:
            x, y = (r.get(k, b'(no file)').decode('latin-1').split('\n') for r in (a, b))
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
    ap.add_argument('--no-nodes', action='store_true', help='leave nodes out of the arguments')
    ap.add_argument('--lines', type=int, default=14, help='how many lines to show of a difference')
    o = ap.parse_args()
    new = os.path.join(BIN, o.bin)

    def library(name):
        files, args, left_out, a = library_case(name, o.calls, 'false' if o.no_nodes else 'true')
        if ended_by_signal(a):
            return 'lib-' + name, a, a, 1  # it broke down after the last call
        return 'lib-' + name, a, run(new, 'luatex', files, args), len(left_out)

    def document(case):
        name, prog, files, args, times = case
        return name, run(RELEASE, prog, files, args, times), run(new, prog, files, args, times), 0
    def line(case):
        name, files, args = case
        a = run(RELEASE, 'dviluatex', files, args, formats=os.path.join(top, 'release') + ':')
        if ended_by_signal(a):
            return name, a, a, 1
        return name, a, run(new, 'dviluatex', files, args, formats=os.path.join(top, 'new') + ':'), 0
    def made(case):
        name, files, args, stdin = case
        a, b = (run(d, 'dviluatex', files, args[0], formats=os.path.join(top, w) + ':', stdin=stdin, after=(args + [None])[1]) for d, w in ((RELEASE, 'release'), (new, 'new')))
        return (name, a, a, 1) if ended_by_signal(a) else (name, a, b, 0)
    todo = [(library, n) for n in library_functions() if o.k in 'lib-' + n] if 'lib' in o.k or not o.k else []
    todo += [(document, c) for c in documents() if o.k in c[0]]
    todo += [(line, c) for c in lines() if o.k in c[0]]
    todo += [(made, c) for c in full_documents() if o.k in c[0]]
    todo += [(made, c) for c in books() if o.k in c[0]] if o.k in 'book-' or o.k.startswith('book-') else []
    todo += [(made, c) for c in random_documents(o.random) if o.k in c[0]]
    bad = left_out = 0
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(o.j) as pool:
        if any(t[0] in (line, made) for t in todo):
            make_formats(RELEASE, os.path.join(top, 'release'))
            make_formats(new, os.path.join(top, 'new'))
        for name, a, b, n in pool.map(lambda t: t[0](t[1]), todo):
            left_out += n
            bad += compare(o, name, a, b)
    print('%d cases, %d differ; %d calls and documents left out that end the release by a signal' % (len(todo), bad, left_out))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
