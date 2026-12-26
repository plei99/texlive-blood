#!/usr/bin/env python3
"""The library luaharfbuzz of luahbtex against the release: what it says about fonts and how it shapes text.

`python3 tools/parity/luatex_harf.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--fonts dist|web|mac|all]`
Each case is one font with one script: `face-`, `glyphs-`, `text-` (the usual size), `size-` (other sizes), `features-`,
`design-` (variations) and `damaged-` (copies with a few bytes changed). `calls` tries every function with good and bad arguments.
"""
import argparse, glob, os, re, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import fonts, luatex

START = r'''
local hb=require"luaharfbuzz"
local function show(v,deep)
  if type(v)=="table" then local k={} for n in pairs(v) do k[#k+1]=n end
    table.sort(k,function(a,b) if type(a)==type(b) then return a<b end return type(a)=="number" end)
    for i,n in ipairs(k) do k[i]=(type(n)=="number" and "" or tostring(n).."=")..show(v[n]) end return "{"..table.concat(k," ").."}" end
  if type(v)=="string" then return (string.format("%q",v):gsub("\n","n")) end
  if type(v)=="userdata" then local n=getmetatable(v) n=n and n.__name or "?" if n:find"Tag" or n:find"Script" or n:find"Direction" or n:find"Language" or n:find"Feature" or n:find"Variation" then return n:sub(10)..":"..tostring(v) end return n end
  if type(v)=="function" then return "function" end
  return tostring(v)
end
local function try(n,f,...) local r=table.pack(pcall(f,...)) for i=1,r.n do r[i]=show(r[i]) end print(n,table.concat(r," ")) end
local function sum(s) if type(s)~="string" then return show(s) end local a=0 for i=1,#s do a=(a*31+s:byte(i))%4294967291 end return #s..":"..a end
local face=FILE and hb.Face.new(FILE,INDEX or 0) if FILE and not face then print"no face" return end
local font=face and hb.Font.new(face)
local function shape(text,o)
  o=o or {} local b=hb.Buffer.new() if o.level then b:set_cluster_level(o.level) end if o.flags then b:set_flags(o.flags) end
  b:add_utf8(text) if o.dir then b:set_direction(hb.Direction.new(o.dir)) end if o.script then b:set_script(hb.Script.new(o.script)) end if o.lang then b:set_language(hb.Language.new(o.lang)) end
  b:guess_segment_properties() local fs={} for i,f in ipairs(o.features or {}) do fs[i]=hb.Feature.new(f) end
  local r=hb.shape_full(font,b,fs,o.shapers or {}) local out={}
  for i,g in ipairs(b:get_glyphs()) do out[i]=g.codepoint..(g.cluster and "="..g.cluster or "").."@"..tostring(g.x_offset)..","..tostring(g.y_offset).."+"..tostring(g.x_advance)..","..tostring(g.y_advance)..(g.flags and "#"..tostring(g.flags) or "") end
  print(tostring(r),tostring(b:get_direction()),tostring(b:get_script()),tostring(b:get_language()),table.concat(out," "))
end
'''

TEXTS = '''local T={"office AVATAR To fjord 1/2 e\\u{301}\\u{323} \\u{1e69} \\u{ad}x\\u{200d}y\\u{200b}z\\u{2028} \\u{25cc}\\u{301} a\\u{300}\\u{316}b\\u{35c}c","Ελληνικά άνθρωπος Ωδή","Привет, Ёжик и\\u{306}",
"السلام عليكم لله محمد ١٢٣ بِسْمِ ٱللَّهِ","یہ اردو ہے کیا حال ہے","שָׁלוֹם עולם יּ","हिन्दी क्षत्रिय र्कि त्र्य ज्ञान श्री प्रार्थना","বাংলা ক্ষত্রিয় কো","ગુજરાતી શ્રી","ਪੰਜਾਬੀ ਕ੍ਰਿ","தமிழ் கொ ஸ்ரீ","తెలుగు క్ష్మ","ಕನ್ನಡ ಕ್ರೋ","മലയാളം ക്രോ സ്ത്രീ","ଓଡ଼ିଆ କ୍ରୋ",
"ภาษาไทย น้ำ ปั่น","ພາສາລາວ ນ້ຳ","မြန်မာ ကြွေး ဩ","ខ្មែរ ស្ត្រី កោ","བོད་སྐད་ རྒྱ","한국어 \\u{1112}\\u{1161}\\u{11ab}\\u{1100}\\u{1173}\\u{11af}","日本語の文章、「漢字」。か\\u{3099} 葛\\u{e0100}","ᠮᠣᠩᠭᠣᠯ ᠪᠢ","ܫܠܡܐ ܥܠܝܟܘܢ","සිංහල ක්‍ෂ ශ්‍රී","ꦗꦮ ꦏꦿ","ߒߞߏ","𞤀𞤣𞤤𞤢𞤥","👨‍👩‍👧 🇩🇪 👍🏽 ❤️ 1️⃣","\\u{ffff}\\xf4\x90\x80\x80x","","\\xff\\xc3a\\xe2\\x82"}
'''

