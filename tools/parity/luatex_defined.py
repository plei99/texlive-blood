"""Documents for luatex.py with fonts that Lua code makes: virtual ones with every kind of command, fonts within fonts, the callback `define_font`, and tables with odd fields."""
import random

HELPERS = r'''
local function show(v, d)
  if type(v) ~= "table" then return type(v) == "string" and string.format("%q", v) or type(v) == "number" and tostring(v) or type(v) == "boolean" and tostring(v) or type(v) end
  if d > 7 then return "{...}" end
  local keys, out = {}, {}
  for k in pairs(v) do keys[#keys + 1] = k end
  table.sort(keys, function(a, b) if type(a) ~= type(b) then return type(a) < type(b) end if type(a) == "number" then return a < b end return tostring(a) < tostring(b) end)
  for i, k in ipairs(keys) do out[i] = tostring(k) .. "=" .. show(v[k], d + 1) end
  return "{" .. table.concat(out, ",") .. "}"
end
function say(...) local t = table.pack(...) for i = 1, t.n do t[i] = show(t[i], 0) end texio.write_nl("log", table.concat(t, " ")) end
function try(f, ...) say(pcall(f, ...)) end
function tfm(name, size, more) local f = font.read_tfm(name, size or 655360) for k, v in pairs(more or {}) do f[k] = v end return f end
function merge(a, b) for k, v in pairs(b) do a[k] = v end return a end
-- a virtual font: its characters are a, b, ... with these commands, and then those of cmr10
function virtual(list, more)
  local f = merge(tfm("cmr10"), {name = "virt", type = "virtual", fonts = {{name = "cmr10", size = 655360}, {name = "cmbx10", size = 327680}, {name = "cmti10", size = 786432}}})
  for c, x in pairs(f.characters) do if type(c) == "number" then x.commands = {{"char", c}} x.ligatures = nil x.kerns = nil end end
  for i, x in ipairs(list) do f.characters[96 + i].commands = x end
  return merge(f, more or {})
end
function use(cs, f)
  local good, id = pcall(font.define, f)
  if not good then say("not made", id) return end
  tex.definefont(cs, id)
  return id
end
function look(id) say("font", id, font.frozen(id)) say(font.getcopy(id)) say(font.getparameters(id)) end
'''

START = r'''\directlua{tex.enableprimitives("",tex.extraprimitives())}\directlua{dofile("h.lua")}\hsize200pt \hbadness10000 \showboxdepth=10 \showboxbreadth=100
\pdfvariable compresslevel0 \pdfvariable objcompresslevel0
\def\w{Some words of text that fill a few lines of a paragraph. }
\font\V=cmr10 \nullfont \directlua{dofile("x.lua")}\tracingonline0
'''

