local s = require'socket'
local function q(...) local t = {} for i=1,select('#',...) do local v=select(i,...) t[i]=type(v)=='string' and string.format('%q',v) or type(v)=='userdata' and tostring(v):gsub('0x%x+','P') or tostring(v) end print((table.concat(t,' '):gsub('0x%x+','P'))) end
local function r3(a,b,c,d) q(a,b,c,type(d)) end
q(s._VERSION,s._DEBUG,s.BLOCKSIZE,s._SETSIZE,s._DATAGRAMSIZE,s._SOCKETINVALID)
q(s.skip(1,2,3,4)) q(s.skip(5,1)) q(s.skip(0,1))  q(type(s.gettime()), s.gettime()>1e9)
local t=s.gettime() s.sleep(0.05) q(s.gettime()-t>=0.05)
local srv=s.tcp() q(srv, srv:getfamily(), srv:getfd()) q(srv:setoption('reuseaddr',true)) q(srv:getoption('reuseaddr'))
q(srv:bind('127.0.0.1',0)) q(srv:setoption('reuseaddr',true)) q(srv:getoption('reuseaddr')) q(srv:listen()) q(srv) q(srv:getfamily())
local ip,port,fam=srv:getsockname() q(ip,type(port),fam, tonumber(port)>0) q(srv:getpeername())
for _,o in ipairs{'keepalive','reuseport','tcp-nodelay','linger','error','ipv6-v6only'} do local ok,v=pcall(srv.getoption,srv,o) q(o,ok,type(v)=='table' and v.on or v) end
q(pcall(srv.setoption,srv,'nix',1)) q(pcall(srv.setoption,srv,'keepalive',1)) q(pcall(srv.setoption,srv,'linger',{})) q(pcall(srv.setoption,srv,'linger',{on=true})) q(pcall(srv.setoption,srv,'linger',{on=true,timeout=3})) q(srv:setoption('ipv6-v6only',true))
q(srv:gettimeout()) q(srv:settimeout(0.05)) q(srv:accept()) q(srv:settimeout(2,'t')) q(srv:gettimeout()) q(pcall(srv.settimeout,srv,1,'x'))
local c=s.tcp() q(c:settimeout(1)) q(c:connect('127.0.0.1',port)) q(c)
local a=srv:accept() q(a) a:settimeout(1)
q(a:getsockname()==ip) local x,y,z=c:getpeername() q(x,math.type(y),z)
r3(c:send("line 1\r\nline 2\nrest of\0 it 12345")) r3(c:send("abcdef",2,4)) r3(c:send("abcdef",-2)) r3(c:send("abc",3,2)) r3(c:send(12))
r3(a:receive()) q(a:dirty()) r3(a:receive('*l','pre')) r3(a:receive(7)) r3(a:receive(3,'12345')) r3(a:receive(0)) r3(a:receive(8,'ab'))
q((a:getstats())) q((c:getstats())) q(a:setstats(1,2,3)) q((a:getstats()))
a:settimeout(0.05) r3(a:receive()) r3(a:receive()) r3(a:receive(5,'xy')) q(pcall(a.receive,a,'*x')) q(pcall(a.receive,a,-1))
local r,w,e=s.select({a,srv},{c},0.1) q(#r,#w,w[c],e) c:send('more\n') r,w,e=s.select({a,srv},nil,1) q(#r,#w,r[a],e) r3(a:receive()) r,w,e=s.select({a,srv},nil,0.02) q(#r,#w,e) c:send('m\nn\n') r3(a:receive()) r,w,e=s.select({a},nil,1) q(#r,r[1]==a,e) r3(a:receive())
q(pcall(s.select,1)) q(pcall(s.select,nil,2)) q(pcall(s.select,nil,nil,'x')) q(s.select(nil,nil,0.01))
q(c:shutdown('send')) r3(a:receive('*a')) r3(a:receive('*a')) q(pcall(c.shutdown,c,'foo')) q(a:close()) r3(a:receive()) r3(a:send('x')) r3(c:receive()) q(c:close()) q(c:close()) q(c:getfd()) q(c:getsockname())
q(pcall(c.accept,c)) q(pcall(c.bind,c,'127.0.0.1',0)) q(pcall(srv.send,srv,'x')) q(pcall(srv.close,1)) q(pcall(srv.close)) q(pcall(srv.send,nil,'x')) srv:close()
q(s.connect('127.0.0.1',1)) q(s.connect('nosuch.invalid',80)) q(s.tcp():connect('127.0.0.1','nosuchservice')) q(s.tcp6()) q(s.tcp4():getfamily()) q(pcall(s.connect,'a',1,nil,nil,'nix')) q(pcall(s.connect))
q(s.dns.toip('localhost')) q(s.dns.toip('nosuch.invalid')) q(s.dns.gethostname()==io.popen'hostname':read()) local h,i=s.dns.tohostname('127.0.0.1') q(h,i.name,i.ip[1]) 
for _,v in ipairs(s.dns.getaddrinfo('localhost')) do q(v.family,v.addr) end for _,v in ipairs(s.dns.getaddrinfo('::1')) do q(v.family,v.addr) end q(s.dns.getaddrinfo('nosuch.invalid')) q(pcall(s.dns.getnameinfo)) local n,v=s.dns.getnameinfo('127.0.0.1','80') q(n[1],v) q(select(2,s.dns.getnameinfo(nil,'http')))
local try=s.newtry(function() print'closing' end) local f=s.protect(function(...) local a=try(...) return a,2 end)
q(f(1)) q(f(nil,'oops',3)) q(f(false)) q(pcall(s.protect(function() error('real') end))) q(pcall(s.protect(function() error({}) end))) q(pcall(try,nil,'x')) q(s.newtry()(1,2,3)) q(s.protect(function() end)())
local co=coroutine.wrap(s.protect(function() local x=coroutine.yield(1) s.try(nil,x) end)) q(co()) q(co('err'))
-- the modules on top
local b=assert(s.bind('127.0.0.1',0)) local _,p=b:getsockname() b:settimeout(2)
local http=require'socket.http' http.TIMEOUT=2 
q(http.request('http://127.0.0.1:1/')) q(pcall(http.request,'nix://a')) q(#s.sourcet>=0 or 1)