FACE = '''
print(face:get_upem(),face:get_glyph_count(),#face:blob():get_data(),face:blob():get_length())
local tags=face:get_table_tags() print(show(tags)) for _,t in ipairs(tags or {}) do print(tostring(t),sum(face:get_table(t):get_data())) end
local u=face:collect_unicodes() local w={} for i,c in ipairs(u) do w[i]=c end print(#u,sum(table.concat(w," "))) 
for i=0,25 do print(i,show(face:get_name(i)),show(face:get_name(i,hb.Language.new"de")),show(face:get_name(i,hb.Language.new"ar"))) end
for _,t in ipairs{"GSUB","GPOS"} do t=hb.Tag.new(t) local s=face:ot_layout_get_script_tags(t) or {} print(show(s))
  for i=1,math.min(#s,12) do local ls=face:ot_layout_get_language_tags(t,i-1) or {} print(tostring(s[i]),show(ls),show(face:ot_layout_get_feature_tags(t,i-1,65535))) for k=1,math.min(#ls,6) do print(show(face:ot_layout_get_feature_tags(t,i-1,k-1))) print(face:ot_layout_find_feature(t,i-1,k-1,hb.Tag.new"kern")) print(face:ot_layout_find_feature(t,i-1,k-1,hb.Tag.new"locl")) end end
  for _,x in ipairs{"latn","arab","DFLT","dev2","zzzz"} do print(x,face:ot_layout_find_script(t,hb.Tag.new(x))) print(face:ot_layout_find_language(t,0,hb.Tag.new(x))) print(face:ot_layout_find_language(t,1,hb.Tag.new"TRK ")) end end
print(show(face:ot_color_has_palettes()),show(face:ot_color_palette_get_count()),show(face:ot_color_palette_get_colors()),show(face:ot_color_palette_get_colors(1)),show(face:ot_color_palette_get_colors(2)),show(face:ot_color_has_layers()),show(face:ot_color_has_png()),show(face:ot_color_has_svg()))
print(show(face:ot_var_has_data()),show(face:ot_var_get_axis_infos())) for _,x in ipairs{"wght","wdth","opsz"} do print(show(face:ot_var_find_axis_info(hb.Tag.new(x)))) end
print(show(face:ot_var_named_instance_get_infos())) for i=0,3 do try("inst",face.ot_var_named_instance_get_design_coords,face,i) end
try("norm",face.ot_var_normalize_variations,face,hb.Variation.new"wght=650",hb.Variation.new"wdth=90") try("norm",face.ot_var_normalize_coords,face,500,80,3)
'''

GLYPHS = '''
local n=face:get_glyph_count() print(font:get_scale()) SCALE
print(show(font:get_h_extents()),show(font:get_v_extents()))
for g=0,n+3,math.max(1,math.floor(n/400)) do local a=face.ot_color_glyph_get_layers and face:ot_color_glyph_get_layers(g) local p=font:ot_color_glyph_get_png(g) local s=face:ot_color_glyph_get_svg(g)
  print(g,show(font:get_glyph_extents(g)),show(font:get_glyph_name(g)),font:get_glyph_h_advance(g),font:get_glyph_v_advance(g),show(a),p and sum(p:get_data()),s and sum(s:get_data())) end
for _,x in ipairs{"A","space","f_f_i","uni0301","gid5","g3","","zzz","glyph00007","u1F600"} do print(x,font:get_glyph_from_name(x)) end
for _,c in ipairs{32,65,0x301,0x627,0x928,0x4e00,0x1f600,0xffff,0x110000} do print(c,show(font:get_nominal_glyph(c))) end
for _,x in ipairs{"wght","wdth","opsz","ital","slnt"} do try(x,font.style_get_value,font,hb.Tag.new(x)) end
for _,x in ipairs{"hasc","hdsc","hlgp","hcla","hcld","vasc","vdsc","vlgp","hcrs","hcrn","hcof","vcrs","vcrn","vcof","xhgt","cpht","sbxs","sbys","sbxo","sbyo","spxs","spys","spxo","spyo","strs","stro","unds","undo","zzzz"} do local t=hb.Tag.new(x) print(x,show(font:ot_metrics_get_position(t)),show(font:ot_metrics_get_variation(t)),show(font:ot_metrics_get_x_variation(t)),show(font:ot_metrics_get_y_variation(t))) end
'''

