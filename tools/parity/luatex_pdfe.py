"""Cases for `luatex.py`: `pdfe-...` reads PDF files with the library `pdfe`, all parts of a file and random calls."""
import random

import dvipdfmx
from luatex_images import START, damaged_pdfs, pdf_files

WALK = r'''local out=io.open("a.txt","w")
local function put(...) local r={} for i=1,select("#",...) do r[i]=tostring((select(i,...))) end out:write(table.concat(r," "),"\n") end
local function hide(v) local t=type(v) if t=="userdata" then return pdfe.type(v) or t elseif t=="string" then return #v>200 and #v..":"..md5.sumhexa(v) or string.format("%q",v) end return tostring(v) end
local function row(...) local r={} for i=1,select("#",...) do r[i]=hide((select(i,...))) end return table.concat(r,",") end
local d=pdfe.open("i.pdf")
if not d then put("none") out:close() return end
put(pdfe.type(d),pdfe.getstatus(d),pdfe.getsize(d),pdfe.getnofobjects(d),pdfe.getnofpages(d),row(pdfe.getversion(d)),pdfe.unencrypt(d,USER,OWNER),pdfe.getstatus(d))
local seen,todo={},{}
local function visit(v,name,depth)
  local t=pdfe.type(v)
  if depth>12 then return end
  if t=="pdfe.dictionary" then
    for i=1,#v do
      put(name,i,row(pdfe.getfromdictionary(v,i)))
      local k,ty,x,y=pdfe.getfromdictionary(v,i)
      if k then put(" ",row(pdfe.getfromdictionary(v,k)),row(v[k]),row(v[i]),row(pdfe.getstring(v,k)),row(pdfe.getstring(v,k,true)),row(pdfe.getstring(v,k,false)),row(pdfe.getname(v,k)),row(pdfe.getinteger(v,k)),row(pdfe.getnumber(v,k)),row(pdfe.getboolean(v,k)),row(pdfe.getarray(v,k)),row(pdfe.getdictionary(v,k)),row(pdfe.getstream(v,k)))
      visit(x,name.."/"..k,depth+1) end
    end
    put(name,row(pdfe.getfromdictionary(v,#v+1))) 
    local r={} for k,x in pairs(pdfe.dictionarytotable(v)) do r[#r+1]=k.."="..row(table.unpack(x,1,4)) end table.sort(r) put(name,table.concat(r," "))
    local r={} for k,x in pairs(pdfe.dictionarytotable(v,true)) do r[#r+1]=k.."="..(type(x)=="table" and row(table.unpack(x,1,4)) or hide(x)) end table.sort(r) put(name,table.concat(r," "))
  elseif t=="pdfe.array" then
    for i=1,#v do
      put(name,i,row(pdfe.getfromarray(v,i)),row(v[i]),row(pdfe.getstring(v,i-1)),row(pdfe.getname(v,i-1)),row(pdfe.getinteger(v,i-1)),row(pdfe.getnumber(v,i-1)),row(pdfe.getboolean(v,i-1)),row(pdfe.getarray(v,i-1)),row(pdfe.getdictionary(v,i-1)),row(pdfe.getstream(v,i-1)))
      local ty,x=pdfe.getfromarray(v,i)
      visit(x,name.."["..i.."]",depth+1)
    end
    for i,x in ipairs(pdfe.arraytotable(v)) do put(name,i,row(table.unpack(x,1,4))) end
    for i,x in ipairs(pdfe.arraytotable(v,true)) do put(name,i,type(x)=="table" and row(table.unpack(x,1,4)) or hide(x)) end
  elseif t=="pdfe.reference" then
    local n=tostring(v)
    if not seen[n] then seen[n]=true put(n,row(pdfe.getfromreference(v))) todo[#todo+1]={n,select(2,pdfe.getfromreference(v))} end
  elseif t=="pdfe.stream" then
    if not DAMAGED then
    put(name,#v,row(v()),row(v(true)),row(pdfe.readwholestream(v,false)))
    for _,how in ipairs{1,2} do if how==1 then put(pdfe.openstream(v)) else put(pdfe.openstream(v,false)) end
      for i=1,20 do local s,n=pdfe.readfromstream(v) put(row(s,n)) if not n or n==0 then break end end
      if how==1 then pdfe.closestream(v) end end pdfe.closestream(v) put(row(pdfe.readfromstream(v)))
    end
    for i=1,#v do put(row(pdfe.getfromstream(v,i)),row(v[i])) end
  end
end
for _,n in ipairs{"getcatalog","getinfo","gettrailer"} do put(n) if pdfe[n](d) then visit(pdfe[n](d),n,0) end end
put(row(d.catalog),row(d.Catalog),row(d.info),row(d.trailer),row(d.zork),row(d[1]))
local at=1 while todo[at] and at<4000 do visit(todo[at][3],todo[at][1],0) at=at+1 end
local pages=pdfe.getpages(d) put(#pages,#pdfe.pagestotable(d),d.pages and #d.pages)
for i,p in ipairs(pages) do for _,b in ipairs{"MediaBox","CropBox","TrimBox","Resources","Zork"} do local x=pdfe.getbox(p,b) put(i,b,x and row(table.unpack(x))) end put(row(pdfe.getpage(d,i))) end
for i,p in ipairs(pdfe.pagestotable(d)) do put(i,row(table.unpack(p,1,4))) end
for i=-1,#pages+1 do put(row(pdfe.getpage(d,i))) end
'''

