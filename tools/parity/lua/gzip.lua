local n=os.tmpname()
local function mk(f) local g=gzip.open(n,"wb") f(g) print("wclose",g:close()) local q=io.open(n,"rb") local s=q:read("*a") q:close() print(#s,md5.sumhexa(s)) return s end
local function rd(...) local g=gzip.open(n) for _,k in ipairs{...} do local r=g:read(k) print(k, r and #r) end print("rclose",g:close()) end
mk(function(g) g:write("one\ntwo") end) rd("*a") rd("*l") rd("*l","*l") rd("*l","*l","*l") rd(7) rd(8) rd(7,1)  rd("*a","*l")
local q=io.open(n,"wb") q:write("plain\n") q:close() rd("*a") rd("*l","*l")
mk(function(g) end) rd("*a")
mk(function(g) g:write("x") print(g:flush()) end) mk(function(g) print(g:flush()) end)  mk(function(g) g:write("x") print(g:flush()) g:write("y") end) rd("*a")
os.remove(n)
