local function p(...) local r={...} for i=1,select("#",...) do r[i]=tostring(r[i]):gsub("0x%x+","P"):gsub("bin/new","BIN"):gsub("bin/universal%-darwin","BIN"):sub(1,400) end print(table.concat(r,"\t",1,select("#",...))) end
p(pcall(kpse.find_file,"a")) p(pcall(kpse.find_file)) p(pcall(kpse.find_file,1)) p(pcall(kpse.expand_var)) p(pcall(kpse.expand_var,"x")) p(pcall(kpse.show_path,"zz")) p(pcall(kpse.show_path)) p(pcall(kpse.lookup,"x")) p(pcall(kpse.readable_file,"x")) p(kpse.check_permission("ls")) p(pcall(kpse.in_name_ok,"x")) p(pcall(kpse.set_program_name))
p(pcall(require,"nosuchmod"))
print(os.getenv("SELFAUTOLOC"),os.getenv("progname"),os.getenv("engine"))
p(kpse.set_program_name("texlua")) p(pcall(require,"nosuch.mod")) p(os.getenv("SELFAUTOLOC"),os.getenv("SELFAUTOPARENT"),os.getenv("progname"))
for _,a in ipairs{{"plain.tex"},{"plain"},{"cmr10.tfm","tfm"},{"cmr10","tfm"},{"cmr10.pfb","type1 fonts"},{"luaotfload-main.lua","lua"},{"luaotfload-main","lua",true},{"nosuch"},{"nosuch",true},{"article.cls","tex",0},{"texmf.cnf","cnf"},{"pdftex.map","map"},{"cmr10",600,"pk"},{"lmroman10-regular.otf","opentype fonts"},{"x","zz"},{"latex.ltx",1},{"article.cls",{},false}} do p(a[1],pcall(kpse.find_file,table.unpack(a))) end
for _,v in ipairs{"$TEXMFMAIN","$SELFAUTOLOC","$TEXINPUTS","${TEXMFHOME}/a","{a,b}$nosuch","~/x","$TEXMFLOCAL"} do p(v,kpse.expand_var(v)) p(kpse.expand_braces(v)) p(kpse.expand_path(v)) end
for _,v in ipairs{"TEXMFMAIN","openout_any","nosuch","TEXINPUTS","TEXMFDIST","progname","shell_escape"} do p(v,kpse.var_value(v)) end
for _,v in ipairs{"tex","tfm","lua","opentype fonts","cnf","fmt","clua"} do p(v,kpse.show_path(v)) end p(pcall(kpse.show_path)) p(pcall(kpse.show_path,"zz"))
for _,v in ipairs{".x","x","/etc/passwd","../x","a/../b",".tex"} do p(v,kpse.in_name_ok(v),kpse.out_name_ok(v),kpse.in_name_ok_silent_extended(v),kpse.out_name_ok_silent_extended(v)) end
p(kpse.readable_file("/etc/passwd")) p(kpse.readable_file("nosuch")) p(kpse.readable_file("/etc"))
for _,a in ipairs{{"plain.tex"},{"cmr10.tfm"},{"cmr10.pfb"},{"article.cls",{all=true}},{"article.cls",{format="tex"}},{"texmf.cnf",{all=true}},{"updmap.cfg"},{"nosuch.tex",{mustexist=true}},{"cmr10.600pk"},{"cmr10",{format="pk",dpi=300}},{"plain.tex",{path="$TEXMFDIST/tex//;/tmp"}},{"plain.tex",{path="$TEXMFDIST/tex//",all=true}},{"README",{format="texmfscripts",subdir="x"}},{"glyphlist.txt"},{"pdftex.cfg"},{"x.fmt"},{"luaotfload-main.lua"},{"x",{format="zz"}}} do p(a[1],pcall(kpse.lookup,table.unpack(a))) end
local k=kpse.new("texlua","latex") p(k) p(k:find_file("article.cls")) p(pcall(k.find_file,k)) p(k:var_value("TEXINPUTS")) p(k:show_path("tex")) p(k:expand_var("$progname")) p(k:lookup("article.cls")) p(pcall(k.show_path,3)) p(k:init_prog("dvips",600,"ljfour")) p(k:readable_file("/etc/passwd"),k:in_name_ok("x"),k:version()) p(getmetatable(k).__index==getmetatable(k),getmetatable(k).__name)
kpse.set_program_name("texlua","lualatex") p(kpse.var_value("progname"),kpse.var_value("TEXINPUTS"),kpse.find_file("article.cls")) p(kpse.record_input_file("x")) p(kpse.init_prog("DVIPS",600,"mode"))
os.setenv("FOOBAR","/a//b") p(kpse.expand_var("$FOOBAR"),kpse.var_value("FOOBAR"))
p(require("lualibs")~=nil or 1) p(pcall(require,"luaotfload-nosuch")) p(package.searchers[2]==package.searchers[3]) p(pcall(package.searchers[2])) p(pcall(package.searchers[3],"nosuch")) p(package.searchers[2]("lualibs"))

-- directories come as the disk has them, and the first file wins
for _, d in ipairs { "tree", "tree/one", "tree/two", "tree/three", "tree/four", "tree/four/five", "tree/four/six", "tree/.dot" } do lfs.mkdir(d) end
for _, d in ipairs { "one", "two", "three", "four", "four/five", "four/six", ".dot" } do local f = io.open("tree/" .. d .. "/same.tex", "w") f:write(d) f:close() end
lfs.link("two", "tree/link", true)
print(kpse.expand_path("tree//"))
print(kpse.expand_path("tree//six:tree/four//"))
local names = {} for name in lfs.dir("tree") do names[#names + 1] = name end print(table.concat(names, " "))
os.setenv("TEXINPUTS", "tree//")
print(kpse.new("luatex", "luatex"):find_file("same.tex"), kpse.lookup("same.tex", { all = true })) os.remove("tree/link")