TEXT = '''for _,s in ipairs(T) do shape(s) shape(s,{level=1}) end
for _,s in ipairs(T) do shape(s,{dir="ttb"}) end
for i=1,4 do shape(T[i],{dir="btt",level=2}) shape(T[i],{dir="rtl"}) shape(T[i],{shapers={"fallback"}}) shape(T[i],{shapers={"fallback"},dir="ttb"}) shape(T[i],{shapers={"graphite2"}}) shape(T[i],{shapers={"nothing","ot"},lang="tr"}) end
for f=0,63 do shape(T[1],{flags=f}) end
'''
SIZE = '''for _,z in ipairs{{655360,655360},{1234,-567},{1048576,300000},{0,0},{-1000,1000},{face:get_upem(),7}} do font:set_scale(z[1],z[2]) print(font:get_scale()) for _,s in ipairs(T) do shape(s) end for i=1,10 do shape(T[i],{dir="ttb"}) end end
'''
FEATURES = '''local t={} for _,x in ipairs{"GSUB","GPOS"} do x=hb.Tag.new(x) for i=0,#(face:ot_layout_get_script_tags(x) or {})-1 do for _,f in ipairs(face:ot_layout_get_feature_tags(x,i,65535) or {}) do t[tostring(f)]=true end end end
local k={"liga","kern","smcp","frac","aalt"} for f in pairs(t) do k[#k+1]=f end table.sort(k)
for _,f in ipairs(k) do print(f) if #f==4 then for _,s in ipairs{T[1],T[4],T[7],"The quick brown Fox 0123456789 ffi 3/4"} do shape(s,{features={"+"..f}}) shape(s,{features={"-"..f}}) shape(s,{features={f.."[3:7]=2"}}) end end end
shape(T[1],{features={"-kern","-liga","+smcp","kern[2:9]","liga[0:4]=0","dlig"}})
'''
DESIGN = '''for _,v in ipairs{{},{"wght=700"},{"wght=350.5","wdth=80"},{"wght=99999"},{"opsz=8","slnt=-3","ital=1"},{"zzzz=3"}} do local w={} for i,x in ipairs(v) do w[i]=hb.Variation.new(x) end
try("set",font.set_variations,font,table.unpack(w)) print(font:get_var_coords_normalized()) for i=1,8 do shape(T[i]) end shape(T[1],{dir="ttb"})
print(show(font:get_h_extents()),show(font:get_v_extents())) for g=0,face:get_glyph_count(),math.max(1,math.floor(face:get_glyph_count()/50)) do print(show(font:get_glyph_extents(g)),font:get_glyph_h_advance(g),font:get_glyph_v_advance(g)) end
for _,x in ipairs{"hasc","hdsc","xhgt","cpht","undo","unds","strs","stro","hcrs","sbxs","spys"} do local t=hb.Tag.new(x) print(x,show(font:ot_metrics_get_position(t)),show(font:ot_metrics_get_variation(t)),font:ot_metrics_get_x_variation(t),font:ot_metrics_get_y_variation(t)) end
for _,x in ipairs{"wght","wdth","opsz","ital","slnt"} do print(x,font:style_get_value(hb.Tag.new(x))) end end
for i=0,4 do try("inst",font.set_var_named_instance,font,i) print(font:get_var_coords_normalized()) shape(T[1]) end
try("norm",font.set_var_coords_normalized,font,8192,-4096) print(font:get_var_coords_normalized()) shape(T[1])
'''
SMALL = '''for i,s in ipairs(T) do shape(s) if i<8 then shape(s,{dir="ttb"}) end end
'''