# one command, or several, for the character "a"; an empty text for "special" or "pdf" makes the original read or write beyond its memory
STEPS = r'''
{"char",97}
{"char","98"}
{"char",97.6}
{"char",-1}
{"char",1000}
{"char"}
{"char",{}}
{"char",98,99}
{"font",2},{"char",97},{"font",3},{"char",97},{"font",1},{"char",97}
{"font",0},{"char",98}
{"font",4},{"char",98}
{"font",99},{"char",98}
{"font",-1},{"char",98}
{"font",-1}
{"font"},{"char",98}
{"font","2"},{"char",98}
{"font",2}
{"slot",2,98}
{"slot",0,98}
{"slot",3,98},{"char",98}
{"slot",9,98}
{"slot",2}
{"slot",-1,98}
{"slot"}
{"slot","2","98"}
{"comment","anything"},{"char",97}
{"nop"},{"nop",5},{"char",97}
{"push"},{"char",97},{"pop"},{"char",98}
{"push"},{"right",65536},{"push"},{"down",99999},{"char",97},{"pop"},{"char",98},{"pop"},{"char",99}
{"push"},{"char",97}
{"pop"}
{"char",97},{"pop"},{"char",97}
{"push"},{"pop"},{"pop"}
{"right",65536},{"char",97},{"right",-300000},{"char",98}
{"right",123456.7},{"char",97}
{"right",2^31},{"char",97}
{"right",16*655360*1.5},{"char",97}
{"right",-16*655360*1.5},{"char",97}
{"right"},{"char",97}
{"right","65536"},{"char",97}
{"right","3pt"},{"char",97}
{"down",65536},{"char",97},{"down",-300000},{"char",98}
{"down",1},{"char",97},{"down",2},{"char",97},{"down",3},{"char",97},{"right",1},{"char",98}
{"rule",65536,300000}
{"rule",300000,65536},{"char",97}
{"rule",0,65536},{"char",97}
{"rule",65536,0},{"char",97}
{"rule",-65536,65536},{"char",97}
{"rule",65536,-65536},{"char",97}
{"rule",65536}
{"rule"}
{"rule","65536","65536"}
{"rule",655360*20,655360*20}
{"special","hello"},{"char",97}
{"special","pdf: 1 0 0 rg"},{"char",97},{"special","pdf:direct: 0 g"}
{"special","pdf:page: q Q"},{"special","pdf:raw: q Q"},{"special","pdf:origin: q Q"},{"special","pdf:text: 0 g"},{"special","pdf:font: 0 g"},{"special","pdf:odd: q"},{"special","PDF: x"},{"special","pdf:"}
{"special",12},{"char",97}
{"special"},{"char",97}
{"special",{}},{"char",97}
{"special",("x"):rep(400)},{"char",97}
{"special","a\0b\255"},{"char",97}
{"pdf","1 0 0 rg"},{"char",97},{"pdf","0 g"}
{"pdf","origin","% origin"},{"char",97},{"pdf","page","% page"},{"char",97},{"pdf","direct","% direct"},{"char",97},{"pdf","raw","% raw"},{"char",97},{"pdf","text","% text"},{"char",97},{"pdf","font","% font"},{"char",97}
{"pdf",0,"% 0"},{"pdf",1,"% 1"},{"pdf",2,"% 2"},{"pdf",3,"% 3"},{"pdf",4,"% 4"},{"pdf",5,"% 5"},{"pdf",6,"% 6"},{"pdf",7,"% 7"},{"pdf",-1,"% -1"}
{"pdf","odd","% odd"},{"char",97}
{"pdf","mode","origin"},{"char",97},{"pdf","mode","page"},{"char",97},{"pdf","mode","direct"},{"char",97},{"pdf","mode","raw"},{"char",97},{"pdf","mode","text"},{"char",97},{"pdf","mode","font"},{"char",97}
{"pdf","mode",0},{"char",97},{"pdf","mode",1},{"char",97},{"pdf","mode",2},{"char",97},{"pdf","mode",3},{"char",97},{"pdf","mode",9},{"char",97}
{"pdf","mode"},{"char",97}
{"pdf"},{"char",97}
{"pdf",12},{"char",97}
{"pdf",{},"x"},{"char",97}
{"pdf","page",{}},{"char",97}
{"pdf","page",12},{"char",97}
{"pdf","page","% a","more"},{"char",97}
{"node",node.hpack(node.new("glue"))}
{"node",(function() local n=node.new("glyph") n.font=1 n.char=66 return node.hpack(n) end)()},{"char",97}
{"node",(function() local n=node.new("glyph") n.font=1 n.char=66 return n end)()},{"char",97}
{"node",(function() local n=node.new("rule") n.width=65536 n.height=65536 n.depth=0 local m=node.new("kern") m.kern=99999 n.next=m return n end)()},{"char",97}
{"node",(function() local n=node.new("glyph") n.font=1 n.char=66 return node.vpack(node.hpack(n)) end)()},{"char",97}
{"node"},{"char",97}
{"node",12},{"char",97}
{"node","x"},{"char",97}
{"lua",'texio.write_nl("log","in lua")'},{"char",97}
{"lua",function(...) say("function",...) end},{"char",97}
{"lua",function(f,c) vf.char(98) vf.right(65536) vf.char(99) vf.down(65536) vf.push() vf.char(100) vf.pop() vf.char(101) end},{"char",97}
{"lua",function(f,c) vf.push() vf.right(99999) end},{"char",97}
{"lua",function(f,c) vf.pop() end},{"char",97}
{"lua",function(f,c) vf.fontid(font.id("V")) vf.char(98) vf.rule(65536,65536) vf.char(98) vf.rule(-5,5) vf.nop() vf.char(98) end},{"char",97}
{"lua",function(f,c) vf.fontid(12345) vf.char(98) end},{"char",97}
{"lua",function(f,c) vf.special("hello") vf.special("pdf:direct: q Q") vf.char(98) end},{"char",97}
{"lua",function(f,c) vf.pdf("page","% page") vf.pdf("% alone") vf.pdf("mode","page") vf.char(98) end},{"char",97}
{"lua",function(f,c) local n=node.new("glyph") n.font=1 n.char=66 vf.node(node.direct.todirect(node.hpack(n))) vf.char(98) end},{"char",97}
{"lua",function(f,c) error("wrong") end},{"char",97}
{"lua",function(f,c) vf.char("x") end},{"char",97}
{"lua",function(f,c) vf.char() end},{"char",97}
{"lua",function(f,c) for _,n in ipairs{"char","down","right","fontid","rule","node","image"} do say(n,pcall(vf[n],"x")) end end},{"char",97}
{"lua",function(f,c) pdf.print("page","% printed") pdf.literal("direct","% literal") say(pdf.getpos()) end},{"char",97}
{"lua",function(f,c) tex.sprint("abc") tex.count[1]=tex.count[1]+1 say(tex.count[1]) end},{"char",97}
{"lua","error('in text')"},{"char",97}
{"lua","this is no lua"},{"char",97}
{"lua",12},{"char",97}
{"lua"},{"char",97}
{"lua",{}},{"char",97}
{"image",{filename="a.jpg",width=655360}},{"char",97}
{"image"},{"char",97}
{"image",12},{"char",97}
{"image",{}},{"char",97}
{"scale",2},{"char",97},{"char",98}
{"push"},{"scale",.5},{"char",97},{"pop"},{"char",98}
{"scale",0},{"char",97}
{"scale"},{"char",97}
{"scale","x"},{"char",97}
{"scale",-1},{"char",97}
{"none"},{"char",97}
{"Char",97}
{},{"char",97}
{5},{"char",97}
{{}},{"char",97}
{true}
"char",{"char",97}
5
{"char",97},nil,{"char",98}
{"char",97},"x",{"char",98}
{[2]="x"},{"char",97}
{"matrix",1,0,0,1},{"char",97}
{"push"},{"font",2},{"char",97},{"pop"},{"char",97},{"right",65536},{"rule",65536,65536},{"right",65536},{"font",3},{"down",-65536},{"char",97}
{"font",2},{"right",655360},{"char",97},{"rule",100000,100000}
'''.strip('\n').split('\n')

