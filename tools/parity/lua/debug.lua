local function show(t) if not t then print(t) return end local k={} for n in pairs(t) do k[#k+1]=n end table.sort(k) local r={} for _,n in ipairs(k) do local v=t[n] if type(v)=="table" then local l={} for x in pairs(v) do l[#l+1]=x end table.sort(l) v=table.concat(l,",") elseif type(v)=="function" then v="fn" end r[#r+1]=n.."="..tostring(v) end print(table.concat(r," ")) end
local up1,up2=1,2
local function f(a,b,...) local c=up1+up2 show(debug.getinfo(1)) show(debug.getinfo(1,"nSltufL")) show(debug.getinfo(2,"nl")) for i=-3,8 do print(i,debug.getlocal(1,i)) end print(debug.setlocal(1,1,"new"),a,debug.setlocal(1,-1,"va"),...,debug.setlocal(1,99,1)) return c end
f(1,2,3,4)
show(debug.getinfo(f,"nSltufL")) show(debug.getinfo(print)) show(debug.getinfo(50)) print(pcall(debug.getinfo)) print(pcall(debug.getinfo,-1)) print(pcall(debug.getinfo,"x"))
for i=1,4 do print(debug.getupvalue(f,i)) end print(debug.getupvalue(print,1),debug.getlocal(f,1),debug.getlocal(f,2),debug.getlocal(f,3))
print(debug.setupvalue(f,2,20),up1,up2,debug.setupvalue(f,99,1)) print(pcall(debug.setupvalue,f,1)) print(pcall(debug.upvalueid,f,99)) print(debug.upvalueid(f,1)==debug.upvalueid(f,1),debug.upvalueid(f,1)==debug.upvalueid(f,2))
local function g() return up1 end debug.upvaluejoin(g,1,f,2) print(g()) print(pcall(debug.upvaluejoin,print,1,f,1))
local s={} debug.sethook(function(e,l) s[#s+1]=e..":"..tostring(l) end,"l")
local x=1
for i=1,3 do x=x+i end
if x>3 then
 x=2 end
debug.sethook() print(table.concat(s," "),debug.gethook())
s={} debug.sethook(function(e,l) s[#s+1]=e..":"..tostring(l)..tostring(debug.getinfo(2,"l").currentline) end,"cr") local function h(n) if n>0 then return (h(n-1)) end return n end h(2) debug.sethook()
print(#s>4)
local n=0 debug.sethook(function(e) n=n+1 end,"",100) for i=1,10000 do local y=i*2 end print(debug.gethook()) debug.sethook() print(n>200 and n<600)
local co=coroutine.create(function(a) local z=5 coroutine.yield(a) error("oops") end)
coroutine.resume(co,7) show(debug.getinfo(co,1,"Sl")) show(debug.getinfo(co,0,"Sl")) print(debug.getlocal(co,1,1)) print(debug.getlocal(co,1,2)) print(debug.traceback(co)) print(debug.traceback(co,"msg")) print(debug.traceback(co,nil,1)) print(coroutine.resume(co)) print(debug.traceback(co))
print(debug.traceback("hi",1)) print(debug.traceback({})==nil) print(debug.traceback(nil)) print(debug.traceback(12,0))
print(debug.getmetatable("").__index==string, debug.setmetatable(5,{__index=function(a,b) return b end}),(5).foo) debug.setmetatable(5,nil) print(pcall(debug.setmetatable,5)) 
print(debug.getuservalue(io.stdout),debug.setuservalue(io.stdout,{1})==io.stdout,debug.getuservalue(io.stdout)[1],pcall(debug.setuservalue,1,2))
print(type(debug.getregistry()),debug.getregistry()._LOADED==package.loaded)
print(pcall(debug.getlocal,100,1)) print(pcall(debug.sethook,1)) print(pcall(debug.sethook,print,"l","x"))
function F() local function t() return debug.traceback("tb") end return t() end print((F()))
local t=setmetatable({},{__index=function(t,k) return debug.traceback(k) end}) print(t.foo) print(pcall(string.rep)) print(select(2,xpcall(function() local q=nil; q.x=1 end,debug.traceback)))
