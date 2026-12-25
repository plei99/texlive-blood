-- Calls the functions of fontloader with all kinds of values.
local font = arg[1]
local function tell(...)
  local r = table.pack(...)
  for i = 1, r.n do
    local v = r[i]
    if type(v) == "table" then
      local n = 0
      for _ in pairs(v) do n = n + 1 end
      r[i] = "table of " .. n
    else r[i] = tostring(v):gsub("0x%x+", "ADDRESS") end
  end
  return table.concat(r, " | ")
end
local names = {}
for k in pairs(fontloader) do names[#names + 1] = k end
table.sort(names)
print(table.concat(names, " "))

local function open() return (fontloader.open(font)) end
local values = { "", "nofile", "/tmp", font, 1, -1, 1.5, true, {}, print, io.stdout, open() }
for _, name in ipairs(names) do
  local f = fontloader[name]
  if type(f) == "function" then
    print(name, tell(pcall(f)))
    for i, v in ipairs(values) do
      print(name, i, tell(pcall(f, v)))
      print(name, i, 2, tell(pcall(f, v, "nofile")))
      if name ~= "close" then print(name, i, 3, tell(pcall(f, open(), v))) end
    end
  end
end

local f = open()
print(tell(f), #f.fontname, f.fontname, tell(getmetatable(f)))
for _, k in ipairs { "nosuch", "", 1, 1.5, true, "glyphs", "lookups", "glyphcnt", "names", "table_version" } do
  print("font", k, tell(pcall(function() return f[k] end)))
  print("font set", k, tell(pcall(function() f[k] = 5 return f[k] end)))
end
local glyphs = f.glyphs
print(tell(glyphs), tell(getmetatable(glyphs)))
for _, k in ipairs { -1, 0, 1, 1.5, "1", "x", 1e6, true, f.glyphmin - 1, f.glyphmin, f.glyphmax, f.glyphmax + 1 } do
  print("glyphs", k, tell(pcall(function() return glyphs[k] end)))
end
print("glyphs set", tell(pcall(function() glyphs[1] = 5 end)))
local g = glyphs[f.glyphmin]
print(tell(g), tell(getmetatable(g)))
for _, k in ipairs { "nosuch", 1, true, "name", "unicode", "boundingbox", "width", "kerns" } do
  print("glyph", k, tell(pcall(function() return g[k] end)))
  print("glyph set", k, tell(pcall(function() g[k] = 5 return g[k] end)))
end
for _, v in ipairs { f, g } do
  print("operators", tell(pcall(function() return #v end)), tell(pcall(function() return v + 1 end)),
    tell(pcall(function() return v .. "x" end)), tell(pcall(function() return v < v end)), v == v, tell(pcall(v)))
end
print("close", tell(fontloader.close(f)))
print("closed", tell(pcall(function() return f.fontname end)))
print("closed", tell(pcall(fontloader.to_table, f)), tell(pcall(fontloader.close, f)))
-- the release crashes when a feature or metric file is applied to a closed font
