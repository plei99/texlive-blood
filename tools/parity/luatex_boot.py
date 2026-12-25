"""Scripts for luatex.py that start TeX themselves with `tex.initialize`, and documents that ask which nodes are in use."""

HELPERS = r'''
local function show(v, d)
  if type(v) ~= "table" then return type(v) == "string" and string.format("%q", v) or (type(v) == "number" or type(v) == "boolean") and tostring(v) or type(v) end
  if d > 4 then return "{...}" end
  local keys, out = {}, {}
  for k in pairs(v) do keys[#keys + 1] = k end
  table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
  for i, k in ipairs(keys) do out[i] = tostring(k) .. "=" .. show(v[k], d + 1) end
  return "{" .. table.concat(out, ",") .. "}"
end
function say(...) local t = table.pack(...) for i = 1, t.n do t[i] = show(t[i], 0) end print(table.concat(t, " ")) io.stdout:flush() end
function try(f, ...) say(pcall(f, ...)) end
function names(t) local k = {} for n in pairs(t) do k[#k + 1] = tostring(n) end table.sort(k) return table.concat(k, " ") end
function lib(n) return package.loaded[n] end
'''

# What a script may do before TeX is there, and after. Not `tex.run`, an error or a scanner: the original's input is not set up then,
# and it shows and reads what happens to be there. Without `tex.finish` the file it leaves for the pages is a part of one.
USES = {
    'nothing': '',
    'names': 'say(names(tex)) for _,n in ipairs{"tex","token","node","pdf","font","lang","status","texio","callback","lua","kpse","img","vf","mplib"} do say(n,_G[n] and names(_G[n]),lib(n) and #names(lib(n))) end',
    'registers': 'local t=lib("tex") for _,k in ipairs{"count","dimen","skip","toks","box","attribute","catcode","lccode"} do try(function() return t[k][65] end) end try(function() t.count[1]=5 t.dimen[2]="3pt" t.toks[3]="abc" return t.count[1],t.dimen[2],t.toks[3] end)',
    'parameters': 'local t=lib("tex") for _,k in ipairs{"hsize","tolerance","mag","maxdeadcycles","endlinechar","escapechar","nullfont","year","jobname","fontname","outputmode","tabskip","everypar","interactionmode"} do try(function() return t[k] end) end',
    'set': 'local t=lib("tex") for _,x in ipairs{{"hsize",65536},{"tolerance",5},{"everypar","a b"}} do try(function() t[x[1]]=x[2] return t[x[1]] end) end try(t.setcount,"global",7,8) try(t.getcount,7)',
    'primitives': 'local t=lib("tex") try(function() return #t.extraprimitives() end) try(t.enableprimitives,"x",{"message","Uroot"}) try(t.primitives) try(t.hashtokens) try(t.definefont,"abc",0)',
    'nodes': 'local n=lib("node") try(function() local a=n.new("glyph") a.char=65 local g=n.new("glue") g.width=65536 a.next=g local h=n.hpack(a) return n.type(h.id),h.width,h.height,n.count(12,h) end) try(function() return n.usedlist() end) try(function() local a=n.new("rule") n.free(a) return 1 end)',
    'tokens': 'local t=lib("token") try(function() local k=t.create("relax") return k.cmdname,k.csname,k.command,k.expandable,k.active,k.protected end) try(function() local k=t.create("nosuch") return k.cmdname end) try(function() return t.create(65).cmdname end) try(t.command_id,"relax") try(function() return #t.biggest_char() end)',
    'macros': 'local t=lib("token") try(t.set_macro,"abc","d e f") try(t.get_macro,"abc") try(t.set_char,"xx",65) try(function() return t.create("xx").mode end)',
    'fonts': 'local f=lib("font") try(f.current) try(f.max) try(function() return f.nextid() end) try(function() return f.define{name="x",size=655360,characters={[65]={width=65536}}} end) try(function() return f.getfont(1) end) try(function() for i,x in f.each() do say(i,x) end end) try(f.id,"tenrm")',
    'tfm': 'local f=lib("font") try(function() local t=f.read_tfm("cmr10",655360) return t.name,t.size,t.characters[65].width end) try(function() return f.define(f.read_tfm("cmr10",655360)) end)',
    'language': 'local l=lib("lang") try(function() local x=l.new() l.patterns(x,"a1b") return l.id(x),l.patterns(x) end)',
    'status': 'local s=lib("status") for _,k in ipairs{"banner","filename","inputid","linenumber","output_active","ini_version","log_name","luabytecodes","luatex_engine","total_pages","output_file_name","cs_count","font_ptr","hash_size","max_strings","nest_size","shell_escape","safer_option","kpse_used","format_id"} do say(k,pcall(function() return s[k] end)) end',
    'pdf': 'local p=lib("pdf") try(p.getcompresslevel) try(p.setcompresslevel,3) try(p.getcompresslevel) try(p.immediateobj,"<< >>") try(p.getmaxobjnum) try(p.getpos)',
    'texio': 'local t=lib("texio") try(t.write,"a") try(t.write_nl,"b") try(t.write,"log","c") try(t.write_nl,"term and log","d") try(t.write_nl,"term","e") print() try(t.setescape,false) try(t.closeinput)',
    'callbacks': 'local c=lib("callback") try(c.register,"start_run",function() print("start") end) try(c.register,"stop_run",function() print("stop") end) try(c.register,"nosuch",print) try(c.find,"start_run") try(c.find,"nosuch") try(function() return #names(c.list()) end)',
    'convert': 'local t=lib("tex") try(t.sp,"1in") try(t.sp,"3em") try(t.round,1.5) try(t.scale,5,2) try(t.number,15) try(t.romannumeral,15) try(t.fontidentifier,0) try(t.badness,5,7) try(t.uniform_rand,0)',
    'math': 'local t=lib("tex") try(t.getmath,"quad","text") try(t.setmath,"quad","text",5) try(t.getmath,"quad","text") try(t.getmathcode,65) try(t.getdelcode,65)',
    'mplib': 'local m=lib("mplib") try(function() local x=m.new{ini_version=true} local r=x:execute("message \\"hi\\"; numeric a; a=5; show a;") return r.status,r.term end)',
    'linebreak': 'local t,n=lib("tex"),lib("node") try(function() local h,l for i=1,30 do local a=n.new("rule") a.width=65536*7 a.height=5 a.depth=0 local g=n.new("glue") g.width=65536*3 g.stretch=65536 a.next=g if l then l.next=a else h=a end l=g end local p=n.new("penalty") p.penalty=10000 l.next=p local g=n.new("glue",15) g.stretch=65536 g.stretch_order=2 p.next=g local r=t.linebreak(h,{hsize=65536*60,tolerance=9999,emergencystretch=0}) local c=0 for x in n.traverse(r) do c=c+1 say(n.type(x.id),x.width) end return c end)',
    'job': 'try(function() return lib("tex").jobname end) try(function() return lib("status").log_name end) try(lib("tex").openout) try(lib("lua").getcodepage) try(function() return lib("lua").name[1] end)',
    'image': 'texconfig.texlua_img=true local i=lib("img") try(function() local x=i.new{filename="a.jpg"} i.scan(x) return x.xsize,x.ysize,x.width,x.objnum end) try(function() return i.immediatewrite{filename="a.jpg"}.objnum end)',
    'image-refused': 'local i=lib("img") try(function() local x=i.new{filename="a.jpg"} return x.filename end) try(function() local x=i.scan{filename="a.jpg"} return x.xsize end)',
    'print': 'texconfig.texlua_img=true try(lib("pdf").immediateobj,"<< >>") try(lib("pdf").print,"a")',
    'shipout': 'local t,n=lib("tex"),lib("node") try(function() local a=n.new("rule") a.width=65536*7 a.height=65536*5 a.depth=0 t.box[0]=n.hpack(a) t.shipout(0) return lib("status").total_pages end)',
}
# without a name for kpathsea the original ends by an assertion as soon as it looks for a file
NAMED = 'kpse.set_program_name("luatex") '
STARTS = [
    ('none', ''), ('ini', NAMED + 'say(tex.initialize())'), ('fmt', NAMED + 'say(tex.initialize("dviluatex.fmt"))'), ('pdf', NAMED + 'say(tex.initialize("luatex"))'),
]
# whole scripts
SCRIPTS = {
    'missing': 'say(tex.initialize("nosuchformat"))', 'number': 'try(tex.initialize,5)', 'table': 'try(tex.initialize,{})', 'nil': 'try(tex.initialize,nil)', 'empty': 'try(tex.initialize,"")',
    'no-format': 'local f=io.open("bad.fmt","wb") f:write("no format at all") f:close() try(tex.initialize,"bad.fmt")',
    'run-first': 'try(tex.run)', 'finish-first': 'try(tex.finish)',
    'finish': 'say(tex.initialize("dviluatex.fmt")) try(tex.finish) say("after")', 'finish-ini': 'say(tex.initialize()) try(tex.finish) say("after")',
    'twice': 'say(tex.initialize()) say(tex.initialize()) lib("tex").count[1]=5 say(lib("tex").count[1])',
    'texconfig': 'texconfig.max_print_line=30 texconfig.hash_extra=7 texconfig.init=function() print("init") end say(tex.initialize("dviluatex.fmt")) say(lib("status").hash_extra)',
    'find-format': 'lib("callback").register("find_format_file",function(n) print("asked",n) return n end) say(tex.initialize("odd"))',
    'arguments': 'say(arg) say(...)', 'error': 'error("wrong")', 'error-table': 'error({})', 'syntax': 'this is no lua', 'exit': 'tex.initialize() os.exit(5)', 'exit-late': 'tex.initialize() os.setexitcode(3)',
}

