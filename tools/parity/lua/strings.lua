local function p(...) print(...) end
local function e(f,...) print(pcall(f,...)) end
for _,s in ipairs{"","a","hello world","%d","a.b"} do p(#s,s:upper(),s:lower(),s:reverse(),s:len(),s:rep(3,"-"),s:rep(0),s:byte(1,-1)) end
p(("hello"):sub(2),("hello"):sub(-3),("hello"):sub(2,-2),("hello"):sub(0),("hello"):sub(10),("hello"):sub(-100,2),("hello"):sub(3,2),("x"):sub(math and 1 or 1,1))
p(("hello world"):find("o w"),("hello"):find("l+"),("hello"):find("(l)(l)"),("hello"):find("xyz"),("hello"):find(""),("hello"):find("",10),("hello"):find("",6),("a.b"):find(".",1,true),("a.b"):find("%."))
p(("key = value"):match("^(%w+)%s*=%s*(%w+)$"),("  trim  "):match("^%s*(.-)%s*$").."|",("abc"):match("()b()"),("2024-01-02"):match("(%d+)-(%d+)-(%d+)"))
p(("THE (quick) fox"):find("%((%a+)%)"),("f(a(b)c)d"):match("%b()"),("THE (quick) fox"):gsub("%f[%a]%a+",function(w) return w:lower().."!" end))
p(("hello world"):gsub("o","0"),("hello"):gsub("","-"),("abc"):gsub("%w","%0%0"),("abc"):gsub("(a)(b)","%2%1"),("hello"):gsub("l","L",1),("abc"):gsub("b",{b="X"}),("abc"):gsub("b",{b=false}),("abc"):gsub(".",{a=1,b=2.5}))
p(("x^2"):gsub("%^","**"),("a,b,,c"):gsub(",",";"),("$name is $age"):gsub("%$(%w+)",{name="Bob",age=42}))
for k,v in ("a=1, b=2, c=3"):gmatch("(%w+)=(%w+)") do io_write=nil p(k,v) end
for w in ("one two  three"):gmatch("%a+") do p(w) end
for w in ("abc"):gmatch("") do p("["..w.."]") end
for a in ("abc"):gmatch("()") do p(a) end
e(string.find,"a","[a") e(string.find,"a","%") e(string.find,"a","(a") e(string.find,"a","a)") e(string.find,"a","%1") e(string.find,"ab","(a)%2") e(string.find,"a","%b") e(string.find,"a","%f") e(string.gsub,"a","a","%2") e(string.gsub,"a","a","%") e(string.gsub,"abc","b",print and {b={}}) e(string.gsub,"a","a") e(string.rep,"x",1e10) e(string.rep,"x",-1)
e(string.find,"aaa",("a?"):rep(300)) e(string.match,("a"):rep(1000),".-b") e(string.match,("x"):rep(3000),".-b")
p(string.format("%d %5d %-5d| %05d %+d % d %x %X %#x %o %c %s %q %%",1,2,3,4,5,6,255,255,255,8,65,"s",'a"b\n\0c\0019'))
p(string.format("%5s|%-5s|%.2s|%5.1s|%s",1,"ab","abc","xyz",nil),string.format("%s %s %s",true,nil,12.0))
p(string.format("%f %.2f %10.3f %-10.1f| %e %.3E %g %g %g %g %a %.3a",1.5,2.345,3.14159,2.5,12345.678,0.00012,1e20,1e-5,100000,1e15,1.0,0.1))
p(string.format("%g %g %g %.0f %.0f %.0f %5.0f %#.0f %#g",1/0,-1/0,0/0,0.5,1.5,2.5,1e10,3,1.0))
p(string.format("%q %q %q %q",1,1.5,true,nil),string.format("%.20f %.17g %.14g %.3g",0.1,0.1,0.1,1234567))
p(string.format("%.3d %.0d| %8.3d %-8.3d| %+.3d %08.3d %#o",5,0,5,5,5,5,8),string.format("%i",3.0),string.format("%5c|%-5c|",65,66),string.format("%x",-1),string.format("%u",-1))
e(string.format,"%d",1.5) e(string.format,"%d","x") e(string.format,"%y",1) e(string.format,"%",1) e(string.format,"%d") e(string.format,"%0000000d",1) e(string.format,"%123d",1) e(string.format,"%10.123d",1) e(string.format,"%5s","a\0b") e(string.format,"%q",{}) e(string.format,"%s")
p(string.format("%s %s",setmetatable({},{__tostring=function() return "TT" end}),setmetatable({},{__tostring=function() return "UU" end})))
p(("x"):rep(150):len(),#string.format("%-10s",("x"):rep(150)),#string.format("%200s",("x"):rep(150)))
p(("a b c"):explode(" ")[2],#("a  b"):explode(" "),#("a  b"):explode(" +"),table.concat(("  a  b "):explode(),"|"),table.concat(("abc"):explode(""),"|"),table.concat((",a,,b,"):explode(","),"|"),#(""):explode())
local s="aé€😀\xff\xc3" for v in s:utfvalues() do p(v) end for v in s:utfcharacters() do p(#v,v:byte(1,-1)) end for v in s:characters() do p(v:byte()) end for a,b in s:characterpairs() do p(a:byte(),b:byte()) end for a in s:bytes() do p(a) end for a,b in s:bytepairs() do p(a,b) end
p(#s:bytetable(),string.utfcharacter(65,233,0x20ac,0x1f600,0x110000),s:utflength(),s:utfvalue())
for _,x in ipairs{"b","B","h","H","l","L","j","J","T","f","d","n","i3","I5","i16","s1","s","z","c10","xb","!8i8","<i4",">i4","=i4","!4 i1!4i4"} do local v=(x:find"[scz]" and "hey" or 77) local ok,r=pcall(string.pack,x,v,v) p(x,ok,ok and r:byte(1,-1) or r) if ok then p(pcall(string.unpack,x,r)) p(pcall(string.packsize,x)) end end
e(string.pack,"b",200) e(string.pack,"B",-1) e(string.pack,"i17",1) e(string.pack,"c",1) e(string.pack,"q",1) e(string.pack,"c2","abc") e(string.pack,"z","a\0") e(string.unpack,"i4","abc") e(string.unpack,"i4","abcd",5) e(string.unpack,"i4","abcd",6) e(string.unpack,"i4","abcd",-4) e(string.unpack,"z","abc") e(string.pack,"Xc1") e(string.pack,"!3i4",1) e(string.pack,"!i4!i3",1)
e(string.char,65,66) e(string.char,256) e(string.char,-1) e(string.char) e(string.byte,"abc",0) e(string.byte,"abc",10) e(string.len) e(string.upper) e(string.rep,"ab",3,1)
e(function() return ("x"):bad() end) e(function() return #5 end) e(function() return ("x")+1 end) e(function() return ("10")+1, "3"*"4", 10 .. 20, "0x10"+0, "1e1"*1 end)
