print(status.banner,status.kpse_used,status.shell_escape,status.luatex_engine,status.luatex_version)
print(getmetatable(status) and "meta", status.shell_escape, status.nosuch, pcall(function() status.x=1 end))
for k,v in pairs(getmetatable(status) or {}) do print(k,type(v)) end
print(getmetatable(lua) and "lm", lua.version, lua.startupfile, lua.getstacktop(1,2,3), lua.getcalllevel(), lua.getcodepage())
for k,v in pairs(lua) do print(k,type(v), getmetatable(v) and "m") end
lua.name[3]="x" print(pcall(function() return lua.name[3] end), lua.getluaname(3)) lua.setluaname(3,"q") print(lua.getluaname(3),lua.getluaname(70000)) lua.setluaname(3,nil) print(lua.getluaname(3))
print(pcall(function() return lua.name.a end)) print(pcall(function() lua.name.a=2 end))
lua.bytecode[2]=function(...) return ... , 5 end print(lua.bytecode[2](7), lua.getbytecode(2)==lua.bytecode[2], lua.bytecode[9])
print(pcall(function() lua.bytecode[2]=5 end)) print(pcall(lua.setbytecode,-1,nil))
print(pcall(function() return lua.bytecode.a end))
print(lua.get_functions_table()==lua.get_functions_table(), #lua.newtable(4,4), pcall(lua.newtable))
texio.write("a","b\n") texio.write("log","c\n") texio.write("term","d\n") texio.write_nl("e") texio.write_nl("term and log","f",3) texio.write_nl("term","g","h\n") print(pcall(texio.write)) print(pcall(texio.write,{})) print(pcall(texio.write,{},"x")) texio.write("log\n") texio.write(3,"y\n") texio.write(1)
print(pcall(status.setexitcode,3)) print(status.resetmessages())
print(sio.readcardinal4("\255\1\2\3",1), sio.readcardinal4le("\255\1\2\253",1), sio.readinteger4("\255\1\2\3",1),sio.readfixed4("\255\1\2\3",1),sio.readfixed2("\255\1",1),sio.read2dot14("\255\1",1),sio.readcardinal1("abc",9),sio.readcardinal1("abc",0))
