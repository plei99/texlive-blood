for i=1,3 do print(pcall(tonumber,12,10)) print(pcall(load,5)) print(pcall(string.rep)) print(pcall(math.floor,{})) print(pcall(tostring)) print(pcall(select,0)) print(pcall(tonumber)) print(pcall(rawset)) end
print(select(2,pcall(tonumber,12,10)))