CALLS = r'''
local V={nil,1,-1,1.5,"x","kern",{},{1,2},{"a"},true,print,hb.Tag.new"kern",hb.Script.new"arab",hb.Direction.new"rtl",hb.Language.new"de",hb.Feature.new"kern=3",hb.Variation.new"wght=3",hb.Buffer.new(),font,face,face:blob(),io.stdout}
local N=22
local skip={["Buffer.pre_allocate"]=true}
local function ptr(...) local r=table.pack(...) for i=1,r.n do r[i]=show(r[i]) end return (table.concat(r," "):gsub("0x%x+","P")) end
local classes={} for n,c in pairs(hb) do if type(c)=="table" then classes[#classes+1]=n end end table.sort(classes)
for _,n in ipairs(classes) do local c=hb[n] local names={} for k,f in pairs(c) do if type(f)=="function" then names[#names+1]=k else print(n,k,type(f)=="number" and f or type(f)) end end
  local m=getmetatable(c) if m then for k,f in pairs(m) do if type(f)=="function" and not rawget(c,k) and not k:find"^__gc" then names[#names+1]=k end end end table.sort(names)
  for _,k in ipairs(names) do if ONLY==n and not skip[n.."."..k] then local f=rawget(c,k) or rawget(getmetatable(c) or {},k) if type(f)=="function" then
    print(n,k,ptr(pcall(f))) for i=1,N do print(n,k,i,ptr(pcall(f,V[i]))) end
    local me={Buffer=V[18],Font=font,Face=face,Blob=V[21],Tag=V[12],Script=V[13],Direction=V[14],Language=V[15],Feature=V[16],Variation=V[17]}
    if me[n] then for i=1,N do if n=="Buffer" then me[n]=hb.Buffer.new() end print(n,k,"me",i,ptr(pcall(f,me[n],V[i]))) print(n,k,"me",i,2,ptr(pcall(f,me[n],V[i],V[i]))) print(n,k,"me",i,3,ptr(pcall(f,me[n],1,V[i]))) print(n,k,"me",i,4,ptr(pcall(f,me[n],V[12],0,V[i]))) end end end end end end
if ONLY=="top" then for _,k in ipairs{"shape_full","version","shapers"} do for i=1,N do print(k,i,ptr(pcall(hb[k],V[i]))) print(k,i,ptr(pcall(hb[k],font,V[i]))) print(k,i,ptr(pcall(hb[k],font,hb.Buffer.new(),V[i]))) print(k,i,ptr(pcall(hb[k],font,hb.Buffer.new(),{},V[i]))) print(k,i,ptr(pcall(hb[k],font,hb.Buffer.new(),{V[i]},{}))) print(k,i,ptr(pcall(hb[k],font,hb.Buffer.new(),{},{V[i]}))) end end
local a,b=V[12],hb.Tag.new"kern" print(a==b,a==hb.Tag.new"liga",hb.Feature.new"kern"==hb.Feature.new"kern",hb.Language.new"de"==V[15],hb.Script.new"arab"==V[13],hb.Direction.new"rtl"==V[14])
local f=hb.Feature.new"kern" for _,k in ipairs{"tag","value","start","_end","foo",1} do try(k,function() return f[k] end) try(k,function() f[k]=7 return f[k],tostring(f) end) try(k,function() f[k]=V[12] return f[k],tostring(f) end) try(k,function() f[k]=nil return f[k],tostring(f) end) end
local f=hb.Variation.new"wght=5" for _,k in ipairs{"tag","value","foo",1} do try(k,function() return f[k] end) try(k,function() f[k]=7.25 return f[k],tostring(f) end) try(k,function() f[k]=V[12] return f[k],tostring(f) end) end
for _,s in ipairs{"","a","abcdefgh","äöü","\xff\xfe","\xe2\x82"} do for o=-3,9 do for _,l in ipairs{-5,-1,0,1,3,99} do local b=hb.Buffer.new() local r,e=pcall(b.add_utf8,b,s,o,l) local k={} for i,g in ipairs(b:get_glyphs()) do k[i]=g.codepoint.."="..g.cluster end print(#s,o,l,r,show(e),table.concat(k," ")) end end end
local b=hb.Buffer.new() b:add(65,3) b:add(66,4) b:add_codepoints({67,68,69},1,1) b:add_codepoints({70,71}) b:reverse() print(show(b:get_glyphs()),b:get_length()) b:reset() print(b:get_length()) b:set_flags(3) print(b:get_flags()) b:clear_contents() print(b:get_flags()) b:reset() print(b:get_flags())
b=hb.Buffer.new() b:add_codepoints{0x627,0x628} b:guess_segment_properties() print(b:get_direction(),b:get_script()) b:set_invisible_glyph(3) print(b:get_invisible_glyph()) b:set_replacement_codepoint(63) b:add_utf8"\xff" print(show(b:get_glyphs()))
end
'''
CLASSES = ['Blob', 'Buffer', 'Direction', 'Face', 'Feature', 'Font', 'Language', 'Script', 'Tag', 'Variation', 'ot', 'unicode', 'top']
SCRIPTS = {'face': FACE, 'glyphs': GLYPHS.replace('SCALE', ''), 'zoomed': GLYPHS.replace('SCALE', 'font:set_scale(655360,-123456) print(font:get_scale())'),
           'text': TEXTS + TEXT, 'size': TEXTS + SIZE, 'features': TEXTS + FEATURES, 'design': TEXTS + DESIGN}


