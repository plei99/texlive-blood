#!/usr/bin/env python3
"""The library mplib of LuaTeX against the release.

`python3 tools/parity/luatex_mplib.py [-k SUBSTRING] [-v] [--bin DIR] [-j N]`
`whole-` and `parts-`: the programs of mpost.py, in one piece and cut at the ends of lines, with everything that can be asked of
their figures. `calls-`: every function with good and bad arguments. `scripts-`: what is called back. `paths-`: solve_path.
`draw-`: figures as PostScript with all settings (LuaTeX has no SVG and PNG). `tex-`: in the middle of a run of TeX.
Where the release crashes, or ends itself for "input stack overflow", only what it printed until then is compared.
"""
import argparse, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import fonts, luatex, mpost

START = r'''
kpse.set_program_name"mpost"
do local new=mplib.new function mplib.new(t,...) if type(t)=="table" and t.find_file==nil then t.find_file=find end return new(t,...) end end
function show(v)
  if type(v)=="table" then local k={} for n in pairs(v) do k[#k+1]=n end
    table.sort(k,function(a,b) if type(a)==type(b) then return a<b end return type(a)=="number" end)
    for i,n in ipairs(k) do k[i]=(type(n)=="number" and "" or tostring(n).."=")..show(v[n]) end return "{"..table.concat(k," ").."}" end
  if type(v)=="string" then return (string.format("%q",v):gsub("\\\n","\n")) end
  if type(v)=="userdata" then return (getmetatable(v) or {}).__name or "?" end
  return tostring(v)
end
function try(n,f,...) local r=table.pack(pcall(f,...)) for i=1,r.n do r[i]=show(r[i]) end print(n,table.concat(r," ")) return ... end
function sum(s) if type(s)~="string" then return show(s) end local a=0 for i=1,#s do a=(a*31+s:byte(i))%4294967291 end return #s..":"..a end
LOG=false
function find(name,mode,kind)
  if LOG then print("find",name,mode,kind) end
  if mode=="w" then return name end
  if type(kind)=="number" then return kpse.find_file(name,"mp") end
  if name=="nothere" then return nil end
  return kpse.find_file(name,({pfb="type1 fonts",enc="enc files"})[kind] or kind)
end
function objects(list,copied) for i,o in ipairs(list) do local t={} for _,n in ipairs(mplib.fields(o)) do local v=o[n] if copied and n=="dash" and v then v=v.offset end t[#t+1]=n.."="..show(v) end print(i,table.concat(t," "),show(mplib.pen_info(o))) end end
function figure(f,files)
  print("figure",f:filename(),show(f:boundingbox()),f:width(),f:height(),f:depth(),f:italcorr(),f:charcode())
  if files then print(f:postscript()) end
  objects(f:copy_objects(),true) objects(f:objects()) print(show(f:objects()))
end
function report(r,files,mp)
  if type(r)~="table" then print("result",show(r)) return end
  print("term",r.term) print("log",r.log) print("error",r.error) print("status",r.status)
  for i,f in ipairs(r.fig or {}) do figure(f,files) end
  if mp then print(show(mp:statistics())) end
end
'''

