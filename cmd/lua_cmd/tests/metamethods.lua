local function map(t,f) local r={} for i=1,#t do r[i]=f(t[i]) end return r end
local function filter(t,f) local r={} for _,v in ipairs(t) do if f(v) then r[#r+1]=v end end return r end
local nums={} for i=1,5 do nums[i]=i end
print(filter,map)
for r=1,3 do local t=filter(map(nums,function(x) return x*x+r end),function(x) return x%2==0 end) print(#t,filter) end
