local function g(s) local at=1
 local function text() local e=s:find('"',at+1,true) print(at,e) local r=s:sub(at+1,e-1) at=e+1 return r end
 local function v() local c=s:sub(at,at) if c=='"' then return text() end end return v() end
print(g('"ab"'))
