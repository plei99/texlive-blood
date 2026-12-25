print(os.execute()) print(os.execute("exit 3")) print(os.execute("true")) print(os.spawn("true")) print(os.spawn({"sh","-c","exit 4"})) print(os.spawn("nosuchcmd")) print(os.exec("nosuchcmd"))
print(status.shell_escape,status.safer_option,status.kpse_used,status.luadebug_option) print(os.type,os.name) for k,v in pairs(os.uname()) do print(k,v) end
print(io.popen("echo hi"):read("a")) local p=io.popen("exit 5") print(p:close()) print(io.close()) print(io.stdout:close()) print(io.open("nofile")) print(pcall(io.open,"x","q")) print(io.stdin,io.type(io.stdin),io.type(5))
print(package.path) print(package.cpath) print(package.config) print(#package.searchers,package.loaders==package.searchers) for k in pairs(package) do print(k) end
print(pcall(require,"nomod.sub")) print(os.setenv("FOO","bar"),os.getenv("FOO"),os.getenv("NOPE")) print(os.env.HOME~=nil) print(os.tmpdir("abc")) print(os.setlocale()) print(os.setlocale("xx")) print(os.selfdir) print(arg[0],#arg,arg[-1]) print(...)
for k,v in pairs(getmetatable(io.stdin)) do print(k,v) end
print(debug.getregistry()._LOADED==package.loaded)
