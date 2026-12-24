-- a small document tool: records, text, tables
local words={} for w in ("the quick brown fox jumps over a lazy dog while seven wizards box quietly near old harbours"):gmatch("%a+") do words[#words+1]=w end
local seed=12345 local function rnd(n) seed=(seed*1103515245+12345)%2147483648 return seed//65536%n+1 end
local function quote(s) return '"'..s:gsub('[%c"\\]',function(c) return string.format("\\u%04x",c:byte()) end)..'"' end
local function encode(v,out)
  local t=type(v)
  if t=="table" then
    if #v>0 then out[#out+1]="[" for i,x in ipairs(v) do if i>1 then out[#out+1]="," end encode(x,out) end out[#out+1]="]"
    else out[#out+1]="{" local keys={} for k in pairs(v) do keys[#keys+1]=k end table.sort(keys)
      for i=1,#keys do if i>1 then out[#out+1]="," end out[#out+1]=quote(keys[i])..":" encode(v[keys[i]],out) end out[#out+1]="}" end
  elseif t=="string" then out[#out+1]=quote(v) elseif t=="nil" then out[#out+1]="null" else out[#out+1]=tostring(v) end
end
local function decode(s)
  local at=1
  local value
  local function skip() at=s:find("%S",at) or #s+1 end
  local function text() local e=s:find('"',at+1,true) local r=s:sub(at+1,e-1) at=e+1 return r end
  function value()
    skip() local c=s:sub(at,at)
    if c=="[" then at=at+1 local r={} while true do r[#r+1]=value() skip() local d=s:byte(at) at=at+1 if d==93 then return r end end
    elseif c=="{" then at=at+1 local r={} while true do skip() local k=text() skip() at=at+1 r[k]=value() skip() local d=s:byte(at) at=at+1 if d==125 then return r end end
    elseif c=='"' then return text()
    else local a,b=s:find("^[%w%.%-+]+",at) at=b+1 local w=s:sub(a,b) if w=="true" then return true elseif w=="false" then return false end return tonumber(w) end
  end
  return value()
end
local all={}
for i=1,400 do all[i]={id=i,name=words[rnd(#words)].." "..words[rnd(#words)],tags={words[rnd(#words)],words[rnd(#words)]},size=i/8,ok=i%3==0} end
local n=0
for r=1,12 do local out={} encode(all,out) local s=table.concat(out) n=n+#s all=decode(s) end
print(n,all[7].name)
-- counting words, wrapping lines
local text={} for i=1,20000 do text[i]=words[rnd(#words)] end
local body=table.concat(text," ")
local count={} for w in body:gmatch("%w+") do count[w]=(count[w] or 0)+1 end
local list={} for w,c in pairs(count) do list[#list+1]={w=w,c=c} end table.sort(list,function(a,b) if a.c~=b.c then return a.c>b.c end return a.w<b.w end)
for i=1,3 do print(string.format("%-10s %5d %5.1f%%",list[i].w,list[i].c,list[i].c/200)) end
local lines,line={},"" for w in body:gmatch("%S+") do if #line+#w>70 then lines[#lines+1]=line line=w else line=line.." "..w end end print(#lines)
local up=0 for _,l in ipairs(lines) do local r=l:gsub("(%a)(%a*)",function(a,b) return a:upper()..b end) up=up+#r if l:lower():match("fox%s+(%a+)") then up=up+1 end end print(up)