CALLS = r'''math.randomseed(SEED)
local cat=pdfe.getcatalog(d) local kinds={{},{},{},{}}
for _,v in ipairs(todo) do local x=v[3] local t=pdfe.type(x) if t=="pdfe.dictionary" then table.insert(kinds[1],x) elseif t=="pdfe.array" then table.insert(kinds[2],x) elseif t=="pdfe.stream" then table.insert(kinds[3],x) end end
local pool={function() return d end,function() return cat end,function() local k=kinds[1] return k[math.random(math.max(#k,1))] end,function() local k=kinds[2] return k[math.random(math.max(#k,1))] end,function() local k=kinds[3] return k[math.random(math.max(#k,1))] end,
function() return select(3,pdfe.getfromdictionary(cat,math.random(3))) end,function() return "Type" end,function() return "Pages" end,function() return "Length" end,function() return "Kids" end,function() return "MediaBox" end,function() return "zork" end,function() return "" end,
function() return 1 end,function() return 0 end,function() return 2 end,function() return -1 end,function() return 1.5 end,function() return "1" end,function() return 1000 end,function() return true end,function() return false end,function() return nil end,function() return {} end,function() return print end}
local names={} for k in pairs(pdfe) do if k~="open" and k~="new" and k~="close" and k~="getmemoryusage" and k~="getfromstream" and k~="readwholestream" and k~="readfromstream" and k~="openstream" and k~="unencrypt" then names[#names+1]=k end end table.sort(names)
for i=1,600 do local f=names[math.random(#names)] local a={} local n=math.random(3) for k=1,n do a[k]=pool[math.random(#pool)]() end
if (f=="getinteger" or f=="getnumber" or f:match("^get")) and n>1 and math.random(2)==1 then a[1]=pool[1+math.random(5)]() end
put(f,row(table.unpack(a,1,n)),"->",row(pcall(pdfe[f],table.unpack(a,1,n)))) end
'''

SCAN = r'''local out=io.open("a.txt","w")
local function show(v,d) if type(v)=="table" then local r={} for k,x in pairs(v) do r[#r+1]=tostring(k).."="..show(x,d+1) end table.sort(r) return "{"..table.concat(r,",").."}" elseif type(v)=="string" then return string.format("%q",v) end return tostring(v) end
local seed=SEED local function rnd(n) seed=(seed*16807)%2147483647 return seed%n+1 end
local names={"pop","pop","pop","popnumber","popname","popstring","poparray","popdictionary","popboolean","popNumber","popName","popString","popArray","popDict","popBool"}
local ops=setmetatable({},{}) local depth=0
local kept
local function get(name) return function(s,info) kept=s out:write(name," ",tostring(info==ops)," ") for i=1,rnd(6) do local f=names[rnd(#names)] out:write(f,"=",show(s[f](s),0)," ") end out:write("\n")
  if name=="Tj" and rnd(8)==1 and depth<2 then depth=depth+1 pdfscanner.scan("(in) [1 2] TJ 7 Tj",ops,ops) depth=depth-1 end if name=="Do" and rnd(6)==1 then s:done() end end end
for w in ("q Q cm Tj TJ Tf Do gs re W n f S s d w J j M i l m c h B BT ET Td TD Tm T* EI BI ID g G rg RG k K cs CS sc scn SC SCN BDC BMC EMC x y Tz Tc Tw TL Tr sh"):gmatch("%S+") do rawset(ops,w,get(w)) end
WHAT
out:close()
'''