def font_files(which):
    web = sorted(glob.glob(os.path.join(fonts.WEB, 'luatexdir/luaharfbuzz/fonts/*')))
    dist = sorted(glob.glob(os.path.join(fonts.DIST, 'opentype/**/*.otf'), recursive=True) + glob.glob(os.path.join(fonts.DIST, 'truetype/**/*.tt[fc]'), recursive=True))
    mac = sorted(glob.glob('/System/Library/Fonts/*.[to]t[fc]') + glob.glob('/System/Library/Fonts/Supplemental/*.[to]t[fc]'))
    gr_dir = os.environ.get('GRAPHITE_FONTS', '')
    gr = sorted(glob.glob(os.path.join(gr_dir, '**/*.[to]tf'), recursive=True)) if gr_dir and os.path.isdir(gr_dir) else []
    lists = {'web': web, 'dist': dist[::5], 'mac': [f for f in mac if os.path.getsize(f) < 30000000][::3], 'dist+': dist, 'mac+': mac, 'gr': gr}
    return [f for w in (which.split(',')) for f in lists[w]]


def make_dfont(paths):
    data_off = 256
    data_blob = bytearray()
    refs = bytearray()
    for idx, p in enumerate(paths):
        blob = fonts.read(p)
        rel = len(data_blob)
        data_blob += struct.pack('>I', len(blob)) + blob
        refs += struct.pack('>HhII', 128 + idx, -1, rel & 0xFFFFFF, 0)
    map_off = data_off + len(data_blob)
    typelist = struct.pack('>H4sHH', 0, b'sfnt', len(paths) - 1, 10) + refs
    rmap = bytearray(24) + struct.pack('>HH', 28, 28 + len(typelist)) + typelist
    hdr = struct.pack('>IIII', data_off, map_off, len(data_blob), len(rmap))
    return bytes(hdr + bytes(data_off - 16) + data_blob + rmap)


DFONT_EXTRA = '''
local bl=hb.Blob.new_from_file(FILE) print("bff",sum(bl:get_data()))
for idx=0,2 do local f=hb.Face.new_from_blob(bl,idx) print("fb",idx,f and f:get_upem(),f and f:get_glyph_count(),f and f:get_name(4),f and sum(f:blob():get_data())) end
local bl2=hb.Blob.new(bl:get_data()) local f1=hb.Face.new_from_blob(bl2,1) print("mb",f1:get_upem(),f1:get_glyph_count(),f1:get_name(4))
local bad=hb.Blob.new("\\0\\0\\1\\0\\0\\0\\2\\0\\0\\0\\0\\100\\0\\0\\0\\100" .. string.rep("\\0", 20))
local fb=hb.Face.new_from_blob(bad,0) print("bad",fb:get_upem(),fb:get_glyph_count(),fb:blob():get_length())
'''


