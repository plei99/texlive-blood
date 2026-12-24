local n=os.tmpname()
local function mk(f) local g=gzip.open(n,"wb") f(g) print("wclose",g:close()) local q=io.open(n,"rb") local s=q:read("*a") q:close() print(#s,md5.sumhexa(s)) return s end
local function rd(...) local g=gzip.open(n) for _,k in ipairs{...} do local r=g:read(k) print(k, r and #r) end print("rclose",g:close()) end
local t={} for i=1,3000 do t[i]="some line number "..i.."\n" end local s=table.concat(t)
mk(function(g) for i=1,3000 do g:write(t[i]) end end)
mk(function(g) g:write(s) end)
mk(function(g) g:write(s:sub(1,8000)) g:write(s:sub(8001)) end)
mk(function(g) for i=1,3000 do g:write("some line number ",i,"\n") end end)
mk(function(g) for i=1,3000 do g:write(t[i]) end g:flush() end)
mk(function(g) for i=1,300 do g:write(t[i]) end g:flush() g:write("more") end)
mk(function(g) for i=1,300 do g:write(t[i]) end g:seek("cur",10) g:write("more") end) rd("*a")
print(#zlib.compress(s),md5.sumhexa(zlib.compress(s)))
os.remove(n)