def scanned(r):
    """Something like the contents of a page."""
    nested = r.randrange(4) == 0  # a dictionary in one upsets the stack of the release, often enough to end it

    def value(depth=0, inner=False):
        k = r.randrange(11 if depth > 2 else 14 if inner and not nested else 16)
        if k < 4: return r.choice(('1', '-1', '0.5', '-.25', '.5', '12.', '100000000000', '1.2.3', '--5', '007', '3.14159', '-0') + (('-', '+5', 'null', '/') if depth == 0 else ()))
        if k < 7: return r.choice(('/Name', '/A#20b', '/T1_0', '/a/b'))
        if k < 9: return r.choice(('(text)', '(a(b)c)', r'(\\\(\)\n\r\t\b\f\101\7\18\400\x)', '()', '(a\\\nb)', '(\xe9\xff)', '<41 4a4B4>', '<>', '<zz41>'))
        if k < 11: return r.choice(('true', 'false', 'true'))
        if k < 14: return '[' + ' '.join(value(depth + 1, inner) for _ in range(r.randrange(4))) + ' ]'
        return '<<' + ' '.join('/K%d %s' % (i, value(depth + 1, True)) for i in range(r.randrange(4))) + ' >>'
    text = ''
    for _ in range(r.randrange(5, 60)):
        text += ' '.join(value() for _ in range(r.randrange(5))) + ' ' + r.choice('q Q cm Tj TJ Tf Do gs re W n f S d w Td Tm T* g rg BDC EMC unknown BT\nET %x\nq q%y\rQ'.split(' ')) + r.choice(' \n\r\t')
        if r.randrange(12) == 0: text += 'BI /W 1 /H 1 ID ' + r.choice(('abc', 'a\nEx', 'x\nE', '\r\nzz', 'EI')) + '\nEI Q '
    if r.randrange(3) == 0:
        text += r.choice((')', '>x', '\xe9', '%', '[1 2', '12', 'q', 'T*'))  # the release never ends at open texts, names and images
    return text.encode('latin-1')


SCAN_LINES = r'''print(pcall(pdfscanner.scan)) print(pcall(pdfscanner.scan,1,2)) print(pcall(pdfscanner.scan,1,{},{})) print(pcall(pdfscanner.scan,"x",1,{})) print(pcall(pdfscanner.scan,"x",{},1)) print(pcall(pdfscanner.scan,"x",{},{}))
local d=pdfe.open("d.pdf") print(pcall(pdfscanner.scan,pdfe.getcatalog(d),{},{})) print(pcall(pdfscanner.scan,{pdfe.getcatalog(d)},{},{}))
pdfscanner.scan("1 q",{q=function(s) print(pcall(s.pop)) print(pcall(s.pop,1)) print(pcall(s.pop,{})) print(pcall(s.pop,io.stdout)) print(s.x,s.pop==s.pop,(tostring(s):gsub("0x%x+","ADDRESS"))) end},{})
print(pcall(pdfscanner.scan,"1 q 2 q",{q=function(s) error("no") end},{})) print(pcall(pdfscanner.scan,"1 q 2 q",{q=function(s) error({}) end},{}))
pdfscanner.scan("1 q 2 q",{q=function(s) error("no") end},{})
pdfscanner.scan("1 q 2 q",{q="x"},{}) local r={} for k in pairs(debug.getregistry()["pdfscanner"]) do r[#r+1]=k end table.sort(r) print(table.concat(r," "))'''.split('\n')

