-- Prints what fontloader tells of a font: tell.lua (table | info | index | damaged | features) FONT [FEATURE FILE]
local mode, font, features = arg[1], arg[2], arg[3]
local out = {}

local function show(v, pad, key)
  local start = pad .. key
  if type(v) == "table" then
    out[#out + 1] = start .. " {"
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    -- the order of words is another one in every run
    table.sort(keys, function(a, b)
      if type(a) ~= type(b) then return type(a) == "number" end
      return a < b
    end)
    for _, k in ipairs(keys) do show(v[k], pad .. " ", tostring(k)) end
    out[#out + 1] = pad .. "}"
  elseif type(v) == "string" then
    out[#out + 1] = start .. " = " .. string.format("%q", v):gsub("\\\n", "\\n")
  elseif math.type(v) == "float" then
    out[#out + 1] = start .. " = " .. string.format("%.17g", v) .. "f"
  else
    out[#out + 1] = start .. " = " .. (type(v) == "userdata" and "userdata" or tostring(v))
  end
end

local function finish()
  io.write(table.concat(out, "\n"), "\n")
end

if mode == "info" then
  show(table.pack(fontloader.info(font)), "", "info")
  return finish()
end

local f, said = fontloader.open(font)
if mode == "damaged" and type(said) == "table" then
  -- not those that depend on chance in the release: which bytes above 127 are spaces, and what comes after the end of the codes and in unused places of the stack
  local kept = {}
  for _, text in ipairs(said) do
    if not (text:find("^No name for CharStrings") or text:find("^Hint mask") or text:find("^Value out of bounds")) then kept[#kept + 1] = text end
  end
  said = kept
end
show(said, "", "said")
if not f then return finish() end

if mode == "features" then
  show(fontloader.apply_featurefile(f, features), "", "features")
  local t = fontloader.to_table(f)
  if t.map then
    -- the release shows memory there that it never wrote
    local last = 0
    for k in pairs(t.glyphs) do last = math.max(last, k) end
    for k in pairs(t.map.backmap or {}) do if k > last then t.map.backmap[k] = nil end end
    if t.map.enccount > 300 or not t.map.map then t.map = nil end
  end
  for _, part in ipairs(t.subfonts or {}) do part.map = nil end
  for k, g in pairs(t.glyphs) do
    if not (g.lookups or g.anchors or g.kerns or g.vkerns or g.ligatures or g.class or k > 818) then t.glyphs[k] = nil end
  end
  t.private = nil
  show(t, "", "font")
elseif mode == "table" then
  local t = fontloader.to_table(f)
  -- the release shows memory that it freed in the parts of CID-keyed Type 1 fonts
  if not font:find("%.[ot]t[fc]$") then for _, part in ipairs(t.subfonts or {}) do part.map = nil end end
  show(t, "", "font")
elseif mode == "damaged" then
  -- the release goes on with old values of its stack in glyphs that use more than there is
  local t = fontloader.to_table(f)
  local short = {}
  for _, text in ipairs(said or {}) do short[text:match("^Stack underflow on .* in (.-)\n$") or 0] = true end
  for k, g in pairs(t.glyphs) do if short[g.name] then t.glyphs[k] = nil end end
  show(t, "", "font")
else
  for _, k in ipairs(fontloader.fields(f)) do
    if k ~= "glyphs" and k ~= "subfonts" then show(f[k], "", k) end
  end
  local first, last = f.glyphmin, f.glyphmax
  for i = first, last, math.max(1, (last - first) // 300) do
    local g = f.glyphs[i]
    show(type(g), "", "glyph " .. i)
    if g then for _, k in ipairs(fontloader.fields(g)) do show(g[k], " ", k) end end
  end
end
fontloader.close(f)
finish()
