-- Hooks for lines and instructions; those for calls see only Lua functions in ours.
local function count(n,ev,f) local c=0 debug.sethook(function(e,l) c=c+1 end,ev,n) f() debug.sethook() return c end
local function loop() for i=1,10000 do local y=i*2 end end
local function calls() local t={} for i=1,500 do t[i]=tostring(i)..(i%3) end table.sort(t) end
local function lines()
  local a=1
  for i=1,50 do
    a=a+i if a>5 then
      a=a-1
    end
  end
end
for _,n in ipairs{1,2,3,7,10,99,100,1000} do print(n,count(n,"",loop),count(n,"",calls),count(n,"",lines),count(n,"l",lines)) end
local t={} debug.sethook(function(e,l) t[#t+1]=e:sub(1,1)..(l or "") end,"l",5) lines() debug.sethook() print(table.concat(t," "))
local t={} debug.sethook(function(e,l) t[#t+1]=e:sub(1,1)..(l or "") if #t==10 then debug.sethook(function(e,l) t[#t+1]="x"..e:sub(1,1)..(l or "") end,"l",3) end end,"l",4) lines() debug.sethook() print(table.concat(t," "))
local co=coroutine.wrap(function() debug.sethook(function(e,l) t[#t+1]=e..tostring(l) end,"l",3) lines() coroutine.yield(1) lines() end) t={} co() lines() co() print(#t,table.concat(t," "))
print(pcall(function() debug.sethook(function() error("stop") end,"",50) while true do end end)) debug.sethook()
local function deep(n) if n>0 then
  deep(n-1) end
  return n
end
t={} debug.sethook(function(e,l) t[#t+1]=l or "" end,"l",0) deep(3) local x=setmetatable({},{__index=function(_,k)
  return k end}) local y=x.a
y=pcall(function()
  error("x") end) y=select(2,pcall(error,"z"))
for k in pairs{1,2} do y=k end
goto out
::out:: while y<5 do y=y+1 end debug.sethook() print(table.concat(t," "))
t={} debug.sethook(function(e,l) t[#t+1]=e..(l or "") end,"l",7) table.sort({3,1,2},function(a,b)
  return a<b end); ("abc"):gsub(".",function(c)
  return c end) debug.sethook() print(table.concat(t," "))
local c1=coroutine.create(function() for i=1,3 do
  coroutine.yield(i) end end)
t={} debug.sethook(c1,function(e,l) t[#t+1]=e..(l or "") end,"l",4) for i=1,4 do coroutine.resume(c1) end print(table.concat(t," "),debug.gethook(c1)~=nil,debug.gethook())