def make_colrv1(path):
    """Add a COLRv1 + CPAL table exercising paint-graph extents without clip boxes."""
    data = fonts.read(path)
    sfnt_ver, num_tables = struct.unpack('>IH', data[:6])
    tables = {}
    for i in range(num_tables):
        tag, _, off, ln = struct.unpack('>4sIII', data[12 + i * 16:28 + i * 16])
        tables[tag] = data[off:off + ln]
    u24 = lambda v: struct.pack('>I', v)[1:]
    f2d14 = lambda v: int(round(v * 16384))
    f16d16 = lambda v: int(round(v * 65536))
    tables[b'CPAL'] = struct.pack('>HHHHIH', 0, 2, 1, 2, 14, 0) + struct.pack('>BBBBBBBB', 0, 0, 255, 255, 255, 0, 0, 255)
    cl = struct.pack('>BH', 0, 2) + struct.pack('>hHh', 0, 0, 16384) + struct.pack('>hHh', 16384, 1, 16384)
    solid = struct.pack('>BHh', 2, 0, 16384)
    pg = lambda g, p: struct.pack('>B', 10) + u24(6) + struct.pack('>H', g) + p
    pA = pg(10, solid)
    pB = struct.pack('>B', 14) + u24(8) + struct.pack('>hh', 200, 150) + pg(11, solid)
    layers = [pA, pB]
    ll = bytearray(struct.pack('>I', len(layers)))
    lo = 4 + 4 * len(layers)
    for lp in layers:
        ll += struct.pack('>I', lo)
        lo += len(lp)
    for lp in layers:
        ll += lp
    entries = [
        (20, pA),
        (21, pg(10, struct.pack('>B', 4) + u24(16) + struct.pack('>hhhhhh', 0, 0, 500, 0, 0, 500) + cl)),
        (22, struct.pack('>BBI', 1, 2, 0)),
        (23, struct.pack('>B', 12) + u24(31) + u24(7) + struct.pack('>iiiiii', f16d16(1.25), f16d16(0.2), f16d16(-0.1), f16d16(0.8), f16d16(50), f16d16(-30)) + pA),
        (24, struct.pack('>B', 18) + u24(12) + struct.pack('>hhhh', f2d14(1.5), f2d14(0.5), 200, 300) + pA),
        (25, struct.pack('>B', 26) + u24(10) + struct.pack('>hhh', f2d14(0.5), 250, 350) + pA),
        (26, struct.pack('>B', 30) + u24(12) + struct.pack('>hhhh', f2d14(0.15), f2d14(-0.1), 100, 200) + pA),
        (27, struct.pack('>BH', 11, 22)),
        (28, struct.pack('>BH', 11, 28)),
        (29, struct.pack('>B', 32) + u24(8) + struct.pack('>B', 5) + u24(8 + len(pB)) + pB + pA),
        (30, solid),
        (31, struct.pack('>B', 15) + u24(12) + struct.pack('>hhI', 100, 50, 0) + pA),
    ]
    bgl = bytearray(struct.pack('>I', len(entries)))
    bo = 4 + 6 * len(entries)
    for gid, pb in entries:
        bgl += struct.pack('>HI', gid, bo)
        bo += len(pb)
    for _, pb in entries:
        bgl += pb
    reg = struct.pack('>HHhhh', 1, 1, 0, 16384, 16384)
    sub = struct.pack('>HHHHhh', 2, 1, 1, 0, 200, -100)
    ivs = struct.pack('>HIHI', 1, 12, 1, 12 + len(reg)) + reg + sub
    off = 34
    bgl_off = off; off += len(bgl)
    ll_off = off; off += len(ll)
    ivs_off = off
    tables[b'COLR'] = struct.pack('>HHIIHIIIII', 1, 0, 0, 0, 0, bgl_off, ll_off, 0, 0, ivs_off) + bgl + ll + ivs
    tags = sorted(tables)
    nt = len(tags)
    sr, es = 1, 0
    while sr * 2 <= nt:
        sr *= 2; es += 1
    out = bytearray(struct.pack('>IHHHH', sfnt_ver, nt, sr * 16, es, (nt - sr) * 16))
    rec_off = 12 + nt * 16
    body = bytearray()
    for t in tags:
        b = tables[t]
        out += struct.pack('>4sIII', t, 0, rec_off + len(body), len(b))
        body += b + bytes((4 - len(b) % 4) % 4)
    return bytes(out + body)


COLRV1_CODE = '''
for _,v in ipairs{0,700} do if v>0 then font:set_variations(hb.Variation.new("wght="..v)) end
  for _,z in ipairs{{1000,1000},{1234,-567},{-1000,1000},{0,0},{655360,655360}} do font:set_scale(z[1],z[2])
    for g=20,31 do print(v,z[1],z[2],g,show(font:get_glyph_extents(g))) end end end
'''

