"""LaTeX's and luaotfload's Lua files for LuaJIT, which has no operators for whole numbers and no library utf8.

Today's LaTeX cannot make a format with luajittex, as its Lua files are written for Lua 5.3. `write(DIR)` puts copies there that
both programs can read: found first through LUAINPUTS, they let the documents of luatex_latex.py run.
"""
import glob, os, re

PLACES = 'latex/base latex/l3kernel luatex/luaotfload luatex/lua-uni-algos lualatex/luacolor lualatex/lualibs'.split()
# what is read first; the library is made there
FIRST = 'ltluatex.lua', 'expl3.lua'
TOKEN = re.compile(r'''--\[(=*)\[.*?\]\1\]|--[^\n]*|\s+|\[(=*)\[.*?\]\2\]|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+|[A-Za-z_]\w*|\.\.\.|\.\.|::|//|<<|>>|[<>=~]=|.''', re.S)
WORDS = {'//': 'math.floor', '<<': 'bit.lshift', '>>': 'bit.rshift', '&': 'bit.band', '~': 'bit.bxor', '|': 'bit.bor'}
# how strongly operators bind
LEVEL = {'or': 1, 'and': 2, '<': 3, '>': 3, '<=': 3, '>=': 3, '~=': 3, '==': 3, '|': 4, '~': 5, '&': 6, '<<': 7, '>>': 7, '..': 8, '+': 9, '-': 9, '*': 10, '/': 10, '//': 10, '%': 10, '^': 12}
ENDS = set(', ; = return local then do else elseif if while until for in end repeat function goto break ( [ {'.split())
OPEN, CLOSE = {'(': ')', '[': ']', '{': '}'}, {')': '(', ']': '[', '}': '{'}
# one line, so that messages keep the numbers of the lines
SHIM = ' '.join('''utf8 = utf8 or { char = string.utfcharacter, codepoint = string.utfvalue, len = string.utflength,
 codes = function(s) local f, i = string.utfvalues(s), 0 return function() local c = f() if c then i = i + 1 return i, c end end end }
math.tointeger = math.tointeger or function(x) if type(x) == "number" and x == math.floor(x) then return x end end
math.type = math.type or function(x) if type(x) == "number" then return x == math.floor(x) and "integer" or "float" end end
if not string.pack then
  local width = { b = 1, B = 1, h = 2, H = 2, l = 8, L = 8, j = 8, J = 8 }
  local function items(f) local big = false return function(g, at) while at <= #f do local o, n = f:match("^(%a)(%d*)", at)
    if o then return at + 1 + #n, o, n ~= "" and tonumber(n) or width[o] or (o == "i" or o == "I") and 4 or 8, big end
    big = f:sub(at, at) == ">" or big and f:sub(at, at) ~= "<" at = at + 1 end end, nil, 1 end
  local function put(x, n, big) local t = {} for i = 1, n do t[big and n + 1 - i or i] = string.char(x % 256) x = math.floor(x / 256) end return table.concat(t) end
  local function get(s, at, n, big) local x = 0 for i = 1, n do x = x * 256 + s:byte(big and at + i - 1 or at + n - i) end return x end
  function string.pack(f, ...) local out, k = {}, 0 for _, o, n, big in items(f) do k = k + 1 local v = select(k, ...)
    out[k] = o == "s" and put(#v, n, big) .. v or o == "z" and v .. "\\0" or put(v, n, big) end return table.concat(out) end
  function string.unpack(f, s, at) local out, k = {}, 0 at = at or 1 for _, o, n, big in items(f) do k = k + 1
    if o == "z" then local e = s:find("\\0", at, true) out[k] = s:sub(at, e - 1) at = e + 1 else local x = get(s, at, n, big) at = at + n
      if o == "s" then out[k] = s:sub(at, at + x - 1) at = at + x else if o:match("[bhilj]") and x >= 2 ^ (8 * n - 1) then x = x - 2 ^ (8 * n) end out[k] = x end end end
    out[k + 1] = at return unpack(out, 1, k + 1) end
end '''.split('\n'))


def blank(t):
    return t.isspace() or t.startswith('--')


def is_operand(t):
    return bool(re.match(r'''[\w"'.)\]}]''', t)) and t not in ENDS and t not in LEVEL and t != 'not'


def edge(ts, i, step, level):
    """How far the operand beside the operator at `i` goes: only over operators that bind more strongly than `level`."""
    last, j, depth = i, i + step, 0
    inner, outer = (OPEN, CLOSE) if step > 0 else (CLOSE, OPEN)
    seen = False
    while 0 <= j < len(ts):
        t = ts[j]
        if not blank(t):
            if depth == 0:
                if t in outer:
                    break
                if t in inner:
                    depth += 1
                elif t in LEVEL and seen or t in LEVEL and step < 0:
                    if LEVEL[t] <= level:
                        break
                    seen = False
                elif t in ENDS:
                    break
                elif step < 0 and seen and is_operand(t) and is_operand(ts[last]) and ts[last][0] not in '([{"\'' and t[-1] not in '.:' and ts[last][0] not in '.:':
                    break
                elif step > 0 and seen and re.match(r'[A-Za-z_]', t) and re.match(r'[\w)\]}"\']', ts[last][-1]):
                    break
                else:
                    seen = seen or is_operand(t)
            elif t in inner:
                depth += 1
            elif t in outer:
                depth -= 1
                seen = True
            last = j
        j += step
    return last


def older(text):
    """The same program without 5.3's operators."""
    ts = [m[0] for m in TOKEN.finditer(text)]
    # `~` before an operand and after none is bit.bnot
    for i in range(len(ts) - 1, -1, -1):
        if ts[i] == '~':
            before = next((t for t in reversed(ts[:i]) if not blank(t)), '(')
            if not is_operand(before):
                j = edge(ts, i, 1, 11)
                ts[i:j + 1] = ['bit.bnot(' + ''.join(ts[i + 1:j + 1]) + ')']
    for group in (('//',), ('<<', '>>'), ('&',), ('~',), ('|',)):
        i = 0
        while i < len(ts):
            if ts[i] in group:
                a, b = edge(ts, i, -1, LEVEL[ts[i]] - 1), edge(ts, i, 1, LEVEL[ts[i]])
                left, right = ''.join(ts[a:i]).strip(), ''.join(ts[i + 1:b + 1]).strip()
                new = '%s(%s%s%s)' % (WORDS[ts[i]], left, ' / ' if ts[i] == '//' else ', ', right)
                ts[a:b + 1] = [m[0] for m in TOKEN.finditer(new)]
                i = a
            i += 1
    return ''.join(ts)


def write(tree, to):
    os.makedirs(to, exist_ok=True)
    for f in sorted(f for p in PLACES for f in glob.glob(os.path.join(tree, 'tex', p, '*.lua'))):
        name = os.path.basename(f)
        with open(f, encoding='utf-8') as h:
            text = h.read()
        new = (SHIM if name in FIRST else '') + older(text)
        if new != text:
            with open(os.path.join(to, name), 'w', encoding='utf-8') as h:
                h.write(new)
