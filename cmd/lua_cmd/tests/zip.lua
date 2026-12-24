
local function P(...) local r={...} for i=1,select("#",...) do r[i]=tostring(r[i]):gsub("0x%x+","P") end print(table.unpack(r,1,select("#",...))) end
for _,n in ipairs{"luazip.zip","luazip","a3.zip","a3.ext3","none"} do
 local z,e=zip.open(n) P(n,z,e)
 if z then for f in z:files() do print(f.filename,f.compressed_size,f.compression_method,f.uncompressed_size) local g,e=z:open(f.filename) P(g,e) if g then local a=g:read("*a") print(#a,md5.sumhexa(a)) print(g:seek("set",0)) for l in g:lines() do io.write("[",l,"]") end print() print(g:seek("set",2),g:read(3),g:read(0),g:seek(),g:seek("end"),g:seek("end",-2),g:read(9),g:read(1),g:read(),g:read("*a")) print(pcall(g.read,g,"x"),pcall(g.read,g,"*n")) P(g:close(),g) print(pcall(g.close,g)) print(pcall(g.read,g)) end end
 P(z:open("nosuch")) P(zip.type(z)) P(z:close()) P(z,zip.type(z)) print(pcall(z.close,z)) print(pcall(z.files,z)) print(pcall(z.open,z,"a")) end end
print(pcall(zip.type,3)) print(pcall(zip.open)) print(pcall(zip.close))
for _,a in ipairs{{"a2/b2/c2.txt"},{"a.txt"},{"luazip/README"},{"a2/b2/c2.txt","ext2"},{"a3/b3/c3.txt","ext3"},{"a3/b3/c3.txt",{"zip","ext3"}},{"luazip/luazip.h"},{"t"},{"a3.ext3"}} do local f,e=zip.openfile(a[1],a[2]) P(f,e) if f then print(#f:read("*a")) f:close() end end
