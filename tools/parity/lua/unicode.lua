local U=unicode local u8=U.utf8 local gr=U.grapheme
local function q(...) local r={...} for i=1,select("#",...) do local v=r[i] r[i]=type(v)=="string" and ("%q"):format(v) or tostring(v) end print(table.concat(r," ",1,select("#",...))) end
local all={} for c=0,0xffff do all[#all+1]=u8.char(c) end local S=table.concat(all)
for _,m in ipairs{"ascii","latin1","utf8","grapheme"} do local M=U[m] print(m,md5.sumhexa(M.upper(S)),md5.sumhexa(M.lower(S)),M.len(S))
 for c in ("acdlnpsuwxzACDLNPSUWXZ."):gmatch"." do local s,n=M.gsub(S,(c=="." and "" or "%")..c,"") io.write(c,n," ",md5.sumhexa(s):sub(1,6)," ") end print() end
local T={"héllo wörld","e\u{301}a\u{300}\u{301}x\u{20dd}","\xc0\x80\xe0\x80\x80abc\xf4\x90\x80\x80\xed\xa0\x80","","añb-c]d^e%f","\u{1F600}x\u{10FFFF}\xf4\x90\x83\xbf"}
local P={".","^.","(.)(.)","[é-ö]+","[^a-z]","%w+","%W","(%a*)(%s*)","()","()(.)()",".-$","a?","[%w-]+","[]","[^]]","[a-]","l*","l-o","(.)%1","%bll","é","[e\u{301}]","[\u{301}]","x$","$","","^","%.","[%a%s]*","ö?r","[ö]","\u{301}","(","%","[a","%1","(()","%b","a)", "x*","[%%^]","[^%w]+"}
for _,m in ipairs{"ascii","latin1","utf8","grapheme"} do local M=U[m] for i,s in ipairs(T) do for j,p in ipairs(P) do
 q(m,i,j,pcall(M.find,s,p)) q(pcall(M.match,s,p)) q(pcall(M.gsub,s,p,"<%0%1>")) q(pcall(M.find,s,p,3)) q(pcall(M.find,s,p,-3,true))
 local r={} local ok,e=pcall(function() for a,b in M.gmatch(s,p) do r[#r+1]=tostring(a).."/"..tostring(b) if #r>40 then break end end end) q(ok,e,table.concat(r,","))
 end q(M.len(s),M.reverse(s),M.sub(s,2),M.sub(s,-2),M.sub(s,2,3),M.sub(s,0,0),M.byte(s,1,-1)) q(M.byte(s)) q(M.byte(s,-1)) q(M.upper(s),M.lower(s),M.rep(s,2),M.rep(s,-1)) end end
q(pcall(u8.char,1114367)) q(pcall(u8.char,1114368)) q(pcall(U.latin1.char,256)) q(pcall(u8.char,-1)) q(pcall(u8.gfind,"a","b")) q(pcall(u8.dump,print)) q(#u8.dump(function() end)>10)
q(u8.gsub("hello world","%w+",{hello="X"})) q(u8.gsub("hello world","%w+",function(a) return #a end)) q(u8.gsub("hello","l",function() end)) q(pcall(u8.gsub,"hello","l",function() return {} end)) q(pcall(u8.gsub,"a","a")) q(pcall(u8.gsub,"a","b")) q(u8.gsub("aaa","a","b",2)) q(u8.gsub("abc","%w","%%%0%z"))  q(u8.gsub("abc","b",12))
q(pcall(u8.gsub,"abc","b","%2")) q(pcall(u8.gsub,"a","a",function() error"x" end))
q(pcall(u8.format,"%5.2f",1)) q(u8.format("%d %5d %s %q %x %c %i %u %%",3.7,2.5,"x","a\nb\r\0\"",255,65,-2,7)) q(pcall(u8.format,"%d","x")) q(pcall(u8.format,"%s",{})) q(pcall(u8.format,"%y",1)) q(pcall(u8.format,"%d")) q(u8.format("%s %s",1,2.5)) q(u8.format("%5s|%-5s|%.2s","a","b","cde"))
q(pcall(u8.len)) q(pcall(u8.sub,"a")) q(pcall(u8.sub,"a",{})) q(pcall(u8.find,"a"))
