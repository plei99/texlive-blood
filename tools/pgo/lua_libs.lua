-- training for the libraries: a small language with lpeg, captures, substitution, unicode strings
local lpeg = require "lpeg" local P, R, S, V, C, Ct, Cs, Cc, Cg, Cf, Cp, Cmt, Cb = lpeg.P, lpeg.R, lpeg.S, lpeg.V, lpeg.C, lpeg.Ct, lpeg.Cs, lpeg.Cc, lpeg.Cg, lpeg.Cf, lpeg.Cp, lpeg.Cmt, lpeg.Cb
local space = S " \t\n" ^ 0
local function tok(p) return p * space end
local name = tok(C(R("az", "AZ") * (R("az", "AZ", "09") + "_") ^ 0))
local number = tok(R "09" ^ 1 * (P "." * R "09" ^ 1) ^ -1 / tonumber)
local str = tok('"' * C((P "\\" * 1 + (1 - S '"\\')) ^ 0) * '"')
local json = P { space * V "value" * -1, value = str + number + V "list" + V "map" + tok "true" * Cc(true) + name,
  list = tok "[" * Ct((V "value" * (tok "," * V "value") ^ 0) ^ -1) * tok "]",
  map = tok "{" * Cf(Ct "" * (Cg(str * tok ":" * V "value") * tok "," ^ -1) ^ 0, rawset) * tok "}" }
local parts = {} for i = 1, 300 do parts[i] = ('{"id": %d, "name": "item \\" %d", "tags": ["a%d", "bb", true], "size": %d.5}'):format(i, i, i % 7, i * 3) end
local text = "[" .. table.concat(parts, ",\n  ") .. "]"
local total = 0 for i = 1, 20 do local t = json:match(text) for _, v in ipairs(t) do total = total + v.id + v.size + #v.tags end end print(total)
local latex = Cs((P "\\" * R "az" ^ 1 / function(c) return "<" .. c:sub(2) .. ">" end + S "{}" / "" + P "%" * (1 - P "\n") ^ 0 / "" + 1) ^ 0)
local doc = ("Some \\emph{text here} with \\textbf{more} % comment\nand $x^2$ again; words words words.\n"):rep(150) local n = 0 for i = 1, 12 do n = n + #latex:match(doc) end print(n)
local find = P { "end" + 1 * V(1) } local w = Ct((C(R("az", "AZ") ^ 1) + 1) ^ 0) for i = 1, 8 do n = n + #w:match(doc) + (find:match(doc .. "end") or 0) end print(n)
local calc = P { "e", e = Cf(V "t" * Cg(C(tok(S "+-")) * V "t") ^ 0, function(a, o, b) return o:byte() == 43 and a + b or a - b end), t = Cf(V "f" * Cg(C(tok(S "*/")) * V "f") ^ 0, function(a, o, b) return o:byte() == 42 and a * b or a / b end), f = number + tok "(" * V "e" * tok ")" }
for i = 1, 400 do n = n + calc:match("1 + 2 * (3 - 4) * 5 / (6 + 7) - 8 + " .. i) end print(n)
local u = unicode.utf8 local g = ("grüße aus köln, ﬁ λόγος "):rep(60) for i = 1, 10 do n = n + #u.upper(g) + select(2, u.gsub(g, "%w+", "<%0>")) + u.len(g) + (u.find(g, "λό") or 0) for c in u.gmatch(g, "%a") do n = n + #c end end print(n)
for i = 1, 10 do local z = zlib.compress(text) n = n + #zlib.decompress(z) + #mime.b64(text) + #md5.sumhexa(text) end print(n)
