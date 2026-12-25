-- MetaPost as a library: figures drawn piece by piece and looked at, scripts, labels, paths.
kpse.set_program_name(arg[-2], "mpost")
local function find(name, mode, kind)
  if mode == "w" then return name end
  if kind == "pfb" then kind = "type1 fonts" elseif kind == "enc" then kind = "enc files" elseif type(kind) == "number" then kind = "mp" end
  return kpse.find_file(name, kind)
end
local function walk(v)
  if type(v) ~= "table" then return 1 end
  local n = 0
  for _, x in pairs(v) do n = n + walk(x) end
  return n
end
local seen, bytes = 0, 0
local function look(r)
  for _, f in ipairs(r.fig or {}) do
    seen = seen + walk(f:boundingbox())
    for _, o in ipairs(f:objects()) do
      for _, name in ipairs(mplib.fields(o)) do seen = seen + walk(o[name]) end
      mplib.pen_info(o)
    end
  end
end
-- without the graph, which needs labels made by TeX
local text = io.open("figures.mp"):read("a"):gsub("input graph;", ""):gsub("\nbeginfig%(20%).*", "\n")
for _, system in ipairs { "scaled", "double" } do
  local mp = mplib.new { find_file = find, math_mode = system, extensions = 1,
    run_script = function(s) return tostring(#s) end,
    make_text = function(s, mode) return mode == 1 and "" or "(\"" .. s:gsub("[^%w]", "") .. "\" infont \"cmr10\")" end }
  mp:execute("input plain;")
  local r = mp:execute(text)
  assert(r.status < 2, r.term)
  for _, f in ipairs(r.fig) do bytes = bytes + #f:postscript(0) end
  look(r)
  for i = 1, 150 do
    look(mp:execute("beginfig(" .. i .. "); draw fullcircle scaled " .. i .. " withpen pencircle scaled .5; draw btex $x_" .. i .. "$ etex; x" .. i .. " = runscript(\"abc\"); endfig;"))
    seen = seen + mp:get_numeric("x" .. i)
  end
  local knots = {}
  for i = 1, 60 do knots[i] = { x_coord = 40 * math.cos(i), y_coord = i } end
  assert(mp:solve_path(knots, false))
  mp:finish()
end
print(seen, bytes)