SUBSET_CODE = '''
local sub=require"luaharfbuzzsubset"
print("ver",sub.version())
try("sub0",sub.subset) try("sub1",sub.subset,face) try("subb1",sub.subset,1,sub.SubsetInput.new()) try("subb2",sub.subset,face,1)
local bad=hb.Face.new_from_blob(hb.Blob.new"not a font")
local inp0=sub.SubsetInput.new()
local r0=table.pack(sub.subset(bad,inp0)) print("bad",r0.n)
local function check(label,sf)
  local u=sf:collect_unicodes() local f=hb.Font.new(sf)
  print(label,sf:get_upem(),sf:get_glyph_count(),#u,sf:ot_var_has_data(),show(sf:get_name(4)))
  for _,c in ipairs(u) do local g=f:get_nominal_glyph(c) print(label,c,g,f:get_glyph_h_advance(g),show(f:get_glyph_extents(g))) end
end
local i1=sub.SubsetInput.new() i1:unicode_set():add(65) i1:unicode_set():add(66)
local s1=sub.subset(face,i1)
print("sub-AB",s1:get_upem(),s1:get_glyph_count(),#s1:collect_unicodes(),show(s1:get_name(4)))
for _,c in ipairs(s1:collect_unicodes()) do local f1=hb.Font.new(s1) local g=f1:get_nominal_glyph(c) print("sub-AB",c,g,f1:get_glyph_h_advance(g),show(f1:get_glyph_extents(g))) end
local i2=sub.SubsetInput.new()
local s2=sub.subset(face,i2) print("sub-empty",s2:get_upem(),s2:get_glyph_count(),#s2:collect_unicodes())
local i3=sub.SubsetInput.new() i3:keep_everything()
local s3=sub.subset(face,i3) print("keepall",s3:get_upem(),s3:get_glyph_count(),#s3:collect_unicodes(),s3:ot_var_has_data(),show(s3:get_name(4)))
local i4=sub.SubsetInput.new() i4:unicode_set():add(65) i4:unicode_set():add(66)
print("pin-ok",i4:pin_axis_location(face,hb.Tag.new"wght",700),"pin-no",i4:pin_axis_location(face,hb.Tag.new"zzzz",100))
check("pin-AB",sub.subset(face,i4))
local i5=sub.SubsetInput.new() i5:keep_everything() i5:pin_axis_location(face,hb.Tag.new"wght",700)
local s5=sub.subset(face,i5) local f5=hb.Font.new(s5) local gA=f5:get_nominal_glyph(65)
print("pin-all",s5:get_upem(),s5:get_glyph_count(),#s5:collect_unicodes(),s5:ot_var_has_data(),gA,f5:get_glyph_h_advance(gA),show(f5:get_glyph_extents(gA)))
'''


def cases(which):
    web = font_files('web')
    for c in CLASSES:
        yield 'calls-' + c, web[1 if c != 'Font' else 0], 0, 'local ONLY="%s"\n' % c + CALLS
    df = make_dfont([web[1], web[0]])
    for i in (0, 1, 2):
        yield 'dfont-%d' % i, df, i, FACE + (DFONT_EXTRA if i == 0 else '')
    stix = next(f for f in web if 'STIXTwoText' in f)
    yield 'colrv1-extents', make_colrv1(stix), 0, COLRV1_CODE
    if not luatex.LUAJIT:  # LuajitHBTeX does not let programs find it
        yield 'subset-stix', stix, 0, SUBSET_CODE
    for f in font_files(which):
        n = os.path.basename(f)
        for kind, code in SCRIPTS.items():
            if kind == 'design' and b'fvar' not in fonts.read(f)[:600]:
                continue
            for i in (0, 2) if f.endswith('.ttc') else (0,):
                yield '%s-%s%s' % (kind, n, '-%d' % i if i else ''), f, i, code


# LuaJIT knows no names of classes
NAMES = 'for n,c in pairs(require"luaharfbuzz") do local m=type(c)=="table" and getmetatable(c) if m then m.__name="harfbuzz."..n end end '


def run(bin_dir, font, index, code):
    with tempfile.TemporaryDirectory() as d:
        if isinstance(font, bytes):
            with open(os.path.join(d, 'font'), 'wb') as f:
                f.write(font)
            font = 'font'
        with open(os.path.join(d, 'x.lua'), 'w') as f:
            f.write('local FILE,INDEX=%s,%d ' % ('"%s"' % font, index) + (NAMES if luatex.LUAJIT else '') + '\n' + START + code)
        try:
            r = subprocess.run(luatex.command(bin_dir, 'luahbtex') + ['--luaonly', 'x.lua'], cwd=d, env=dict(os.environ, **luatex.ENV), stdin=subprocess.DEVNULL, capture_output=True, timeout=120, preexec_fn=luatex.limit)
        except subprocess.TimeoutExpired:
            return 'timeout', b''
        return r.returncode, re.sub(rb'0x[0-9a-f]{6,}', b'PTR', r.stdout + r.stderr)