CALLS = {'new': r'''
for _,t in ipairs{{},{error_line=10},{error_line=1000,print_line=3},{error_line="70",print_line="90"},{error_line=false},{random_seed=3.0},{random_seed="7"},{interaction="batch"},{interaction="nonstop"},{interaction="foo"},{interaction=3},{interaction={}},{interaction=true},
  {math_mode="double"},{math_mode="foo"},{math_mode=print},{job_name="abc"},{job_name=12},{job_name="a b"},{job_name=""},{find_file=3},{run_script="x"},{make_text={}},{script_error=false},{extensions="1"},{extensions=1.5},{utf8_mode=1},{foo=1},{1,2}} do
  print(show(t)) local good,mp=pcall(mplib.new,t) if not good then print(mp) else print(type(mp),(tostring(mp):gsub("0x%x+","PTR"))) local r=mp:execute'show uniformdeviate 1; show jobname; show 1 2; message "\195\164\200"; numeric veryLongNameOfAVariable[],anotherLongNameOfAVariable; veryLongNameOfAVariable3=2anotherLongNameOfAVariable+1; show veryLongNameOfAVariable3; write "x" to "o"; beginfig(1) endfig' report(r) report(mp:finish()) end end
print(pcall(mplib.new)) print(type(mplib.new(3))) print(type(mplib.new("x",4))) for _,n in ipairs{"o"} do local f=io.open(n) print(f and f:read"a") end
''', 'module': r'''
print(mplib.version()) local k={} for n,f in pairs(mplib) do k[#k+1]=n..type(f) end table.sort(k) print(table.concat(k," ")) print(mplib.get_number==mplib.get_numeric,package.loaded.mplib==mplib)
local mp=mplib.new{} local m=getmetatable(mp) k={} for n,f in pairs(m) do k[#k+1]=n..type(f) end table.sort(k) print(table.concat(k," ")) print(m.__index==m,m.execute==mplib.execute,m.__name)
local r=mp:execute"input plain; beginfig(1); draw origin; endfig;" m=getmetatable(r.fig[1]) k={} for n,f in pairs(m) do k[#k+1]=n..type(f) end table.sort(k) print(table.concat(k," ")) print(m.__index==m,m.__name,(tostring(r.fig[1]):gsub("0x%x+","PTR")))
local o=r.fig[1]:objects()[1] m=getmetatable(o) k={} for n,f in pairs(m) do k[#k+1]=n..type(f) end table.sort(k) print(table.concat(k," ")) print(m.__name,(tostring(o):gsub("0x%x+","PTR")))
print(o.foo,o[1],o[o],o.type,o["type"]) print(pcall(function() o.x=1 end)) print(pcall(function() mp.x=1 end)) print(#mplib.fields(o)) print(getmetatable(mp).__gc(mp)) print(pcall(tostring,mp)) print(mp.execute(mp,"x"),mp:finish(),mp:statistics())
''', 'args': r'''
local mp=mplib.new{} mp:execute"input plain;" local r=mp:execute"beginfig(2) draw (1,2)--(3,4); draw \"a\" infont \"cmr10\"; endfig; numeric n; n=3; string s; s=\"abc\"; boolean b; b=true; path p; p=(1,2)..(3,4)..(7,5); path q; q=fullcircle; picture c; numeric u; path v; string w; boolean x; n[3]=7; pair a; a=(3,4); color col; newinternal i; i:=5; s1=3;"
local f=r.fig[1] local o=f:copy_objects()[1] report(r)
local vs={nil,false,true,0,3,2.5,"x","n",{},{{}},print,mp,f,o,io.stdout}
local names={} for n in pairs(mplib) do names[#names+1]=n end table.sort(names)
for _,n in ipairs(names) do if n~="new" and n~="finish" then local g=mplib[n]
  try(n,g) for i=1,15 do try(n.." "..i,g,vs[i]) try(n.." mp "..i,g,mp,vs[i]) try(n.." mp x "..i,g,mp,"cmr10",vs[i]) try(n.." mp 65 "..i,g,mp,vs[i],65) try(n.." mp {} "..i,g,mp,{{x_coord=1,y_coord=2}},vs[i]) end end end
for _,n in ipairs{"filename","boundingbox","width","height","depth","italcorr","charcode","__tostring","objects","copy_objects","postscript","svg"} do local g=getmetatable(f)[n]
  for i=1,15 do if vs[i]~=f then try(n.." "..i,g,vs[i]) end end if n~="__tostring" then try(n,g,f) for i=1,15 do try(n.." f "..i,g,f,vs[i]) end end end
for _,n in ipairs{"n","n3","n[3]","s","b","p","q","c","u","v","w","x","i","linecap","jobname","mpversion","prologues","draw","nope","","a","xpart a","col","true","pencircle","origin","fullcircle","n ","s1","1",1,"charcode","infinity"} do
  print(n,show(mp:get_numeric(n)),show(mp:get_number(n)),show(mp:get_path(n)))
  -- the release crashes on what is no variable
  if not (" i linecap jobname mpversion prologues true pencircle charcode infinity "):find(" "..n.." ",1,true) then print(show(mp:get_boolean(n)),show(mp:get_string(n))) end end
for _,c in ipairs{-1,0,65,255,256,65.0,"65",1e10} do print(c,mp:char_width("cmr10",c),mp:char_height("cmr10",c),mp:char_depth("cmr10",c),mp:char_width("cmr12",c),mp:char_depth("nullfont",c)) end
try("w",mp.char_width,mp,"cmr10","x") try("w",mp.char_width,mp,"cmr10",1.5) try("w",mp.char_width,mp,{},1) print(show(mp:statistics()))
''', 'loops': r'''
local mp mp=mplib.new{run_script=function(s) print(s,mp:get_numeric"i",mp:get_numeric"j",mp:get_numeric"@") return "" end} mp:execute"input plain;" report(mp:execute[[for i=1 step 2 until 7: runscript("a"); for j=3,4,(i,2),"x",true: runscript("b"); endfor endfor for i=1: endfor runscript("c");]])
''', 'finish': r'''
local mp=mplib.new{} mp:execute"input plain;" local r=mp:execute"beginfig(1); draw origin; endfig; fontmaking:=1; tracingstats:=1; if true: begingroup" report(r) local q=mp:finish() report(q) print(mp:finish(),mp:execute"x",mp:statistics(),mp:get_numeric"x",mp:get_string"x",mp:get_boolean"x",mp:get_path"x",mp:char_width("x",1),mp:char_width())
print(mplib.solve_path(mp,{{x_coord=1,y_coord=1}},true)) local a=mplib.new{} report(a:finish()) local b=mplib.new{} report(b:execute"end") report(b:execute"show 1;") report(b:finish()) local c=mplib.new{} report(c:execute"dump") report(c:execute"show 1;")
local d=mplib.new{} report(d:execute"input plain; show 1; end show 2; beginfig(1); draw origin; endfig;") report(d:execute"show 3;") for i=1,30 do local m=mplib.new{} m:execute"show 1;" m=nil collectgarbage() end print"done"
'''}

