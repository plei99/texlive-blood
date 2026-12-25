local m = require("mime.core")
local function q(...) local t = {} for i=1,select('#',...) do local v=select(i,...) t[i]=type(v)=='string' and string.format('%q',v) or tostring(v) end print(table.concat(t,' ')) end
print(m._VERSION, mime == m)
local s = "a\r\nb =c\t\r\nLong \200\255 text\0 with\rthings  \r\n.\r\n..\n\n\r\rend \t"
for _,f in ipairs{'b64','unb64','qp','unqp'} do
  for n=0,#s do q(f, m[f](s:sub(1,n))) q(f, m[f](s:sub(1,n), s:sub(n+1))) end
  q(m[f]()) q(m[f](nil,'x')) q(m[f]('')) q(m[f]('','')) q(m[f](12)) q(pcall(m[f],{}))
end
q(m.qp('a\r\nb','c\r\n','<br>')) q(m.qp('a\r\nb',nil,'<br>'))
q(m.unb64('YWJj')) q(m.unb64('YW==Jj')) q(m.unb64('YWI=','YWJj!!Y')) q(m.unb64('=20=3d=xx=\r\n')) q(m.unqp('=20=3d=xx=\r\na\1b')) q(m.unqp('=00a'))
for _,f in ipairs{'wrp','qpwrp'} do
  for n=0,8 do q(m[f](n, 'abc=20def\r\nghijk==\nlmn', 7)) end
  q(m[f](3)) q(m[f](3,nil,3)) q(m[f](2.7,'abcdef',3.9)) q(pcall(m[f])) q(pcall(m[f],1,{})) q(m[f](1,('x'):rep(200)))
end
for _,c in ipairs{0,13,10,5} do q(m.eol(c,"\r\n\n\ra\r\r\n\n\nb\r")) q(m.eol(c,"\na",'!')) q(m.eol(c)) end
q(pcall(m.eol,1.5,'')) for i=0,3 do q(m.dot(i,'.\r\n.a\n.\r\n..')) q(m.dot(i)) end
-- on top of it
local ltn12=require'ltn12'
for _,e in ipairs{'base64','quoted-printable'} do
  local out={} local src=ltn12.source.string(s:rep(50))
  ltn12.pump.all(ltn12.source.chain(src, ltn12.filter.chain(mime.encode(e), mime.wrap(e))), (ltn12.sink.table(out)))
  local t=table.concat(out) q(t:sub(1,500), #t)
  local back={} ltn12.pump.all(ltn12.source.chain(ltn12.source.string(t), mime.decode(e)), (ltn12.sink.table(back)))
  print(table.concat(back)==s:rep(50))
end
q(pcall(mime.encode,'nix')) q(mime.normalize()("a\nb")) q(mime.stuff()(".a\r\n."))
local u=require'socket.url'
local p=u.parse("http://me:pw@www.example.com:80/cgi/a;b?q=1#frag") local k={} for a,b in pairs(p) do k[#k+1]=a..'='..tostring(b) end table.sort(k) print(table.concat(k,' '))
print(u.build(p), u.absolute("http://a/b/c/d;p?q","../g"), u.escape("a b/c"), u.unescape("%41%20"))
local mb=mbox.parse_message("From: A <a@b.c>\nSubject: x\n y\n\nbody") print(mb.headers.from, mb.headers.subject, mb.body)