USED_HEAD = r'''
local out = function(s) texio.write_nl("log", s) end
function used(what)
  local list, n = node.usedlist(), 0
  local counts, lines = {}, {}
  for x in node.traverse(list) do
    n = n + 1
    local name = node.type(x.id) .. ":" .. tostring(x.subtype)
    counts[name] = (counts[name] or 0) + 1
    lines[#lines + 1] = name .. (x.id == node.id("glyph") and "=" .. x.char or "") .. (x.width and " " .. tostring(x.width) or "")
  end
  out(what .. " " .. n) for i = 1, #lines, 8 do out(table.concat(lines, ", ", i, math.min(#lines, i + 7))) end
  node.flush_list(list)
end
function direct(what)
  local d, n = node.direct.usedlist(), 0
  while d do n = n + 1 out(what .. " " .. node.direct.getid(d) .. " " .. tostring(node.direct.getsubtype(d))) d = node.direct.getnext(d) end
end
'''
USED = {
    'empty': r'\directlua{used("empty")}', 'made': r'\directlua{local a=node.new("glyph") a.char=65 a.font=1 local g=node.new("glue") g.width=5 a.next=g used("two") node.free(a) used("one") node.free(g) used("none")}',
    'boxes': r'\setbox0\hbox{abc \hbox{x}\vrule\kern3pt\hskip3pt plus 5fil}\setbox1\vbox{\hbox{a}\vskip2pt}\directlua{used("boxes") used("again")}\setbox0\box1 \directlua{used("less")}',
    'marks': r'\setbox0\vbox{\mark{a}\insert100{\hbox{x}}\vadjust{\hbox{y}}\write5{a}\special{b}}\directlua{used("all")}', 'discs': r'\setbox0\hbox{a\discretionary{b}{c}{d}e\-f fi}\directlua{used("discs")}',
    'math': r'\setbox0\hbox{$a_b^c\over\sqrt d$}\directlua{used("math")}$x^2\directlua{used("inside")}$', 'direct': r'\setbox0\hbox{ab}\directlua{direct("d")}', 'attributes': r'\attribute1=5 \setbox0\hbox{ab\attribute2=7 c}\directlua{used("attributes")}',
    'page': r'Some words on the page. \par More of them.\par\directlua{used("page")}\vfill\eject\directlua{used("next")}', 'freed': r'\directlua{local t={} for i=1,20 do t[i]=node.new(i%2==0 and "glue" or "kern") end for i=1,20,3 do node.free(t[i]) end used("some") for i=1,3 do node.new("penalty") end used("more")}',
    'dir': r'\setbox0\hbox dir TRT{a\textdir TLT b}\directlua{used("dir")}', 'glue': r'\skip1=1pt plus 2pt \setbox0\hbox{\hskip\skip1 \leaders\hrule\hfill}\directlua{used("glue")}',
}