SCRIPTS = {'find': r'''
local seen={} local mp=mplib.new{find_file=function(...) print("find",...) return find(...) end} report(mp:execute[[input plain; input nothere; show 1;]]) report(mp:execute[[write "a" to "o1"; write "b" to "o2"; write EOF to "o1"; write "c" to "o3"; show readfrom "o1"; string s; s=readfrom "nothere"; show s; show readfrom "cmr10.mf"; show readfrom "plain.mp"; show readfrom "o1"; write EOF to "o2"; show readfrom "o2"; show readfrom "o4";]]) report(mp:execute[[beginfig(1); draw "x" infont "cmr10"; draw "y" infont "nofont"; endfig;]]) report(mp:finish())
for _,n in ipairs{"o1","o2","o3"} do local f=io.open(n) print(n,f and f:read"a") end
''', 'find-odd': r'''
for _,f in ipairs{function() end,function() return false end,function() return 3 end,function() return {} end,function() error"bad" end,function() error() end,function() error({}) end,function(n,m,t) if t=="mp" then return "x.mp" end end,function(n,m,t) if t=="mp" then return "nowhere/x.mp" end return n end,function(n,m,t) return m=="r" and "x.mp" or "p/q/r" end,function() return "x.mp\0abc" end} do
  local mp=mplib.new{find_file=f} report(mp:execute[[input foo; show 1; write "x" to "abc"; show readfrom "abc"; show "x" infont "cmr10";]]) report(mp:finish()) end
''', 'find-none': r'''
local mp=mplib.new{} debug.getregistry()["mplib.file_finder"]=nil report(mp:execute[[input x; write "x" to "abc"; write EOF to "abc"; show readfrom "abc"; show readfrom "nothere"; show 2;]]) report(mp:execute[[input nothere;]])
''', 'run': r'''
for i,f in ipairs{function(s) print("script",s) return s end,function(s) return "show 3; "..s.."; show" end,function() end,function() return 12 end,function() return 1.5 end,function() return true end,function() return "a\nb" end,function() return "a\0b" end,function() error"bad" end,function() error{} end,function() return {} end,
  function() return "(" end,function() return "" end,function() return "runscript(\"y\")" end and function(s) if s=="y" then return "7" end return "runscript(\"y\")" end,function() return "abc%def" end,function() return ("x"):rep(3000) end} do
  for ext=0,1 do print(i,ext) local mp=mplib.new{run_script=f,extensions=ext} report(mp:execute[[show runscript("1+2"); show 4; runscript("x=5"); runscript(3); runscript(""); show runscript("abc") & "x";
show runscript "2 fi" ; def a= runscript("a1") enddef; show a; show 9;]]) report(mp:finish()) end end
''', 'nested': r'''
local mp,other other=mplib.new{} other:execute"input plain;"
mp=mplib.new{interaction="scroll",run_script=function(s) if s=="n" then local r=other:execute("beginfig(3); draw (1,1)--(2,2); endfig; x=5; show runscript(\"p\");") print(r.status,r.term) print(r.fig[1]:postscript()) return tostring(other:get_numeric"x") elseif s=="p" then print("deep",mp:get_numeric"y",mp:get_string"s",show(mp:get_path"p"),show(mp:statistics())) return "11" elseif s=="v" then return "" .. mp:get_numeric"y" elseif s=="w" then io.write"in script\n" tex.print"x" texio.write_nl"hello" return "8" end end}
mp:execute"input plain;" report(mp:execute[[numeric y; y=17; string s; s="str"; path p; p=(1,2)--(3,4); show runscript("v"); show runscript("n"); show runscript("w"); show 5;]]) report(other:finish()) report(mp:finish())
''', 'text': r'''
for i,f in ipairs{function(s,m) print("text["..s.."]",m) return "nullpicture" end,function(s) return "(1,2)" end,function() end,function() error"bad" end,function() error{} end,function() return 3 end,function(s,m) return m==0 and "image(draw origin)" or "show 1" end} do for mode=0,4 do for ext=0,1 do for e=0,1 do print(i,mode,ext,e)
  mplib.new{script_error=e==1 and function(...) print("error",...) if i==5 then error"again" end end or nil} if e==0 then debug.getregistry()["mplib.script_error"]=nil end
  local mp=mplib.new{make_text=f,extensions=ext} mp:execute"input plain;" report(mp:execute("texscriptmode:="..mode..[[; show btex  a b  etex; show btex
 one
   two etexx etex etex; verbatimtex \def\x{} etex; show 4; verbatimtex
 a
  b
 etex; show maketext("abc"); maketext(3); show btex etex; show btexetex; show btex{}etex; beginfig(1); draw btex $x$ etex; endfig; show 5;]])) report(mp:execute[[show btex abc]]) report(mp:execute[[show 7;]]) report(mp:finish()) end end end end
'''}

