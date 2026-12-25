local function g(s) local at=1
 local function text() local e=s:find('"',at+1,true) print(at,e) local r=s:sub(at+1,e-1) at=e+1 return r end
 local function v() local c=s:sub(at,at) if c=='"' then return text() end end return v() end
print(g('"ab"'))

-- collectgarbage options, return values, finalizers and weak tables
local function gq(...) local t = {} for i = 1, select('#', ...) do t[i] = type(select(i, ...)) .. ':' .. tostring(select(i, ...)) end print(table.concat(t, '\t')) end
gq('collect', collectgarbage('collect'), collectgarbage())
gq('running', collectgarbage('isrunning'), collectgarbage('stop'), collectgarbage('isrunning'), collectgarbage('restart'), collectgarbage('isrunning'))
gq('pause', collectgarbage('setpause', -5), collectgarbage('setpause', 0), collectgarbage('setpause', 150), collectgarbage('setpause', 200))
gq('stepmul', collectgarbage('setstepmul', -5), collectgarbage('setstepmul', 0), collectgarbage('setstepmul', 10), collectgarbage('setstepmul', 300), collectgarbage('setstepmul', 200))
gq('invalid', pcall(collectgarbage, 'incremental'), pcall(collectgarbage, 'generational'), pcall(collectgarbage, 'nonsense'), pcall(collectgarbage, 'step', 'abc'))
collectgarbage('stop') collectgarbage('collect') gq('collect_stopped', collectgarbage('isrunning'))
collectgarbage('stop') local sr = collectgarbage('step', 0) gq('step_stopped', sr, collectgarbage('isrunning'))
collectgarbage('restart') collectgarbage('collect')
gq('steps', collectgarbage('step', -1), collectgarbage('step', 0), collectgarbage('step', 1000000))
collectgarbage('collect')
local c0 = collectgarbage('count')
local big = {} for i = 1, 20000 do big[i] = 'str_' .. i end
local c1 = collectgarbage('count')
big = nil collectgarbage('collect')
local c2 = collectgarbage('count')
gq('count', type(c0), select('#', collectgarbage('count')), c1 > c0 + 500, c2 < c1 - 500)
local fin = 0
local wk = setmetatable({}, {__mode = 'v'})
do
  local u
  if newproxy then u = newproxy(true); getmetatable(u).__gc = function() fin = fin + 1 end
  else u = setmetatable({}, {__gc = function() fin = fin + 1 end}) end
  wk.k = u
end
local r
for i = 1, 5000 do
  r = collectgarbage('step', 50)
  if type(r) ~= 'boolean' then gq('bad_step', type(r), r); break end
  if r and fin > 0 then break end
end
gq('step_fin', r, fin, wk.k == nil)
local tfin = 0
do local t = setmetatable({}, {__gc = function() tfin = tfin + 1 end}) end
collectgarbage('collect')
gq('tbl_gc', tfin)
