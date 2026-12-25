local d=os.tmpname() os.remove(d) local cwd=lfs.currentdir()
local function p(...) local r={...} for i=1,select("#",...) do r[i]=tostring(r[i]):gsub(d:gsub("%p","%%%0"),"TMP"):gsub("0x%x+","P") end print(table.concat(r,"\t",1,select("#",...))) end
p(lfs.mkdir(d)) p(lfs.mkdir(d)) p(lfs.mkdir("/nosuch/a")) p(lfs.mkdirp(d.."/a/b/c")) p(lfs.mkdirp(d.."/a/b/c")) p(lfs.mkdirp("")) p(lfs.isdir(d.."/a/b"),lfs.isfile(d.."/a/b"),lfs.isdir("/nosuch"),lfs.isfile("/nosuch"))
p(lfs.chdir(d)) p(#lfs.currentdir()>5) p(lfs.chdir("nosuch")) p(pcall(lfs.chdir))
local f=io.open("f","w") f:write("hello") f:close() p(lfs.touch("f",1000000,2000000)) p(lfs.touch("nosuch")) p(lfs.touch("f",1000000.7)) p(lfs.attributes("f","access"),lfs.attributes("f","modification")) p(pcall(lfs.touch,"f",{})) p(lfs.touch("f",5,2000000))
p(lfs.link("f","g")) p(lfs.link("f","h",true)) p(lfs.link("nosuch","i",true)) p(lfs.link("nosuch","j")) p(lfs.link("f","g"))
for _,n in ipairs{"f","g","h","i","a","nosuch","."} do for _,fn in ipairs{"attributes","symlinkattributes"} do for _,m in ipairs{"mode","nlink","size","permissions","blocks","blksize","rdev","target","modification"} do p(n,fn,m,pcall(lfs[fn],n,m)) end
 local t,e,c=lfs[fn](n) p(t and "t",e,c) if t then local k={} for a,b in pairs(t) do if a~="ino" and a~="dev" and a~="change" and a~="access" and a~="modification" then k[#k+1]=a.."="..tostring(b) end end table.sort(k) p(table.concat(k," ")) end end p(lfs.readlink(n)) p(lfs.isfile(n),lfs.isdir(n),lfs.shortname(n)) end
local t={} p(lfs.attributes("f",t)==t,t.size) p(pcall(lfs.attributes)) p(pcall(lfs.attributes,"f",12)) p(lfs.attributes("/dev/null","mode"))
local n={} for a in lfs.dir(".") do n[#n+1]=a end table.sort(n) p(table.concat(n," "))
local it,ob=lfs.dir(".") p(type(it),ob) p(type(it(ob)),type(ob:next())) p(ob:close()) p(pcall(ob.next,ob)) p(pcall(it,ob)) p(ob:close()) p(pcall(it)) p(pcall(lfs.dir,"nosuch")) p(pcall(lfs.dir,"f")) p(pcall(lfs.dir)) for a in lfs.dir(".") do for b in lfs.dir(a=="f" and "." or ".") do end end
local f=io.open("f","r+") p(lfs.lock(f,"w")) p(lfs.unlock(f)) p(lfs.lock(f,"r",1,2)) p(pcall(lfs.lock,f,"x")) p(pcall(lfs.lock,f)) p(pcall(lfs.lock,"f","r")) p(lfs.setmode(f,"text")) p(pcall(lfs.setmode,f,"x")) p(pcall(lfs.setmode,f)) f:close() p(pcall(lfs.lock,f,"w")) p(pcall(lfs.unlock,f)) p(pcall(lfs.setmode,f,"text"))
local l=lfs.lock_dir(d) p(l) p(lfs.lock_dir(d)) p(l:free()) p(l:free()) p(lfs.lock_dir(d)) p(lfs.lock_dir("/nosuch")) p(pcall(l.free)) 
p(lfs.rmdir("a")) p(lfs.rmdir("a/b/c")) p(lfs.rmdir("nosuch")) p(lfs.rmdir("f")) p(pcall(lfs.rmdir)) p(getmetatable(ob).__name, getmetatable(l).__name)
lfs.chdir(cwd) os.execute("rm -rf "..d)