# x.lua, and what TeX does then
WHOLE = [
    ('own-id', 'local f=virtual{{{"char",98}}} f.fonts={{id=0}} f.characters[98].commands=nil use("v",f)', r'\v abc'),
    ('own-next', 'local f=virtual{{{"char",98}}} f.fonts={{id=font.nextid()}} f.characters[98].commands=nil use("v",f)', r'\v abc'),
    ('own-name', 'local f=virtual{{{"char",98}}} f.fonts={{name="virt"}} f.characters[98].commands=nil use("v",f)', r'\v abc'),
    ('itself', 'local f=virtual{{{"char",97}}} f.fonts={{id=0}} use("v",f)', r'\v a'),
    ('ring', 'local f=virtual{{{"char",98}},{{"char",97}}} f.fonts={{id=0}} use("v",f)', r'\v a'),
    ('ring-of-fonts', 'local a,b=font.nextid(true),font.nextid(true) local x=virtual{} x.fonts={{id=b}} local y=virtual{} y.fonts={{id=a}} font.setfont(a,x) font.setfont(b,y) tex.definefont("v",a)', r'\v a'),
    ('three', 'local a=use("a",virtual{{{"push"},{"right",65536},{"char",97},{"pop"},{"rule",65536,65536}}}) local b=use("b",virtual({{{"char",97},{"down",65536},{"char",97}}},{name="two",fonts={{id=a}}})) use("v",virtual({{{"char",97},{"font",2},{"char",97}}},{name="three",size=1310720,fonts={{id=b},{id=a}}}))', r'\v abc \b abc \a abc \v abc'),
    ('deep', 'local last=font.id("V") for i=1,60 do last=font.define(virtual({{{"right",1000},{"char",97}}},{name="v"..i,fonts={{id=last}}})) end tex.definefont("v",last)', r'\v ab'),
    ('too-deep', 'local last=font.id("V") for i=1,120 do last=font.define(virtual({{{"right",1000},{"char",97}}},{name="v"..i,fonts={{id=last}}})) end tex.definefont("v",last)', r'\v ab'),
    ('stack', 'local t={} for i=1,98 do t[#t+1]={"push"} t[#t+1]={"right",100} end t[#t+1]={"char",97} for i=1,98 do t[#t+1]={"pop"} end use("v",virtual{t})', r'\v ab'),
    ('stack-full', 'local t={} for i=1,101 do t[#t+1]={"push"} end t[#t+1]={"char",97} for i=1,101 do t[#t+1]={"pop"} end use("v",virtual{t})', r'\v ab'),
    ('many', 'local t={} for i=1,3000 do t[#t+1]={"char",97+i%5} t[#t+1]={"right",-200000} end use("v",virtual{t})', r'\v ab'),
    ('no-fonts', 'local f=virtual{} f.fonts=nil use("v",f)', r'\v ab'),
    ('no-fonts-rules', 'local f=virtual{{{"rule",65536,65536}}} f.fonts=nil for c,x in pairs(f.characters) do if c~=97 then x.commands=nil end end use("v",f)', r'\v ab'),
    ('empty-fonts', 'use("v",virtual({},{fonts={}}))', r'\v ab'),
    ('odd-fonts', 'use("v",virtual({},{fonts={5}}))', r'\v ab'),
    ('odd-fonts-2', 'use("v",virtual({},{fonts={{name="cmr10"},{}}}))', r'\v ab'),
    ('odd-fonts-3', 'use("v",virtual({},{fonts={{size=5}}}))', r'\v ab'),
    ('odd-fonts-4', 'use("v",virtual({},{fonts={{id="x"}}}))', r'\v ab'),
    ('odd-fonts-5', 'use("v",virtual({},{fonts={{id="1"}}}))', r'\v ab'),
    ('odd-fonts-6', 'use("v",virtual({},{fonts={[2]={name="cmr10"}}}))', r'\v ab'),
    ('odd-fonts-7', 'use("v",virtual({},{fonts={a={name="cmr10"}}}))', r'\v ab'),
    ('odd-fonts-8', 'use("v",virtual({},{fonts="cmr10"}))', r'\v ab'),
    ('id-missing', 'use("v",virtual({},{fonts={{id=77}}}))', r'\v ab'),
    ('id-negative', 'use("v",virtual({},{fonts={{id=-3}}}))', r'\v ab'),
    ('name-missing', 'use("v",virtual({},{fonts={{name="nosuchfont",size=655360}}}))', r'\v ab'),
    ('name-missing-2', 'use("v",virtual({{{"font",2},{"char",97}}},{fonts={{name="cmr10"},{name="nosuchfont"},{name="cmbx10"}}}))', r'\v ab'),
    ('sizes', 'use("v",virtual({{{"char",97},{"font",2},{"char",97},{"font",3},{"char",97},{"font",4},{"char",97},{"font",5},{"char",97}}},{fonts={{name="cmr10"},{name="cmr10",size=-500},{name="cmr10",size=99999},{name="cmr10",size="655360"},{name="cmr10",size=123456}}}))', r'\v ab'),
    ('vf-inside', 'use("v",virtual({{{"char",97},{"font",2},{"char",97}}},{fonts={{name="ptmr7t"},{name="ptmr7t",size=1310720}}}))', r'\v ab'),
    ('expand', 'local id=use("v",virtual{{{"char",97},{"right",65536},{"rule",65536,65536},{"push"},{"char",98},{"pop"},{"char",97}}}) font.setexpansion(id,30,30,5)', r'\adjustspacing2 \v \w\w\w\w\par \showlists'),
    ('expand-table', 'local f=virtual{} f.stretch=30 f.shrink=20 f.step=5 use("v",f)', r'\adjustspacing2 \v \w\w\w\w\par \adjustspacing1 \w\w\w\par'),
    ('expand-lua', 'local f=virtual{{{"lua",function() vf.char(97) vf.right(65536) vf.rule(65536,65536) vf.char(98) end}}} f.stretch=50 f.shrink=50 f.step=1 use("v",f)', r'\adjustspacing2 \v \hbox to 20pt{aaa}\hbox to 14pt{aaa}\w\w\w\par'),
    ('expand-inside', 'local f=tfm("cmr10",655360,{stretch=30,shrink=30,step=5,name="cmr10"}) local id=font.define(f) use("v",virtual({},{fonts={{id=id}},stretch=30,shrink=30,step=5}))', r'\adjustspacing2 \v \w\w\w\w\par'),
    ('slanted-inside', 'for i,m in ipairs{{slant=167},{extend=1300},{squeeze=700},{mode=2,width=500},{slant=-200,extend=700,squeeze=1300,mode=1,width=100}} do local id=font.define(merge(tfm("cmr10"),m)) say(id) use("v"..("abcde"):sub(i,i),virtual({{{"char",97},{"right",65536},{"char",98}}},{fonts={{id=id}}})) end', r'\va abc \vb abc \vc abc \vd abc \ve abc'),
    ('slanted-virtual', 'for i,m in ipairs{{slant=167},{extend=1300},{squeeze=700},{mode=2,width=500}} do use("v"..("abcd"):sub(i,i),virtual({{{"char",97},{"right",65536},{"rule",65536,65536}}},m)) end', r'\va abc \vb abc \vc abc \vd abc'),
    ('scale-inside', 'local a=use("a",virtual{{{"scale",2},{"char",97}}}) use("v",virtual({{{"push"},{"scale",2},{"char",97},{"pop"},{"char",97}}},{name="o",fonts={{id=a}}}))', r'\v ab'),
    ('directions', 'use("v",virtual{{{"char",97},{"right",65536},{"rule",65536,99999},{"down",65536},{"char",98}}})', r'\hbox dir TRT{\v abc}\hbox dir LTL{\v abc}\hbox dir RTT{\v abc}\hbox{\textdir TRT\v abc}'),
    ('leaders', 'use("v",virtual{{{"special","x"},{"char",97},{"node",node.hpack(node.new("glue"))}}})', r'\v\setbox0\hbox{ab}\hbox to 60pt{\leaders\copy0\hfill}\copy0 \copy0 \char97'),
    ('form', 'use("v",virtual{{{"pdf","0 g"},{"char",97},{"lua",function() say(pdf.getpos()) end}}})', r'\setbox0\hbox{\v ab}\saveboxresource0 \useboxresource\lastsavedboxresourceindex\par \useboxresource\lastsavedboxresourceindex'),
    ('math', 'local f=merge(tfm("cmmi10"),{name="vm",type="virtual",fonts={{name="cmmi10"}}}) for c,x in pairs(f.characters) do if type(c)=="number" then x.commands={{"char",c}} end end use("v",f)', r'\textfont1=\v \scriptfont1=\v $a+b_c^d$'),
    ('math-extensible', 'local f=merge(tfm("cmex10"),{name="vx",type="virtual",fonts={{name="cmex10"}}}) for c,x in pairs(f.characters) do if type(c)=="number" then x.commands={{"push"},{"char",c},{"pop"},{"right",x.width}} end end use("v",f)', r'\textfont3=\v $$\left({\vbox to 80pt{}}\right)\sum_a^b\sqrt{\vbox to 40pt{}}$$'),
    ('ligatures', 'local f=virtual{} f.characters[102].ligatures={[105]={char=12,type=0},[102]={char=11,type="=:"}} f.characters[65].kerns={[86]=-65536*3} f.characters[86].kerns={right_boundary=99999} use("v",f)', r'\v fi ff AV fi V\par'),
    ('left-boundary', 'local f=virtual{} f.characters.left_boundary={kerns={[97]=65536*5},ligatures={[98]={char=99,type=0}}} f.characters.right_boundary={width=5} use("v",f)', r'\v a ab b ba'),
    ('to-table', 'local id=use("v",virtual({{{"char",97},{"right",65536},{"down",5},{"rule",65536,65536},{"special","x"},{"pdf","page","x"},{"pdf","x"},{"pdf","mode","page"},{"lua","x=1"},{"node",node.new("glue")},{"push"},{"pop"},{"slot",2,98},{"nop"},{"comment"},{"font",2}}},{cache="no"})) look(id) say(font.getfont(id))', ''),
    ('cached', 'local f=virtual{} local id=use("v",f) say(font.getfont(id)==f) f.odd=1 say(font.getfont(id).odd) for _,c in ipairs{"yes","no","renew","odd",5} do local id=font.define(virtual({},{cache=c})) local a=font.getfont(id) say(c,a==font.getfont(id),a.cache) end', r'\v abc'),
    ('set-twice', 'local id=use("v",virtual{{{"char",98}}}) try(font.setfont,id,virtual{{{"char",99}}}) say(font.frozen(id))', r'\v ab\directlua{try(font.setfont,font.id("v"),virtual{{{"char",100}}}) say(font.frozen(font.id("v")))}\v ab'),
    ('define-id', 'local id=font.nextid(true) say(font.frozen(id)) try(font.define,id,virtual{}) tex.definefont("v",id) try(font.define,id,virtual{}) try(font.define,999,virtual{}) try(font.define,0,virtual{}) try(font.define,"x",virtual{}) try(font.define) try(font.define,5) try(font.define,1,2,3)', r'\v ab'),
    ('add', 'local id=use("v",virtual{}) font.addcharacters(id,{fonts={{name="cmbx10"}},characters={[97]={width=655360,commands={{"char",98}}},[500]={width=99999,commands={{"rule",65536,65536}}}}}) look(id)', r'\v ab\char500 \showbox0'),
    ('add-late', 'use("v",virtual{})', r'\v ab\directlua{font.addcharacters(font.id("v"),{type="virtual",fonts={{id=font.id("v")}},characters={[600]={width=655360,commands={{"char",97}}}}})}\char600 ab'),
    ('add-real', 'local id=use("v",tfm("cmr10")) try(font.addcharacters,id,{characters={[300]={width=655360,commands={{"char",97}}},[97]={width=5}}}) try(font.addcharacters,id,{}) try(font.addcharacters,id,{characters=5}) try(font.addcharacters,0,{}) try(font.addcharacters,999,{}) look(id)', r'\v ab\char300 ab'),
    ('add-type', 'local id=use("v",tfm("cmr10")) try(font.addcharacters,id,{type="virtual",characters={[300]={width=655360,commands={{"char",97}}}}})', r'\v ab\char300 ab'),
    ('nullfont', 'try(font.setfont,0,virtual{}) try(font.define,merge(virtual{},{name=5})) try(font.define,{}) try(font.define,{name="x"}) try(font.define,{fullname="x"}) try(font.define,{name="x",characters={}}) try(font.define,{name="x",characters=5}) try(font.define,{name="x",characters={a={}}}) try(font.define,{name="x",characters={[5]=5}}) say(font.max()) for i,f in font.each() do say(i,f.name) end', ''),
    ('lists', 'use("v",virtual{{{"char",97},{"right",65536}}})', r'\setbox0\hbox{\v ab\kern3pt a}\showbox0 \shipout\copy0 \shipout\box0 \v a\nobreak\ b \accent97 b \char500 \char-1 '),
    ('pages', 'use("v",virtual{{{"char",97},{"special","s"}}})', r'\v a\vfill\eject a\vfill\eject\V a\v a'),
    ('hyphen', 'use("v",virtual({{{"char",97}}},{hyphenchar=43,skewchar=5}))', r'\hsize30pt \v characteristic paragraphs \message{\the\hyphenchar\v,\the\skewchar\v,\the\fontdimen2\v,\fontname\v}\show\v'),
    ('copies', 'use("v",virtual{{{"char",97},{"right",65536},{"char",98}}})', r'\copyfont\c\v \c ab \letterspacefont\d\v 100 \d ab \expandglyphsinfont\v 20 20 5 \v ab \directlua{look(font.id("c")) look(font.id("d"))}'),
    ('format', 'use("v",virtual{{{"char",97},{"right",65536},{"special","x"},{"pdf","0 g"},{"rule",65536,65536}}})', r'\everyjob{\v ab\directlua{print(font.getcopy(font.id("v")).name)}}\dump'),
    ('format-lua', 'use("v",virtual{{{"char",97},{"lua","x=1"}}})', r'\dump'),
]

