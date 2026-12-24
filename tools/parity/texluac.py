"""texluac: its options, its listings and the bytecode it writes; also programs that the release's texluac made."""
import os
import texlua
from texlua import mask

A = '''#!/usr/bin/env texlua
local a <const>, b = 1, 2
'''
B = '''local x, y = 1, "two\\n\\0\\200"
local t = {1, 2.5, x = {y = nil, true}, [3] = 1e100}
local function f(a, ...) local n = select("#", ...) if a then return n, ... elseif not n then goto out end while x < 3 do x = x + 1 if x == 2 then break end end ::out:: return f(a) end
for i = 1, 3 do t[i] = function() i = i + x return i end end
for k, v in pairs(t) do t.x.y = k .. y .. tostring(v) end
function t.x:m(z) self.z = z // 2 ~ 5 & x | ~z >> 1 return #self ^ -z % 3 end
repeat local q = x x = q - 1 until q <= 0
print(f(1, 2), t.x:m(4), y == "two", x >= 3 and not y or nil)
'''


def cases():
    files = {'a.lua': A, 'b.lua': B, 'c.lua': 'return ...\n', 'bad.lua': 'x = = 1\n', 'empty.lua': ''}
    for i, args in enumerate([['b.lua'], ['-o', 'out', 'b.lua'], ['-s', '-o', 'out', 'b.lua'], ['-l', 'b.lua'], ['-l', '-l', 'b.lua'], ['-l', '-l', '-l', '-p', 'b.lua'], ['-p', 'b.lua'], ['-p', 'bad.lua'], ['a.lua'],
                              ['-v'], ['-v', '-l', 'c.lua'], ['-o', 'out', 'b.lua', 'c.lua'], ['-l', '-l', 'b.lua', 'c.lua'], ['-s', '-l', '-l', 'b.lua', 'empty.lua'], [], ['-x'], ['-o'], ['-o', '-'], ['-o', '-', 'c.lua'], ['-o', 'no/dir', 'c.lua'],
                              ['nothing.lua'], ['--', 'c.lua'], ['-l', '--', 'c.lua'], ['-', 'c.lua'], ['-'], ['empty.lua'], ['-ll', 'c.lua'], ['-l', '-s', 'b.lua'], ['--help'], ['--version'], ['-p', '-']]):
        yield 'option-%d' % (i + 1), files, args, {}
    for i, text in enumerate(texlua.ERRORS['syntax'] + texlua.ERRORS['running']):
        yield 'text-%d' % (i + 1), {'a.lua': text}, ['-l', '-l', 'a.lua'], {}
        yield 'code-%d' % (i + 1), {'a.lua': text}, ['-s', '-o', 'out', 'a.lua'], {}
    for f in sorted(os.listdir(texlua.TESTS)):
        with open(os.path.join(texlua.TESTS, f), 'rb') as h:
            yield 'test-' + f[:-4], {f: h.read()}, ['-l', '-l', '-o', 'out', f], {}
