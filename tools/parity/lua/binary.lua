-- fio and sio: every reader over bytes with and without the top bit, from strings and from files
local readers = { "readcardinal1", "readcardinal2", "readcardinal3", "readcardinal4", "readcardinal1le", "readcardinal2le", "readcardinal3le", "readcardinal4le",
    "readinteger1", "readinteger2", "readinteger3", "readinteger4", "readinteger1le", "readinteger2le", "readinteger3le", "readinteger4le",
    "readfixed2", "readfixed4", "read2dot14" }
local text = "\0\0\1\2\127\255\255\255\128\0\0\0\255\244\128\0\192\0\64\0\255\255\255\255\1"
local f = io.open("bytes", "wb") f:write(text) f:close()
f = io.open("bytes", "rb")
for _, name in ipairs(readers) do
    local out = {}
    for i = 1, #text + 1 do out[#out + 1] = tostring(sio[name](text, i)) end
    print("sio", name, table.concat(out, " "))
    out = {}
    for i = 0, #text do f:seek("set", i) out[#out + 1] = tostring(fio[name](f)) .. "@" .. f:seek() end
    print("fio", name, table.concat(out, " "))
end
for _, name in ipairs { "readcardinaltable", "readintegertable" } do
    for width = 1, 4 do
        f:seek("set", 3)
        print(name, width, table.concat(fio[name](f, 5, width), " "), table.concat(sio[name](text, 4, 5, width), " "))
    end
end
f:close()