# the callback; NAME and SIZE say what is asked for
GIVE = ['return tfm(name,size)', 'return nil', 'return false', 'return true', 'return 0', 'return 1', 'return 77', 'return "x"', 'return {}', 'return {name="x"}', 'error("no")', '', 'return font.id("V")', 'return font.define(tfm(name,size))',
        'local f=tfm(name,size) f.name="other" return f', 'local f=tfm(name,size) f.characters=nil return f', 'local f=tfm(name,size) f.type="virtual" f.fonts={{id=font.id("V")}} for c,x in pairs(f.characters) do if type(c)=="number" then x.commands={{"char",c},{"rule",9999,99999}} end end return f',
        'return tfm("cmbx10",size)', 'local f=tfm(name,size) f.size=f.size*2 return f', 'return tfm(name,size),5', 'tex.sprint("abc") return tfm(name,size)', 'say(font.nextid(),id) return tfm(name,size)', 'tex.definefont("zz",font.define(tfm("cmti10",size))) return tfm(name,size)',
        'local f=virtual{{{"image",5}}} return f', 'local f=virtual{{{"scale"}}} return f', 'local f=virtual{{{"push"},{"scale",2},{"char",97},{"pop"}}} return f', 'return font.read_tfm(name,size)', 'say("max",font.max()) for i in font.each() do say(i) end return tfm(name,size)',
        'return 3.7', 'return "1"', 'return -1', 'return name=="cmr7" and tfm(name,size) or nil']
