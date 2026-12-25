-- training for mflua and mfluajit: hooks that look at the paths and pens of a font, and at the end programs in Lua alone
local B, seen, sum = mflua.MFbuiltin, {}, 0
local function note(name) return function(p) seen[name] = (seen[name] or 0) + 1 end end
for k in ("begin_program PRE_start_of_MF PRE_main_control POST_main_control mflua_initialize POST_final_cleanup printpath printedges PRE_offset_prep POST_offset_prep PRE_make_spec_rhs POST_make_spec_rhs PRE_make_spec_lhs POST_make_spec_lhs PRE_fill_envelope_rhs POST_fill_envelope_rhs PRE_fill_envelope_lhs POST_fill_envelope_lhs PRE_fill_spec_rhs POST_fill_spec_rhs PRE_fill_spec_lhs POST_fill_spec_lhs PRE_move_to_edges POST_move_to_edges PRE_make_choices POST_make_choices print_retrograde_line PRE_make_ellipse POST_make_ellipse print_transition_line_from print_transition_line_to"):gmatch("%S+") do mflua[k] = note(k) end
function mflua.POST_make_choices(p)
  local q = p
  repeat
    local n = B.link(q)
    sum = (sum + B.x_coord(q) + 3 * B.y_coord(q) + B.right_x(q) + B.right_y(q) + B.left_x(n) + B.left_y(n)) % 1000003
    q = n
  until q == p or q == 0 or B.right_type(q) == 0
end
function mflua.end_program()
  local names = {} for k, n in pairs(seen) do names[#names + 1] = k .. "=" .. n end table.sort(names) print(table.concat(names, " "), sum)
  for _, part in ipairs { "code", "data" } do dofile((jit and "jit_" or "lua_") .. part .. ".lua") end
end