ENDS = ['show', 'show 1', 'show 1;', 'show "abc', 'if true:', 'if true: show 1;', 'fi', 'for i=1 upto 3:', 'for i=1 upto 3: show i;', 'begingroup', 'begingroup show 1;', 'def a=', 'def a=show 1;', 'def a(expr b)=show b enddef; a(', 'def a(expr b)=show b enddef; a(3', 'def a(text b)=show b enddef; a(3',
        'beginfig(1); draw', 'beginfig(1); draw origin;', '', ' ', ';', '%', 'x', 'x=', 'x=(', 'input x', 'input', 'message "a"', 'errmessage "a"; show 3', 'errmessage "a"; show 3;', 'show readstring;', 'string s; s=readstring; show s;', 'scantokens "show 1', 'scantokens "show', 'scantokens "input x"',
        'write "x" to', 'show 1 2;', 'show 1 2', 'errorstopmode; show 1 2;', 'batchmode; show 1 2;', 'batchmode;', 'scrollmode; foo) ;', 'showstopping:=1; show 1;', 'tracingall;', 'tracingall; show 1', 'pausing:=1; show 2;\nshow 3;', 'interim linecap:=3', '\n\nshow 1;\n\nshow 2;\n\n', 'show 1;\r\nshow 2;\r', 'show 1;\tshow 2;   \n   show 3;   ', 'let a=b', 'show "\\303\\244\\351";', 'end', 'end;', 'endfor', 'enddef', 'btex a etex', 'btex a', 'verbatimtex a etex', 'verbatimtex a', 'mpxbreak', 'etex', 'randomseed:=3; show uniformdeviate 1;', 'show jobname; jobname:="x"; show jobname;', 'shipout nullpicture;', 'tracingstats:=1; show 3;', 'halt', 'show 1/0; show 1/0; show 1/0;', 'for i=1 upto 120: show 1 2; endfor', 'def a= a enddef; show 1;', 'def f = 1+f enddef; show f;', 'forever: exitif true; endfor', 'forever: exitif', 'boundarychar:=3; fontmaking:=1; charcode:=65; charwd:=4pt#;', 'everyjob x; show 1;', 'outputformat:="svg"; beginfig(1); draw origin; endfig; outputformat:="png"; beginfig(2); draw origin; endfig;', 'outputtemplate:="%j-%3c-%y.x"; beginfig(1); draw origin; endfig; filenametemplate "a%c"; beginfig(2) endfig;', 'charcode:=3.7; charwd:=4; charht:=5; chardp:=6; charic:=7; shipout nullpicture;']