ASKS = [r'\font\f=cmr7 \f abc \message{\fontname\f}', r'\font\f=cmr7 at 12pt \f abc \font\g=cmr7 at 12pt \g abc \font\h=cmr7 scaled 2000 \h abc \message{\fontname\f,\fontname\g,\fontname\h}\show\f\show\h',
        r'\font\f={cmr7 with spaces:mode=node;+liga} at 5pt \f abc \font\f="cmr7" scaled 500 \f abc \message{\fontname\f}', r'\font\f=nosuchfont \f abc \font\f=nosuchfont at -5pt \message{\fontname\f}', r'\font\v=ptmr7t \v abc \directlua{print(font.define(virtual{}))}']

# Left out, as the original is wrong there: numbers beyond its lists of words ("format" 9 and the like) and `getcopy` of a character
# that scales make it read foreign memory, `{"font",0}` before a "char" makes it write there; "extend" 0 divides by it; a font that says
# it is "used", and two of one name with "cidinfo" in one of them, give a file without one of the font objects.
FIELDS = {
    'name': ['5', '{}', '""', '"cmr10"', '"with space"', '"a\\0b"', 'nil'], 'area': ['"/x/"', '5'], 'filename': ['"cmr10.tfm"', '"x"', '5'], 'fullname': ['"Full Name"', '5', '""'], 'psname': ['"CMR10"', '"ps name"', '5'], 'encodingname': ['"8r.enc"', '5', '"x"'],
    'units_per_em': ['1000', '-5', '"2048"', '1.5'], 'designsize': ['0', '-655360', '327680', '"655360"', '2^40'], 'size': ['0', '-655360', '-500', '1', '1310720', '655360.5', '2^30', '"655360"', 'nil', '{}'], 'checksum': ['5', '-1', '2^32', '2^31', '1.5', '"7"', '1e30'],
    'direction': ['0', '1', '3', '-1', '9'], 'encodingbytes': ['0', '1', '2', '3', '-1', '300'], 'streamprovider': ['0', '1', '2', '3', '9'], 'tounicode': ['0', '1', '2', '"1"', 'true'], 'slant': ['167', '-167', '3000', '-3000', '"5"'], 'extend': ['1200', '700', '-500', '9999'], 'squeeze': ['1200', '700', '0', '-500'],
    'width': ['300', '9000', '-5'], 'mode': ['0', '1', '2', '3', '4', '-1'], 'hyphenchar': ['-1', '43', '1000', '"x"'], 'skewchar': ['-1', '65'], 'used': ['false', '1'], 'attributes': ['"/Some (thing)"', '""', '5'], 'type': ['"real"', '"unknown"', '"virtual"', '"odd"', '0', '1', '2', 'true'],
    'format': ['"unknown"', '"type1"', '"type3"', '"truetype"', '"opentype"', '"odd"', '1'], 'writingmode': ['"horizontal"', '"vertical"', '"odd"', '2'], 'identity': ['"horizontal"', '"vertical"', '1'], 'embedding': ['"no"', '"subset"', '"full"', '"unknown"', '"odd"', '3'], 'subfont': ['1', '5', '-1'],
    'nomath': ['true', 'false', '1'], 'oldmath': ['true', 'false', '1'], 'parameters': ['{}', '5', '{1,2,3}', '{slant=65536,space=99999,quad=5.6,x_height="7",other=5}', '{[30]=7,[8]=5,[0]=3,[-1]=9,space=1}', '{["9"]=5}', 'nil'], 'MathConstants': ['{}', '5', '{AxisHeight=65536,NoSuch=5,[3]=99,[80]=7,FractionRuleThickness="9"}', '{[60]=1.5,[-1]=2,[0]=3}'],
    'cidinfo': ['{} f.name="cmti10"', '5', '{registry="R",ordering="O",supplement=5,version=2} f.name="cmti10"', '{registry=5,ordering={}} f.name="cmti10"'], 'step': ['5', '1000', '-5', '1'], 'stretch': ['33', '9999'], 'shrink': ['33', '9999'], 'cache': ['"no"', '"renew"', '"yes"', 'true'], 'fonts': ['{}', '{{id=0}}', '{{name="cmr10"}}', '5'], 'characters': ['{}', '5', 'nil', '{[97]={}}', '{[97]={width=655360}}', '{[-5]={},[1.5]={},["9"]={},[true]={}}', '{[1114111]={width=5}}', '{[97]=5}'],
}
CHARACTER = {
    'width': ['0', '-65536', '1e6', '"65536"', '{}', '2^30'], 'height': ['-65536', '2^31'], 'depth': ['-65536', '99999'], 'italic': ['65536', '-65536'], 'vert_italic': ['5'], 'index': ['5', '-1', '70000', '"x"'], 'expansion_factor': ['0', '500', '2000', '-5'], 'left_protruding': ['500', '-500', '"x"'], 'right_protruding': ['500', '-500'], 'used': ['true', '1'],
    'name': ['"b"', '""', '5', '{}', '".notdef"', '"nosuch"'], 'tounicode': ['"0041"', '""', '65', '{65,66}', '{0x1F600}', '0x1F600', '-5', '{}', '{65,-1}', '{65,"x"}', '0xD7FF', '0xD800', 'true', '"zz"'], 'top_accent': ['5', '-5', '-2^30', '"x"'], 'bot_accent': ['5'], 'next': ['98', '97', '-1', '5000', '"98"'],
    'extensible': ['{}', '{top=98}', '{top=98,mid=99,bot=100,rep=101}', '{rep=5000}', '5'], 'horiz_variants': ['{}', '{{glyph=98,start=5,["end"]=6,advance=655360,extender=1},{glyph=99}}', '{5}', '5'], 'vert_variants': ['{{glyph=98,extender=1,advance=655360},{glyph=99,advance=99999,start=5}}', '{{}}'],
    'mathkern': ['{}', '{top_left={{height=5,kern=65536}},bottom_right={{height=5},{kern=5},{height=1,kern=2},5}}', '{top_right=5,odd={}}', '5'], 'kerns': ['{}', '{[98]=65536*3}', '{b=5}', '{right_boundary=65536*9}', '{[-1]=5}', '{[98]="x"}', '{["98"]=5}', '{left_boundary=5}', '5'],
    'ligatures': ['{}', '{[98]={char=99,type=0}}', '{[98]={char=99,type="=:|>"}}', '{[98]={char=99,type="odd"}}', '{[98]={char=99}}', '{[98]={type=0}}', '{[98]=5}', '{right_boundary={char=99,type=0}}', '{x={char=5}}', '{[98]={char=5000,type=5}}', '{[98]={char=99,type=-7}}', '5'], 'commands': ['{}', '{{"char",98}}', '5'], 'odd': ['5'],
}
LAST = r'\setbox0\hbox{\v abc AV ab b}\showbox0 \copy0 \par\v\w\accent97 b\par\textfont1=\v \textfont3=\v $\mathaccent"161 b a_b^c\left(\vbox to 30pt{}\right)$ \message{\fontname\v,\the\hyphenchar\v,\the\fontdimen1\v,\the\fontdimen6\v}'