# Names beyond the room for them, given as `hash_extra`, and other sizes from the command line. Not many open files: the original keeps
# them open and may have 256 or 512, ours reads each at once.
MANY = r'\catcode`\{1 \catcode`\}2 \catcode`\#6 \def\many#1{\expandafter\let\csname n\number\count1\endcsname\relax\advance\count1 1 \ifnum\count1<#1 \expandafter\many\else\expandafter\stop\fi{#1}}\def\stop#1{}'
ASKED = r'\directlua{tex.enableprimitives("",{"directlua"})}\directlua{texio.write_nl("log",status.cs_count.." "..status.hash_extra.." "..status.hash_size.." "..status.max_strings)}'
DEEP = {
    'param_size': r'\def\a#1{\a{#1}#1}\a x', 'nest_size': r'\def\a{\hbox\bgroup\a}\a', 'save_size': r'\def\a{\begingroup\count1=1 \a}\a', 'stack_size': r'\def\a{\a x}\a',
    'expand_depth': r'\def\a{\number\number\a}\a', 'max_in_open': r'\input x.tex', 'max_strings': r'\many{30000}', 'buf_size': r'\many{50}', 'pool_size': r'\many{50}', 'error_line': r'\nosuch\many{5}', 'half_error_line': r'\nosuch\many{5}',
}