RENDER = r'''
local mp=mplib.new{find_file=find,interaction="scroll",math_mode=SYSTEM} LOG=false mp:execute"input plain;" local r=mp:execute(TEXT) report(r)
for i,f in ipairs(r.fig or {}) do
  print(f:svg()) for p=-1,3 do for c=-1,2 do print("ps",i,p,c) print(f:postscript(p,c)) end end print(#f:svg())
  local b=mp:execute("prologues:=2; hppp:=vppp:=.5; mpprocset:=1; outputtemplate:=\"%c.zzz\";") print(b.term) print(f:postscript()) mp:execute"prologues:=0; hppp:=vppp:=1; mpprocset:=0; outputtemplate:=\"\";"
  figure(f) print("empty",f:postscript()) end
report(mp:finish())
'''

PATHS = r'''
local mp=mplib.new{math_mode=SYSTEM,interaction="scroll"} mp:execute"input plain;"
local n=0 local function go(t,cycle) n=n+1 print(n,mp:solve_path(t,cycle)) print(show(t)) end
local function p(x,y,t) t=t or {} t.x_coord=x t.y_coord=y return t end
for _,c in ipairs{false,true} do
  go({p(0,0)},c) go({p(0,0),p(10,10)},c) go({p(0,0),p(10,10),p(20,0)},c) go({p(0,0),p(10,20),p(20,-5),p(0,0)},c) go({p(0,0,{right_curl=2}),p(10,10),p(20,0,{left_curl=.3})},c)
  go({p(0,0,{direction_x=0,direction_y=1}),p(10,10),p(20,0,{direction_x=1,direction_y=0})},c) go({p(0,0),p(10,10,{left_tension=2,right_tension=1.5}),p(20,0)},c) go({p(0,0),p(10,10,{left_tension=-2,right_tension=-1.5}),p(20,0,{left_tension=3})},c)
  go({p(0,0),p(10,10,{left_x=5,left_y=5,right_x=12,right_y=13}),p(20,0)},c) go({p(0,0,{right_x=1,right_y=2}),p(10,10,{left_x=5,left_y=5}),p(20,0)},c) go({p(0,0),p(10,10,{left_curl=1}),p(20,0)},c) go({p(0,0),p(10,10,{right_curl=1}),p(20,0)},c) go({p(0,0),p(10,10,{direction_x=1,direction_y=1}),p(20,0),p(30,-7,{direction_x=0,direction_y=0})},c)
  go({p(0,0,{left_tension=2,left_curl=1}),p(1,1)},c) go({p(0,0,{right_tension=2,right_curl=1}),p(1,1)},c) go({p(0,0,{left_x=2,left_y=1,left_curl=1}),p(1,1)},c) go({p(0,0),p(1,1,{right_x=2,right_curl=1})},c) go({p(0,0),p(1,1,{right_x=2})},c) go({p(0,0),p(1,1,{left_x=2})},c) go({p(0,0),p(1,1,{direction_x=2})},c)
  go({p(0,0),p(1,1,{left_tension=.5})},c) go({p(0,0),p(1,1,{right_tension=5000})},c) go({p(0,0),p(1,1,{left_curl=5000})},c) go({p(0,0),p(1,1,{right_curl=-5000})},c) go({p(0,0),p(1,1,{direction_x=5000,direction_y=1})},c) go({p(0,0),p(1,1,{left_x=50000,left_y=1})},c) go({p(0,0),p(1e9,1)},c) go({p(0,0),p("5","6",{left_curl="1"})},c)
  go({p(0,0),{x_coord=1}},c) go({p(0,0),{y_coord=1}},c) go({p(0,0),3},c) go({p(0,0),p(1,"x")},c) go({p(1e-3,1e-4),p(100.123456,3000.5),p(-2000,.5)},c) go({p(3,3),p(3,3),p(3,3)},c)
  local t={} for i=1,40 do t[i]=p(math.sin(i)*100,math.cos(i*1.7)*50,i%5==0 and {left_tension=1+i/40,right_tension=1.2} or i%7==0 and {direction_x=i,direction_y=-3} or i%11==0 and {left_curl=i/3} or nil) end go(t,c)
end
print(show(mp:statistics())) report(mp:execute"tracingchoices:=1; path p; p=(0,0)..(1,1)..(2,0);") go({p(0,0),p(1,1),p(2,0)},false) report(mp:execute"show 1;")
'''


