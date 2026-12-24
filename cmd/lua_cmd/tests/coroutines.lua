collectgarbage("stop")
-- objects, closures, numbers, coroutines
local Queue={} Queue.__index=Queue
function Queue.new() return setmetatable({first=1,last=0,items={}},Queue) end
function Queue:push(x) self.last=self.last+1 self.items[self.last]=x return self end
function Queue:pop() local x=self.items[self.first] self.items[self.first]=nil self.first=self.first+1 return x end
function Queue:size() return self.last-self.first+1 end
-- shortest ways through a grid
local W,H=90,70 local grid={} for y=1,H do local row={} for x=1,W do row[x]=(x*7+y*13)%11<3 and 1 or 0 end grid[y]=row end grid[1][1]=0
local seen=0
for round=1,6 do
  local dist={} for y=1,H do dist[y]={} end dist[1][1]=0
  local q=Queue.new():push{1,1}
  while q:size()>0 do local p=q:pop() local x,y=p[1],p[2] local d=dist[y][x] seen=seen+1
    for dy=-1,1 do for dx=-1,1 do if (dx==0)~=(dy==0) then local nx,ny=x+dx,y+dy
      if nx>=1 and nx<=W and ny>=1 and ny<=H and grid[ny][nx]==0 and not dist[ny][nx] then dist[ny][nx]=d+1 q:push{nx,ny} end end end end
  end
end print(seen)
local Shape={} Shape.__index=Shape function Shape:area() return 0 end
local Box=setmetatable({},{__index=Shape}) Box.__index=Box function Box.new(w,h) return setmetatable({w=w,h=h},Box) end function Box:area() return self.w*self.h end
local Disc=setmetatable({},{__index=Shape}) Disc.__index=Disc function Disc.new(r) return setmetatable({r=r},Disc) end
local sum=0 for i=1,30000 do local s=i%2==0 and Box.new(i,2) or Disc.new(i) sum=sum+s:area() end print(sum)
local function map(t,f) local r={} for i=1,#t do r[i]=f(t[i]) end return r end
local function filter(t,f) local r={} for _,v in ipairs(t) do if f(v) then r[#r+1]=v end end return r end
local function counter() local c=0 return function(n) c=c+(n or 1) return c end end
local nums={} for i=1,500 do nums[i]=i*3%101 end local total=0
for r=1,40 do local c=counter() local t=filter(map(nums,function(x) return x*x+r end),function(x) return x%2==0 end) for _,v in ipairs(t) do total=total+c(v)%7 end end print(total)
-- numbers: a power method and an integral, with floats
local n=24 local m={} for i=1,n do m[i]={} for j=1,n do m[i][j]=1.0/(i+j-1) end end local v={} for i=1,n do v[i]=1.0 end
for it=1,60 do local w={} local best=0.0 for i=1,n do local s=0.0 local row=m[i] for j=1,n do s=s+row[j]*v[j] end w[i]=s if math.abs(s)>best then best=math.abs(s) end end for i=1,n do v[i]=w[i]/best end end
print(string.format("%.6f",v[2])) local a=0 for i=0,60000 do local x=i/60000 a=a+math.sqrt(1-x*x)*(i%2==0 and 2 or 4) end print(string.format("%.4f",a/60000/3*4))
local bits=0 for i=1,60000 do bits=(bits*31~i)&0xffffff if bits>>3&1==1 then bits=bits|0x10 end end print(bits)
-- trees and recursion
local function insert(t,k) if not t then return {key=k} end if k<t.key then t.l=insert(t.l,k) elseif k>t.key then t.r=insert(t.r,k) end return t end
local function depth(t) if not t then return 0 end local a,b=depth(t.l),depth(t.r) return 1+(a>b and a or b) end
local tree local k=17 for i=1,4000 do k=(k*211+7)%99991 tree=insert(tree,k) end print(depth(tree))
local function hanoi(n,a,b,c) if n==0 then return 0 end return hanoi(n-1,a,c,b)+1+hanoi(n-1,c,b,a) end print(hanoi(14,"a","b","c"))
local function primes(n) return coroutine.wrap(function() local s={} for i=2,n do if not s[i] then coroutine.yield(i) for j=i*i,n,i do s[j]=true end end end end) end
local c=0 for p in primes(40000) do c=c+p end print(c)
local perm={} for i=1,200 do perm[i]=(i*37)%211 end for r=1,30 do local t={table.unpack(perm)} table.sort(t) table.sort(t,function(a,b) return a>b end) table.insert(t,1,0) table.remove(t) total=total+t[2] end print(total)
local ok,e=pcall(function() local q; return q.x end) print(ok,e) for i=1,3000 do pcall(error,"x") end print(select("#",table.unpack({1,2,3},1,3)))