LINES = r'''print(pcall(pdfe.open)) print(pcall(pdfe.open,{})) print(pcall(pdfe.open,"none.pdf")) print(pcall(pdfe.open,"x.tex")) print(pcall(pdfe.open,""))
print(pcall(pdfe.new)) print(pcall(pdfe.new,"x")) print(pcall(pdfe.new,{},1)) print(pcall(pdfe.new,"x",1)) print(pcall(pdfe.new,"x","y")) print(pcall(pdfe.new,s,#s,{}))
local d=pdfe.new(s,#s) print(pdfe.type(d),pdfe.getnofpages(d),pdfe.getsize(d)) pdfe.close(d) d=nil
print(pdfe.new(s,#s,"abc")) print(pdfe.new(s,#s,"abc")) print(pdfe.new(s,#s,"abcd")) print(pdfe.new(s,#s-1,"abcd"))
print(pcall(pdfe.new,s,#s,("x"):rep(2048))) print(pcall(pdfe.new,s,#s,("x"):rep(2049)))
local n=pdfe.new(s,#s,"abc") img.write{filename=n} img.write{filename=n,page=1,width=65536*20} print(n)
local n=pdfe.new(s,#s,"abc") local x=img.scan{filename=n} print(x.width,x.height,x.pages,x.imagetype,x.filename,x.filepath) img.write(x)
img.write{filename="data:application/pdf,zork"}
print(pdfe.new("x",1,"zork"))
for _,k in ipairs{"luatex.pdfe","luatex.pdfe.dictionary","luatex.pdfe.array","luatex.pdfe.stream","luatex.pdfe.reference"} do local r={} for n in pairs(debug.getregistry()[k]) do r[#r+1]=n end table.sort(r) print(k,table.concat(r," ")) end
local d=pdfe.open("d.pdf") print((tostring(d):gsub("0x%x+","ADDRESS"))) print((tostring(pdfe.getcatalog(d)):gsub("0x%x+","ADDRESS"))) print(select(3,pdfe.getfromdictionary(pdfe.getcatalog(d),"Pages")))'''.split('\n')


def cases():
    def one(name, files, script, more=''):
        text = START + r'\hsize20cm\vsize40cm\leavevmode a\directlua{dofile("x.lua")}%s\par\end' % more + '\n'
        return 'pdfe-' + name, dict(files, **{'x.lua': script, 'x.tex': text}), [['-interaction=nonstopmode', 'x.tex']], b''

    def walk(seed, user='""', owner='""', damaged='false'):
        return ('local USER,OWNER,SEED,DAMAGED=%s,%s,%d,%s\n' % (user, owner, seed, damaged)) + WALK + CALLS + 'out:close()\n'
    for i, path in enumerate(pdf_files()):
        yield one('file%d' % i, {'i.pdf': open(path, 'rb').read()}, walk(i, *((('nil', 'nil'), ('"x"', '"y"'))[i // 3 % 2] if i % 3 == 0 else ())))
    for name, files, _ in damaged_pdfs():
        yield one(name, files, walk(len(name), damaged='true'))
    r = random.Random(3)
    for i in range(120):
        texts = [scanned(r) for _ in range(3)]
        if i % 2:
            lines = 'for _=1,2 do pdfscanner.scan(io.open("p%d","rb"):read("*a"),ops,ops) end'
            yield one('scan%d' % i, {'p%d' % k: t for k, t in enumerate(texts)}, SCAN.replace('SEED', str(i + 1)).replace('WHAT', '\n'.join(lines % k for k in range(3))))
        else:
            texts = [t.replace(b'\xe9\xff', b'') for t in texts]  # these end a stream, and then the text has no end
            objects = ['<</Type/Catalog/Pages 2 0 R/A[4 0 R 5 0 R 6 0 R]>>', '<</Type/Pages/Kids[3 0 R]/Count 1>>', '<</Type/Page/Parent 2 0 R/MediaBox[0 0 9 9]>>']
            what = 'local d=pdfe.open("i.pdf") local s={} for i=4,6 do s[#s+1]=STREAM end for i=1,3 do pdfscanner.scan(s[i],ops,ops) end pdfscanner.scan(s,ops,ops) pdfscanner.scan({s[3],s[1]},ops,ops)'
            data = b'%PDF-1.5\n'
            at = []
            for k, o in enumerate([o.encode() for o in objects] + [b'<</Length %d>>stream\n%s\nendstream' % (len(t), t) for t in texts]):
                at.append(len(data))
                data += b'%d 0 obj\n%s\nendobj\n' % (k + 1, o)
            where = len(data)
            data += b'xref\n0 7\n0000000000 65535 f \n' + b''.join(b'%010d 00000 n \n' % a for a in at) + b'trailer\n<</Size 7/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n' % where
            yield one('scan%d' % i, {'i.pdf': data}, SCAN.replace('SEED', str(i + 1)).replace('WHAT', what.replace('STREAM', 'pdfe.getstream(pdfe.getarray(pdfe.getcatalog(d),"A"),i-4)')))
    for i, line in enumerate(SCAN_LINES):
        yield one('scanline%d' % i, {'d.pdf': dvipdfmx.SAMPLES['image.pdf']}, line + '\n')
    for i, line in enumerate(LINES):
        yield one('line%d' % i, {'d.pdf': dvipdfmx.SAMPLES['image.pdf']}, 'local s=io.open("d.pdf","rb"):read("*a")\n' + line + '\n')