# What a function given to `tex.runtoks` does; an error goes through TeX to who called it. In a coroutine the original leaves that as
# well and ends the whole chunk. An error where TeX looks for a number, asked for by a `tex.print` before, gives one message more in ours.
RUN = {
    'error': 'tex.runtoks(function() error("x") end) note("after")', 'arguments': 'tex.runtoks(function(...) note(select("#",...),...) end)', 'register': r'tex.toks[0]="\\directlua{error(5)}" tex.runtoks(0) note("after")',
    'two': 'tex.runtoks(function() tex.runtoks(function() error("x") end) end)', 'caught': r'note(pcall(tex.runtoks,function() error("x") end)) tex.runtoks(function() tex.print("\\relax") end) tex.print("\\kern3pt")',
    'prints': r'tex.print("\\kern3pt") note(pcall(tex.runtoks,function() tex.print("\\kern9pt") error{} end)) tex.print("\\kern4pt")', 'before': r'tex.print("\\count1=") tex.runtoks(function() tex.print("9") end)',
    'deep': 'n=0 function f() n=n+1 tex.runtoks(f) end f()', 'deep-caught': 'n=0 function f() n=n+1 pcall(tex.runtoks,f) end f() note(n)',
    'often': 'for i=1,3000 do pcall(tex.runtoks,function() error(i) end) end note("end")', 'often-end': 'for i=1,12000 do pcall(tex.runtoks,function() error(i) end) end note("end")', 'thread': 'note(coroutine.wrap(function() tex.runtoks(function() note("in") end) return 5 end)())',
    'register-more': r'tex.toks[0]="\\hbox{a}\\count1=5 " tex.runtoks(0) note(tex.count[1]) tex.runtoks(0,true,true) note(tex.count[1]) note(pcall(tex.runtoks,"x")) note(pcall(tex.runtoks,-1)) note(pcall(tex.runtoks))',
    'quit': r'tex.runtoks(function() tex.quittoks() end) tex.toks[0]="\\directlua{tex.quittoks()}\\count1=7 " tex.runtoks(0) note(tex.count[1])', 'box': r'tex.runtoks(function() tex.print("\\setbox1\\hbox{a\\directlua{error(1)}b}") end) note(tex.box[1] and tex.box[1].width)',
    'traceless': 'debug.traceback=nil tex.runtoks(function() error("x") end)', 'exit': 'tex.runtoks(function() os.exit(3) end)', 'handler': 'debug.traceback=function(m,n) note(m,n) return "own" end error("x")', 'handler-fails': 'debug.traceback=function() error("y") end error("x")', 'no-debug': 'debug=nil error("x")',
    'handler-callback': 'callback.register("hpack_filter",function() error("x") end) debug.traceback=function() error("y") end tex.print("\\\\hbox{a b}")', 'end': r'tex.runtoks(function() tex.print("\\end") end)',
}


