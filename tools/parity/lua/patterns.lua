print(("a.b"):find("%."), ("a.b"):find("%.b"),("a.b"):match("a%.b"),("a.b"):find("[%.]"),("a%b"):find("%%"))
for _,x in ipairs{"[a","%","(a","a)","%1","(a)%2","%b","%f","[]","[^]","[]]","%f[","[a-","[%","[a-]","%bx"} do print(x,pcall(string.find,"a",x)) print(x,pcall(string.find,"ab",x)) end
for _,x in ipairs{"%2","%","%1","%0","%x"} do print(x,pcall(string.gsub,"a","a",x)) end
