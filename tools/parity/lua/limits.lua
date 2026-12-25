-- depth limits and error text
io.stdout:setvbuf"no"
local function try(name,f,...) local r=table.pack(pcall(f,...)) for i=1,r.n do r[i]=tostring(r[i]):sub(1,160) end print(name,table.concat(r,"|",1,r.n)) end
local function rec(n) return 1+rec(n+1) end
try("lua recursion",rec,1)
local function depth(f) local lo,hi=1,2000 while lo<hi do local m=(lo+hi+1)//2 if f(m) then lo=m else hi=m-1 end end return lo end
local function nest(a,x,b) return function(n) return (load("return "..a:rep(n)..x..b:rep(n))) end end
print("parens",depth(nest("(","1",")")))
print("tables",depth(nest("{","1","}")))
print("funcs",depth(nest("function() return ","1"," end")))
print("unary",depth(nest("-","1","")))
print("not",depth(nest("not ","1","")))
print("concat",depth(function(n) return (load("return "..("a.."):rep(n).."a")) end))
print("pow",depth(function(n) return (load("return "..("a^"):rep(n).."a")) end))
print("index",depth(function(n) return (load("return "..("a["):rep(n).."1"..("]"):rep(n))) end))
print("do",depth(function(n) return (load(("do "):rep(n)..("end "):rep(n))) end))
print("while",depth(function(n) return (load(("while a do "):rep(n)..("end "):rep(n))) end))
print("elseif",depth(function(n) return (load("if a then "..("elseif a then "):rep(n).."end ")) end))
print("else if",depth(function(n) return (load(("if a then else "):rep(n)..("end "):rep(n))) end))
print("calls",depth(function(n) return (load(("f("):rep(n)..(")"):rep(n))) end))
print("locals",depth(function(n) return (load(("local a "):rep(n))) end))
print("assign",depth(function(n) return (load(("a,"):rep(n).."a=1")) end))
for _,s in ipairs{("("):rep(300).."1",("local a "):rep(201),"return "..("a.."):rep(300).."a",("a,"):rep(300).."a=1",
 "local a;return function() return "..("a+"):rep(3).."a end"} do print((select(2,load(s,"=x")))) end
local t={} for i=1,256 do t[i]="local a"..i end
print((select(2,load(table.concat(t," "),"=x"))))
t={} for i=1,300 do t[i]="v"..i end
print((select(2,load("local function f() local "..table.concat(t,",",1,150).." local function g() local "..table.concat(t,",",151,290).." return function() return "..table.concat(t,"+",1,290).." end end end","=x"))))
print((select(2,load("return function("..table.concat(t,",").. ") end","=x"))))
print((select(2,load("f("..table.concat(t,",",1,260)..")","=x"))))
-- C depth
local function pc(n) return pcall(function() if n==0 then return "bottom" end return pc(n-1) end) end
try("pcall nest", function() local n=0 local function f() n=n+1 local ok,e=pcall(f) if not ok and not seen then seen=e end end f() return n>100,seen end)
local mt={} mt.__index=function(t,k) return setmetatable({},mt)[k] end
try("index fn",function() return setmetatable({},mt).x end)
local loop={} setmetatable(loop,{__index=loop}) 
local a,b={}, {} setmetatable(a,{__index=b}) setmetatable(b,{__index=a})
try("index loop",function() return a.x end)
setmetatable(a,{__newindex=b}) setmetatable(b,{__newindex=a})
try("newindex loop",function() a.x=1 end)
local cm=setmetatable({},{__concat=function(x,y) return x..y end})
try("concat rec",function() return cm.."x" end)
local gs gs=function(s) return (s:gsub(".",gs)) end
try("gsub rec",gs,"abc")
local ts=setmetatable({},{__tostring=function(x) return tostring(x) end})
try("tostring rec",tostring,ts)
local sr sr=function(a,b) table.sort({3,2,1},sr) return a<b end
try("sort rec",sr,1,2)
local co co=function() return coroutine.wrap(co)() end
try("wrap rec",co)
try("msgh",function() return xpcall(error,function(m) error(m) end,"x") end)
try("msgh2",function() return xpcall(rec,function(m) return #m end,1) end)
try("msgh3",function() return xpcall(rec,function(m) local function r(n) return 1+r(n) end r(1) end,1) end)
try("unpack",table.unpack,{},1,1e7)
try("unpack2",table.unpack,{},1,1e6)
try("many args",function() return select('#',table.unpack({},1,200000)) end)
try("rep",string.rep,"x",1<<40)
try("rep2",string.rep,"x",-1)
try("concat many",function() local t={} for i=1,100000 do t[i]=i end return #table.concat(t) end)
try("byte",function() return select("#",string.byte(("x"):rep(100000),1,-1)) end)
try("char",function() return #string.char(table.unpack(setmetatable({},{__index=function() return 65 end}),1,100000)) end)
print(coroutine.wrap(function() return pcall(rec,1) end)())
print(select(2,load(("x"):rep(100).."=","="..("n"):rep(100))),select(2,load("x=","@"..("n"):rep(100))),select(2,load("x=\ny y",("n"):rep(100))),select(2,load("x=\ny y")))
-- the release itself doesn't get equally far every time
local function near(n) return math.floor(tonumber(tostring(n):match('^%d+'))/1000+0.5) end
local function count(f) local n=0 local first pcall(function() f(function() n=n+1 end,function(e) first=first or n..":"..tostring(e) end) end) return first or n end
print("pcall",count(function(up,err) local function f() up() local ok,e=pcall(f) if not ok then err(e) end end f() end))
print("index",count(function(up,err) local m={} m.__index=function(t,k) up() return setmetatable({},m)[k] end return setmetatable({},m).x end))
print("gsub",count(function(up,err) local function g() up() return (("a"):gsub("a",g)) end g() end))
print("wrap",count(function(up,err) local function g() up() return coroutine.wrap(g)() end g() end))
print("resume",count(function(up,err) local function g() up() local ok,e=coroutine.resume(coroutine.create(g)) if not ok then err(e) end end g() end))
print("sort",count(function(up,err) local function g(a,b) up() table.sort({2,1},g) return a<b end g(1,2) end))
print("load",count(function(up,err) local function g() up() return load(g) end g() end))
print("rec",near(count(function(up,err) local function g() up() return 1+g() end g() end)))
print("rec5",near(count(function(up,err) local function g(a,b,c,d,e) up() return 1+g(a,b,c,d,e) end g() end)))
print("vararg",count(function(up,err) local function g(...) up() return 1+g(1,2,...) end g() end))
print("tail",count(function(up,err) local n=0 local function g() n=n+1 if n<1e5 then return g() end up() end g() end))
local n=0 print(coroutine.wrap(function() local function nest(k) return load("return "..("("):rep(k).."1"..(")"):rep(k)) end while nest(n+1) do n=n+1 end return n end)())
