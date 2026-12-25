package.preload.pp=function(...) print("loading",...) return {v=1} end print(require"pp".v,require"pp"==require"pp")
package.preload.qq=function(...) print(select('#',...),...) end print(require"qq",require"qq") package.preload.rr=function() package.loaded.rr=5 end print(require"rr")
print(pcall(require,"no.mod")) print(pcall(require)) print(pcall(require,{}))
local f=io.open("mm_test.lua","w") f:write("local a,b=... print(a,b) return {name=a}") f:close() print(require"mm_test".name) print(package.searchpath("mm_test",package.path),package.searchpath("no.x","./?.a;./?.b"),package.searchpath("a-b","./?","-","+")) 
f=io.open("mm_test2.lua","w") f:write("x x") f:close() print(pcall(require,"mm_test2")) f=io.open("mm_test3.lua","w") f:write("error('in mod')") f:close() print(pcall(require,"mm_test3"))
f=io.open("mm_test4.lua","w") f:write("module('a.b.c',package.seeall) function foo() return _NAME,_PACKAGE end print(_M==a and 1 or 2)") f:close() print(require"mm_test4") print(a.b.c.foo()) print(package.loaded["a.b.c"]==a.b.c)
for i=1,4 do os.remove("mm_test"..(i>1 and i or "")..".lua") end
print(pcall(module,"string.format.x")) print(pcall(function() module("zz") end)) package.path=5 print(pcall(require,"nn")) package.path=nil print(pcall(require,"nn")) package.searchers=nil print(pcall(require,"nn"))
print(pcall(package.seeall,1)) print(getmetatable(package.seeall and setmetatable({},{})) ~= nil)