def chance(want, got):
    """Whether all that differs is what the release does by chance or by crashing, as docs/differences.md lists it."""
    w, g = want[1].split(b'\n'), got[1].split(b'\n')
    if want[0] != got[0]:
        # an assertion ended the release; what it wrote until then counts
        stop = next((i for i, x in enumerate(w) if x.startswith(b'Assertion failed')), None)
        if want[0] != -6 or stop is None or got[0] != 0:
            return False
        w, g = w[:stop], g[:stop]
    if len(w) != len(g):
        return False
    for x, y in zip(w, g):
        if x == y:
            continue
        # `add_utf8` with a range beyond the text goes on in the memory behind it; inside the text both must agree
        m = re.match(rb'(\d+)\t(-?\d+)\t(-?\d+)\ttrue\tnil\t', x)
        if not m:
            return False
        size, at, count = map(int, m.groups())
        inside = 0 <= at and at + count <= size
        if inside or not y.startswith(m[0]) or at >= 0 and not x.startswith(y) or at < 0 and y != m[0]:
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--bin', default='new')
    ap.add_argument('--fonts', default='web,dist,mac', help='web, dist, mac (samples), dist+, mac+ (everything)')
    ap.add_argument('--damaged', type=int, default=0, help='how many damaged copies of each font')
    ap.add_argument('--lines', type=int, default=6)
    ap.add_argument('-j', type=int, default=8)
    luatex.engine_option(ap)
    a = ap.parse_args()
    luatex.use_engine(a.engine)
    mine, release = os.path.join(luatex.BIN, a.bin), luatex.RELEASE
    todo = [c for c in cases(a.fonts) if a.k in c[0]]
    if a.damaged:
        todo = [('damaged-%s-%s-%d' % (k, os.path.basename(f), i), b, 0, c) for f in font_files(a.fonts) if os.path.getsize(f) < 600000
                for i, b in enumerate(fonts.damaged(fonts.read(f), 7, a.damaged)) for k, c in (('face', FACE), ('glyphs', SCRIPTS['glyphs']), ('text', TEXTS + SMALL))]
        todo = [c for c in todo if a.k in c[0]]

    def one(c):
        return c[0], run(release, *c[1:]), run(mine, *c[1:])
    bad = crashed = by_chance = 0
    with ThreadPoolExecutor(a.j) as pool:
        for name, want, got in pool.map(one, todo):
            if isinstance(want[0], int) and want[0] < 0 or want[0] == 'timeout':
                crashed += 1
                if isinstance(got[0], int) and got[0] >= 0:
                    # as far as the release came
                    k = want[1].rfind(b'\n') + 1
                    if got[1][:k] == want[1][:k]:
                        continue
            if want != got and chance(want, got):
                by_chance += 1
                if a.v:
                    print('CHANCE %s (%s, %s)' % (name, want[0], got[0]))
            elif want != got:
                bad += 1
                print('DIFF %s (%s, %s)' % (name, want[0], got[0]))
                w, g = want[1].split(b'\n'), got[1].split(b'\n')
                n = 0
                for i in range(max(len(w), len(g))):
                    x, y = (w[i:i + 1] or [b'-'])[0], (g[i:i + 1] or [b'-'])[0]
                    if x != y:
                        n += 1
                        if a.v or n <= a.lines:
                            # from shortly before the first difference
                            at = next((k for k in range(min(len(x), len(y))) if x[k] != y[k]), min(len(x), len(y)))
                            s = max(0, at - 60)
                            print('  %d: %s\n  %s  %s' % (i + 1, x[s:s + 200].decode('latin-1'), ' ' * len(str(i + 1)), y[s:s + 200].decode('latin-1')))
                print('  %d lines of %d' % (n, len(w)))
    print('%d cases, %d differ%s%s' % (len(todo), bad, ', %d only where the release reads foreign memory' % by_chance if by_chance else '', ', the release crashes in %d' % crashed if crashed else ''))
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