def made(jpeg):
    for name in sorted(RUN):
        for kind, mode in ('dvi', 0), ('pdf', 1):
            yield 'run-%s-%s' % (name, kind), {'x.tex': r'\outputmode=%d \directlua{function note(...) local t=table.pack(...) for i=1,t.n do t[i]=tostring(t[i]):gsub("0x.*","ADDRESS") end texio.write_nl("log",table.concat(t," ")) end}'
                r'\tracingnesting3 \directlua{%s}\relax\kern1pt\end' % (mode, RUN[name].replace('\\\\', r'\string\\').replace('#', r'\string#')) + '\n'}, [['-interaction=nonstopmode', 'x.tex']]
    for extra, count in (0, 100), (0, 66000), (10, 66000), (1000, 66000), (1000, 70000), (2000000, 70000), (2097152, 70000), (-1, 100), ('x', 100):
        yield 'hash-%s-%s' % (extra, count), {'x.tex': MANY + r'\count1=0 \many{%s}' % count + ASKED + r'\end' + '\n'}, [['-ini', '--cnf-line=hash_extra=%s' % extra, '-interaction=nonstopmode', 'x.tex']]
    for before, after, count in (1000, 0, 66000), (1000, 100, 66000), (1000, 5000, 66000), (0, 0, 100), (0, 20, 100), (100, 0, 100):
        yield 'hash-format-%s-%s-%s' % (before, after, count), {'f.tex': MANY + r'\count1=0 \many{%s}\dump' % count + '\n', 'x.tex': r'\count1=66000 \many{66800}\message{\meaning\count}' + ASKED + r'\many{70000}\end' + '\n'}, [
            ['-ini', '--cnf-line=hash_extra=%s' % before, '-interaction=nonstopmode', 'f.tex'], ['-fmt=f', '--cnf-line=hash_extra=%s' % after, '-interaction=nonstopmode', 'x.tex']]
    for name in sorted(DEEP):
        for size in (0, 60, 100) if name == 'max_in_open' else (0, 60, 100, 1000, 20000):
            yield 'size-%s-%s' % (name, size), {'x.tex': MANY + r'\count1=0 ' + DEEP[name] + ASKED + r'\end' + '\n'}, [['-ini', '--cnf-line=%s=%s' % (name, size), '-interaction=nonstopmode', 'x.tex']]
    for start, first in STARTS:
        for use in sorted(USES):
            if start == 'none' and use in ('linebreak', 'shipout', 'image', 'image-refused', 'print'):
                continue
            yield 'boot-%s-%s' % (start, use), {'x.lua': 'dofile("h.lua") %s %s%s' % (first, USES[use], ' try(tex.finish)' if use in ('shipout', 'image', 'print') else ''), 'h.lua': HELPERS, 'a.jpg': jpeg}, [['--luaonly', 'x.lua']]
    for name in sorted(SCRIPTS):
        yield 'boot-' + name, {'x.lua': 'dofile("h.lua") ' + NAMED + SCRIPTS[name] if name != 'syntax' else SCRIPTS[name], 'h.lua': HELPERS, 'y.tex': '\\message{in y}\n'}, [['--luaonly', 'x.lua', 'one', '--two', '3']]
    for name in sorted(USED):
        for kind, mode in ('dvi', 0), ('pdf', 1):
            yield 'used-%s-%s' % (name, kind), {'h.lua': USED_HEAD, 'x.tex': r'\outputmode=%d \directlua{dofile("h.lua")}%s\end' % (mode, USED[name]) + '\n'}, [['-interaction=nonstopmode', 'x.tex']]


def cases(jpeg):
    for name, files, args in made(jpeg):
        yield name, files, args, b''