def quoted(text):
    b = text if isinstance(text, bytes) else text.encode()
    return '"' + ''.join('\\%03d' % c if c < 32 or c > 126 or c in b'"\\' else chr(c) for c in b) + '"'


# Lua code for \\directlua in a run without a format
INSIDE = {
    'print': r'mp=mplib.new{extensions=1,run_script=function(s) tex.sprint("\\message{<"..s..">}") tex.print("a",s) return s end} report(mp:execute"input plain; x:=runscript \"7\"; show x; runscript \"show 8;\";")',
    'runtoks': r'mp=mplib.new{extensions=1,make_text=function(s,m) if m==1 then return "" end tex.runtoks(function() tex.sprint("\\setbox3=\\hbox{\\kern"..#s.."pt}\\message{in "..s.."}") end) return "image(draw (0,0)--("..tex.box[3].width/65536 ..",0);)" end} report(mp:execute"input plain; beginfig(1); draw btex abc etex; draw btex abcdef etex shifted (0,5); endfig;",false,mp)',
    'deep': r'''mp=mplib.new{extensions=1,run_script=function(s) if s=="tex" then tex.runtoks(function() tex.sprint([[\directlua{other=mplib.new{extensions=1,run_script=function(s) tex.sprint("(",s,")") return s end} report(other:execute'input plain; beginfig(5); draw (0,0)--(1,1); endfig; show runscript "9";')}]]) end) return "3" end return s end} report(mp:execute"input plain; show runscript \"tex\"; beginfig(1); draw (0,0)--(5,runscript \"tex\"); endfig;",false,mp)''',
    'errors': r'mp=mplib.new{extensions=1,run_script=function(s) if s=="error" then error("mine") elseif s=="tex" then tex.error("a TeX error",{"help"}) elseif s=="table" then return {} end return s end} for _,s in ipairs{"error","tex","table","2"} do report(mp:execute("runscript \""..s.."\"; show 1;")) end',
    'exit': r'mp=mplib.new{extensions=1,run_script=function(s) os.exit(3) end} print"before" mp:execute"runscript \"x\";" print"after"',
    'texend': r'mp=mplib.new{extensions=1,run_script=function(s) tex.runtoks(function() tex.sprint("\\end") end) return "1" end} report(mp:execute"show runscript \"x\";")',
    'fail': r'local mp=mplib.new{} mp:execute"input plain; beginfig(1); draw (0,0)--(1,1); endfig;" mplib.new{math_mode="odd"} mplib.new{interaction="odd"}',
    'warnings': r'mp=mplib.new{} local r=mp:execute"input plain; beginfig(1); fill unitsquare; endfig;" print(sum(r.fig[1]:svg())) print(sum(r.fig[1]:png())) print(sum(r.fig[1]:postscript())) print(sum(r.fig[1]:svg()))',
    'literal': r'mp=mplib.new{} local r=mp:execute"input plain; beginfig(1); draw (0,0){up}..(9.5,3)..cycle; endfig;" for i,o in ipairs(r.fig[1]:objects()) do local n=node.new("whatsit","special") n.data=show(o.path):sub(1,300) local b=node.hpack(n) node.write(b) end',
    'solve': r'local mp=mplib.new{} mp:execute"input plain;" local t={{x_coord=0,y_coord=0},{x_coord=5,y_coord=9},{x_coord=20,y_coord=0}} print(mp:solve_path(t,true),show(t)) t={{x_coord=0,y_coord=0},{x_coord=10,y_coord=10,left_x=5,left_y=5,right_x=12,right_y=13},{x_coord=20,y_coord=0}} print(mp:solve_path(t,false)) report(mp:execute"show 1;")',
    'left': r'for i=1,30 do local mp=mplib.new{} mp:execute"input plain; beginfig(1); draw origin; endfig;" if i%3==0 then mp:finish() elseif i%3==1 then _G["mp"..i]=mp end end collectgarbage() print"done"',
}