def random_font(r):
    """The Lua code of a font with commands and fields taken at random; without commands after which the original reads or writes foreign memory."""
    good = [s for s in STEPS if '"lua"' not in s and 'filename' not in s and 'scale' not in s and not s.startswith(('{"pop"', '{"font",0}', '{"font",-1}', '{"font"}', '{}', '5', '"', '{true', '{5', '{{'))]
    count = r.randint(1, 5)
    f = 'virtual({%s})' % ','.join('{%s}' % ','.join(r.choice(good) for _ in range(r.randint(1, 4))) for _ in range(count))
    more = ' '.join('f.%s=%s' % (k, r.choice(FIELDS[k])) for k in r.sample(sorted(set(FIELDS) - {'characters', 'fonts', 'type', 'name', 'size', 'designsize'}), r.randint(0, 5)))
    more += ' ' + ' '.join('f.characters[%d].%s=%s' % (r.randint(97, 102), k, r.choice(CHARACTER[k])) for k in r.sample(sorted(set(CHARACTER) - {'commands'}), r.randint(0, 6)))
    if r.random() < .3:
        more += ' f.size=%d' % r.choice((99999, 655361, 1310720, 5000000))
    return f, more


def made():
    """Name, x.lua, and what comes after it in the document."""
    for i, s in enumerate(STEPS):
        yield 'step%d' % (i + 1), 'use("v",virtual{{%s}})' % s, r'\setbox0\hbox{x\v ab}\copy0 \v a\V a\v a\par'
    for name, code, text in WHOLE:
        yield name, code, text
    for i, g in enumerate(GIVE):
        for j, a in enumerate(ASKS):
            yield 'callback%d-%d' % (i + 1, j + 1), 'callback.register("define_font",function(name,size,id) say("asked",name,size,id) %s end)' % g, a
    for kind, base in ('real', 'tfm("cmr10",655360,{name="cmr10"})'), ('virtual', 'virtual{}'):
        for k in sorted(FIELDS):
            for i, v in enumerate(FIELDS[k]):
                yield '%s-%s%d' % (kind, k, i + 1), 'local f=%s f.%s=%s local id=use("v",f) if id then look(id) end' % (base, k, v), LAST
        for k in sorted(CHARACTER):
            for i, v in enumerate(CHARACTER[k]):
                yield '%s-character-%s%d' % (kind, k, i + 1), 'local f=%s f.characters[97].%s=%s local id=use("v",f) if id then look(id) end' % (base, k, v), LAST
    for i in range(300):
        r = random.Random(i)
        f, more = random_font(r)
        yield 'random%d' % i, 'local f=%s %s local id=use("v",f) if id then look(id) end' % (f, more), r.choice((LAST, r'\v a b c abcde \hbox to 30pt{\v a\hss b}\expandglyphsinfont\v 50 50 5 \adjustspacing2 \w\w\par', r'\hbox dir %s{\v abcde}\v\w' % r.choice(('TLT', 'TRT', 'LTL', 'RTT'))))


def cases(jpeg):
    for name, code, text in made():
        for kind, mode in ('dvi', '0'), ('pdf', '1'):
            files = {'h.lua': HELPERS, 'x.lua': code, 'x.tex': '\\outputmode=%s ' % mode + START + text + '\n\\end\n'}
            if 'a.jpg' in code:
                files['a.jpg'] = jpeg
            yield 'define-%s-%s' % (name, kind), files, [['-interaction=nonstopmode', 'x.tex']], b''
