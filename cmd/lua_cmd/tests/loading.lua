print(package.path) print(package.cpath)
print(pcall(require,"nope.x"))
local names={} for k in pairs(debug) do names[#names+1]=k end table.sort(names) print(table.concat(names," "))
print(#arg, arg[0]) print(os.selfdir)
local t=debug.getinfo(1) for _,k in ipairs{"source","short_src","what","currentline","linedefined","lastlinedefined","nups","nparams","isvararg","istailcall","name","namewhat"} do io.write(k,"=",tostring(t[k])," ") end print()
print(debug.getinfo(print).what, debug.getinfo(print).short_src,debug.getinfo(print).nups, debug.getinfo(tonumber).nups)
print(pcall(debug.getinfo,1,"X"))
-- package.loadlib and package.cpath error parity
local function m(...) local t={} for i=1,select('#',...) do t[i]=tostring(select(i,...)):gsub('0x%x+','ADDR') end print(table.concat(t,'\t')) end
m(package.loadlib('/no/such/lib.so', 'luaopen_foo'))
m(package.loadlib('/no/such/lib.so', '*'))
m(pcall(package.loadlib))
m(pcall(package.loadlib, 'x'))
m(package.loadlib('/usr/lib/libSystem.B.dylib', '*'))
m(package.loadlib('/usr/lib/libSystem.B.dylib', 'no_such_sym_xyz'))
local f = package.loadlib('/usr/lib/libSystem.B.dylib', 'strlen')
m(type(f))
local oldc = package.cpath
package.cpath = '/usr/lib/?.B.dylib'
m(pcall(require, 'libSystem'))
m(pcall(require, 'libSystem.sub'))
local h = io.open('badmod.so', 'wb') h:write('not a mach-o') h:close()
package.cpath = './?.so'
m(pcall(require, 'badmod'))
m(pcall(require, 'badmod.sub'))
os.remove('badmod.so')
package.cpath = oldc