IN_TEX = '''\\catcode`{=1 \\catcode`}=2 \\catcode`#=12 \\catcode`\\~=12 \\catcode`\\%=12 \\catcode`_=12 \\catcode`^=12\n\\directlua{dofile"start.lua" LOG=true dofile"code.lua"}\\message{after}\\shipout\\hbox{\\copy3 x}\\end\n'''


def cases():
    for name, code in CALLS.items():
        yield 'calls-' + name, {}, code
    for name, code in SCRIPTS.items():
        yield 'scripts-' + name, {'x.mp': 'show "in x";\nshow 1;\n'}, code
    for way in ('', 'batch', 'nonstop', 'scroll', 'errorstop'):
        for after in ('', 'show 77;'):
            code = ''.join('do local mp=mplib.new{find_file=find,%s} mp:execute"input plain;" LOG=true print(%s) report(mp:execute(%s)) %s report(mp:finish(),true) LOG=false end\n' % ('interaction="%s"' % way if way else '', quoted('--- ' + e), quoted(e), 'report(mp:execute"%s")' % after if after else '') for e in ENDS)
            yield 'ends-%s-%s' % (way or 'default', 'more' if after else 'last'), {'x.mp': 'show "in x"\n'}, code
    code = ''.join('do local mp=mplib.new{find_file=find} print(%s) report(mp:execute(%s)) report(mp:finish(),true) end\n' % (quoted('--- ' + e), quoted(e)) for e in ENDS)
    yield 'ends-ini', {'x.mp': 'show "in x"\n'}, code
    for name, code in INSIDE.items():
        for engine in ('luatex', 'luahbtex'):
            yield 'tex-%s-%s' % (name, engine), {'x.tex': IN_TEX, 'code.lua': code}, engine
    for system in ('scaled', 'double', 'decimal'):       # `binary` ends the release
        head = 'local SYSTEM="%s"\n' % system
        yield 'paths-' + system, {}, head + PATHS
        body = mpost.DRAWING.replace('yscaled 0 scaled 3', 'yscaled .1 scaled 3')
        if system == 'decimal':
            body = ';'.join(x for x in body.split(';') if not any(w in x for w in ('envelope', 'pensquare', 'makepen', 'penrazor', 'evenly')))
        yield 'draw-%s-drawing' % system, {}, head + 'local TEXT=%s' % quoted('beginfig(1)' + body + 'endfig;') + RENDER
        for name, text in (('pens', mpost.PENS), ('figures', mpost.FIGURES % (0, 0, '%j.%c', 0, 0)), ('parts', 'beginfig(1)' + mpost.PARTS + 'endfig;'), ('pixels', mpost.PIXELS)):
            if system in ('scaled', 'double'):
                yield 'draw-%s-%s' % (system, name), {}, head + 'local TEXT=%s' % quoted(text) + RENDER
    for name, files, args, env in mpost.cases():
        if 'x.mp' not in files or args[-1:] != ['x'] or name.startswith('option') or '-ini' in args or any('=' + x in str(args) for x in ('interval', 'binary')):
            continue
        way = next((a.split('=')[1][:-4] for a in args if a.startswith('-interaction')), 'scroll')
        system = next((a.split('=')[1] for a in args if a.startswith('-numbersystem')), 'scaled')
        text = files['x.mp'] if isinstance(files['x.mp'], bytes) else files['x.mp'].encode()
        other = {n: b for n, b in files.items() if n != 'x.mp' and b is not None}
        start = 'LOG=true local mp=mplib.new{find_file=find,interaction="%s",math_mode="%s",extensions=1,make_text=function(s,m) print("text",s,m) return m==0 and "(\\"x\\" infont \\"cmr10\\")" or "" end,run_script=function(s) return s end}\nreport(mp:execute"input plain;",true)\n' % (way, system)
        yield 'whole-' + name, other, start + 'report(mp:execute(%s),true,mp) report(mp:finish(),true)\n' % quoted(text)
        yield 'parts-' + name, other, start + ''.join('report(mp:execute(%s),false,mp)\n' % quoted(l) for l in text.split(b'\n') if l) + 'report(mp:finish(),true)\n'


def run(bin_dir, files, code):
    with tempfile.TemporaryDirectory() as d:
        d = os.path.realpath(d)
        inside = 'x.tex' in files
        for n, b in dict(files, **({'start.lua': START.replace('kpse.set_program_name"mpost"', '')} if inside else {'x.lua': START + code})).items():
            os.makedirs(os.path.dirname(os.path.join(d, n)), exist_ok=True)
            with open(os.path.join(d, n), 'wb') as f:
                f.write(b if isinstance(b, bytes) else b.encode())
        # the other allocator of macOS gives longer addresses, and lines that show them break elsewhere
        env = dict(os.environ, **luatex.ENV, MallocNanoZone='0', PATH=bin_dir + ':' + os.path.join(luatex.BIN, 'universal-darwin') + ':/usr/bin:/bin', TZ='UTC')
        try:
            r = subprocess.run(luatex.command(bin_dir, code) + ['-ini', '-interaction=scrollmode', 'x.tex'] if inside else luatex.command(bin_dir, 'luatex') + ['--luaonly', 'x.lua'], cwd=d, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120, preexec_fn=luatex.limit)
        except subprocess.TimeoutExpired:
            return 'timeout', b''
        made = b''
        for base, _, names in os.walk(d):
            for n in sorted(names):
                p = os.path.join(base, n)
                if os.path.relpath(p, d) not in files and n not in ('x.lua', 'start.lua'):
                    with open(p, 'rb') as f:
                        made += b'\n== %s ==\n' % os.path.relpath(p, d).encode() + f.read()
        # get_number is another name of get_numeric; which one an error gives depends on the addresses of the release
        return r.returncode, re.sub(rb"0x[0-9a-f]{6,}|(?<='mplib\.get_)number(?=')", lambda m: b'PTR' if m[0][:1] == b'0' else b'numeric', mpost.mask(r.stdout + r.stderr + made, b'9,10' if luatex.LUAJIT else b'9')).replace(d.encode(), b'WORK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--bin', default='new')
    ap.add_argument('--lines', type=int, default=6)
    ap.add_argument('--width', type=int, default=200)
    ap.add_argument('-j', type=int, default=8)
    luatex.engine_option(ap)
    a = ap.parse_args()
    luatex.use_engine(a.engine)
    mine, release = os.path.join(luatex.BIN, a.bin), luatex.RELEASE
    todo = [c for c in cases() if a.k in c[0]]
    bad = crashed = 0
    with ThreadPoolExecutor(a.j) as pool:
        for (name, _, _), (want, got) in zip(todo, pool.map(lambda c: (run(release, *c[1:]), run(mine, *c[1:])), todo)):
            if want[0] == 'timeout' or want[0] < 0 or want[0] == 1 and b'input stack overflow\n' in want[1]:
                crashed += 1
                # as far as the release came
                k = want[1].find(b'input stack overflow\n') if want[0] == 1 else want[1].rfind(b'\n') + 1
                if got[0] != 'timeout' and got[0] >= 0 and got[1][:k] == want[1][:k]:
                    continue
            if want != got:
                bad += 1
                print('DIFF %s (%s, %s)' % (name, want[0], got[0]))
                w, g = want[1].split(b'\n'), got[1].split(b'\n')
                n = 0
                for i in range(max(len(w), len(g))):
                    x, y = (w[i:i + 1] or [b'-'])[0], (g[i:i + 1] or [b'-'])[0]
                    if x != y:
                        n += 1
                        if a.v or n <= a.lines:
                            at = next((k for k in range(min(len(x), len(y))) if x[k] != y[k]), min(len(x), len(y)))
                            s = max(0, at - 60)
                            print('  %d: %s\n  %s  %s' % (i + 1, x[s:s + a.width].decode('latin-1'), ' ' * len(str(i + 1)), y[s:s + a.width].decode('latin-1')))
                print('  %d lines of %d' % (n, len(w)))
    print('%d cases, %d differ%s' % (len(todo), bad, ', the release fails in %d' % crashed if crashed else ''))
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
