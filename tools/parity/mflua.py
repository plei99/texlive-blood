"""MFLua parity suite: CLI, hooks, MFbuiltin, runscript, kpse, lpeg, potrace, otfcc, trap, and real fonts."""
import glob, json, os
from run import ROOT

DIST = os.path.join(ROOT, 'texlive-release/texmf-dist')
TRAP = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/triptrap')
MFLUATRAP = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/mfluadir/mfluatrap')
CLOCK = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'TZ': 'UTC'}

EMPTY_HOOKS = '''
for _, k in ipairs({
  "begin_program", "end_program", "PRE_start_of_MF", "PRE_main_control",
  "POST_main_control", "mflua_initialize", "POST_final_cleanup",
  "printpath", "printedges", "PRE_offset_prep", "POST_offset_prep",
  "PRE_make_spec_rhs", "POST_make_spec_rhs", "PRE_make_spec_lhs", "POST_make_spec_lhs",
  "PRE_fill_envelope_rhs", "POST_fill_envelope_rhs", "PRE_fill_envelope_lhs", "POST_fill_envelope_lhs",
  "PRE_fill_spec_rhs", "POST_fill_spec_rhs", "PRE_fill_spec_lhs", "POST_fill_spec_lhs",
  "PRE_move_to_edges", "POST_move_to_edges", "PRE_make_choices", "POST_make_choices",
  "print_retrograde_line", "PRE_make_ellipse", "POST_make_ellipse",
  "print_transition_line_from", "print_transition_line_to",
}) do
  mflua[k] = function() end
end
'''

END_ONLY_PREFIX = '''
mflua.begin_program = function() end
mflua.PRE_start_of_MF = function() end
mflua.mflua_initialize = function() end
mflua.PRE_main_control = function() end
mflua.POST_main_control = function() end
mflua.POST_final_cleanup = function() end
'''


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def mask(data):
    """Bases have an internal layout of their own."""
    return b'a base' if data[:4] in (b'W2MF', b'BLOO') else data


def end_script(body):
    return END_ONLY_PREFIX + 'mflua.end_program = function()\n' + body + '\nend\n'


ALL_HOOKS_SCRIPT = r'''
local B = mflua.MFbuiltin
local counts = {}
local samples = {}
local function rec(name, ...)
  counts[name] = (counts[name] or 0) + 1
  if counts[name] <= 2 then
    local t = {...}
    for i = 1, #t do t[i] = tostring(t[i]) end
    samples[#samples + 1] = name .. "(" .. table.concat(t, ",") .. ")"
  end
end
for _, k in ipairs({
  "begin_program", "PRE_start_of_MF", "PRE_main_control",
  "POST_main_control", "mflua_initialize", "POST_final_cleanup",
  "printpath", "printedges", "PRE_offset_prep", "POST_offset_prep",
  "PRE_make_spec_rhs", "POST_make_spec_rhs", "PRE_make_spec_lhs", "POST_make_spec_lhs",
  "PRE_fill_envelope_rhs", "POST_fill_envelope_rhs", "PRE_fill_envelope_lhs", "POST_fill_envelope_lhs",
  "PRE_fill_spec_rhs", "POST_fill_spec_rhs", "PRE_fill_spec_lhs", "POST_fill_spec_lhs",
  "PRE_move_to_edges", "POST_move_to_edges", "PRE_make_choices", "POST_make_choices",
  "print_retrograde_line", "PRE_make_ellipse", "POST_make_ellipse",
  "print_transition_line_from", "print_transition_line_to",
}) do
  mflua[k] = function(...) rec(k, ...) end
end
mflua.POST_make_choices = function(p)
  rec("POST_make_choices", p)
  local q = B.link(p)
  if counts.POST_make_choices == 1 then
    print("MEM", B.link(q), B.x_coord(q), B.y_coord(q),
          B.left_type(q), B.right_type(q), B.left_x(q), B.left_y(q), B.right_x(q), B.right_y(q))
  end
end
mflua.POST_move_to_edges = function(p)
  rec("POST_move_to_edges", p)
  if counts.POST_move_to_edges == 1 then
    local ce = B.cur_edges()
    print("STATE", ce, B.info(ce), B.cur_exp(), B.mem_top(), B.cur_pen(), B.octant(),
          B.char_code(), B.char_ext(), B.char_wd(), B.char_ht(), B.char_dp(), B.char_ic(),
          B.char_dx(), B.char_dy(), B.designsize(), B.hppp(), B.vppp(), B.x_offset(), B.y_offset(),
          B.granularity(), B.fillin(), B.turning_check(), B.boundary_char(), B.turning_number())
  end
end
mflua.end_program = function()
  print("VER", B.mflua_version(), B.mflua_banner(), B.mflua_developid())
  B.n_sin_cos(65536 * 30)
  local ks = {}
  for k in pairs(counts) do ks[#ks + 1] = k end
  table.sort(ks)
  for _, k in ipairs(ks) do print("HOOK", k, counts[k]) end
  print("SAMPLES", table.concat(samples, ";"))
end
'''

LPEG_SCRIPT = r'''
print("LPEG_VER", lpeg.version())
local P, R, S, V, C, Ct, Cs, Cc, Cp, Cg, Cb, Cf =
  lpeg.P, lpeg.R, lpeg.S, lpeg.V, lpeg.C, lpeg.Ct, lpeg.Cs, lpeg.Cc, lpeg.Cp, lpeg.Cg, lpeg.Cb, lpeg.Cf
local word = R("az", "AZ")^1
local num = R("09")^1 / tonumber
local p1 = Ct((C(word) + num + S(" ,"))^0)
local r1 = lpeg.match(p1, "alpha 42, beta 99")
print("P1", table.concat(r1, "|"))
local p2 = Cs((P("foo") / "BAR" + 1)^0)
print("P2", lpeg.match(p2, "foo1foo2foo"))
local g = P{"S", S = V("E") * -1, E = C(R("09")^1) * ("+" * V("E"))^0}
print("G", table.concat({lpeg.match(g, "1+22+333")}, ","))
local sum = Cf(num * ("+" * num)^0, function(a, b) return a + b end)
print("CF", lpeg.match(sum, "10+20+30+4"))
print("POS", lpeg.match(P("abc") * Cp(), "abcdef"))
print("BACK", lpeg.match(Cg(C(word), "k") * "=" * Cb("k"), "hi=hi"))
local ok, err = pcall(function() return lpeg.P({}) end)
print("ERR", ok, type(err))
'''

KPSE_SCRIPT = r'''
print("KPSE_ENG", kpse.var_value("engine"))
print("KPSE_PLAIN", kpse.find_file("plain.mf", "mf") ~= nil)
print("KPSE_MISSING", kpse.find_file("definitely_no_such_mf_file_xyz.mf", "mf"))
print("KPSE_BRACES", kpse.expand_braces("{a,b}/{1,2}"))
print("KPSE_READ", kpse.readable_file("mflua.lua"))
'''

POTRACE_SCRIPT = r'''
local function dump_paths(label, res)
  if res == nil then print(label, "nil"); return end
  print(label, "n=" .. #res)
  for i, cyc in ipairs(res) do
    local parts = {}
    for j = 1, #cyc do
      local v = cyc[j]
      if type(v) == "number" then parts[j] = string.format("%.6f", v) else parts[j] = tostring(v) end
    end
    print(label .. "[" .. i .. "]", table.concat(parts, ","))
  end
end
-- 16x16 hollow ring with 2x2 island inside
local function make_ring(w, h)
  local stride = math.ceil(w / 8)
  local rows = {}
  for y = 0, h - 1 do
    local bytes = {}
    for bx = 0, stride - 1 do
      local b = 0
      for bit = 0, 7 do
        local x = bx * 8 + bit
        if x < w then
          local on = (x >= 2 and x < w - 2 and y >= 2 and y < h - 2)
          if x >= 5 and x < w - 5 and y >= 5 and y < h - 5 then on = false end
          if x >= 7 and x < w - 7 and y >= 7 and y < h - 7 then on = true end
          if on then b = b + 2^(7 - bit) end
        end
      end
      bytes[#bytes + 1] = string.char(b)
    end
    rows[#rows + 1] = table.concat(bytes)
  end
  return table.concat(rows)
end
local r16 = make_ring(16, 16)
dump_paths("default", mflua.trace.trace(r16, 16, 16))
dump_paths("offs", mflua.trace.trace(r16, 16, 16, {xoffs = 1.5, yoffs = -2.25, potrace_params = {turdsize = 2, alphamax = 1.0, opticurve = 1, opttolerance = 0.2, turnpolicy = 5}}))
for tp = 1, 7 do
  dump_paths("tp" .. tp, mflua.trace.trace(r16, 16, 16, {potrace_params = {turdsize = 0, alphamax = 0.8, opticurve = 0, opttolerance = 0.2, turnpolicy = tp}}))
end
-- Wide bitmap (>64px)
local r70 = make_ring(70, 20)
dump_paths("wide", mflua.trace.trace(r70, 70, 20, {potrace_params = {turdsize = 2, alphamax = 1.0, opticurve = 1, opttolerance = 0.2, turnpolicy = 5}}))
-- Empty & single pixel
dump_paths("empty", mflua.trace.trace(string.rep("\0", 8), 8, 8, {potrace_params = {turdsize = 0}}))
dump_paths("bad_dim", mflua.trace.trace("abc", 8, 8, {potrace_params = {}}))
local ok1, e1 = pcall(mflua.trace.trace, 123, 8, 8)
print("bad_arg1", ok1, type(e1))
'''

# Minimal valid CFF OpenType JSON for OTF build + round-trip dump parity (avoids upstream arm64 subr UB)
MIN_CFF_JSON = '''{
  "head": {"version": 1, "fontRevision": 1, "flags": {"baselineAtY_0": true}, "unitsPerEm": 1000, "created": 3500000000, "modified": 3500000000, "xMin": 0, "xMax": 500, "yMin": 0, "yMax": 700, "macStyle": {}, "lowestRecPPEM": 8, "fontDirectoryHint": 2, "indexToLocFormat": 0, "glyphDataFormat": 0},
  "hhea": {"version": 1, "ascender": 800, "descender": -200, "lineGap": 0, "advanceWidthMax": 600, "minLeftSideBearing": 0, "minRightSideBearing": 0, "xMaxExtent": 500, "caretSlopeRise": 1, "caretSlopeRun": 0, "caretOffset": 0},
  "OS_2": {"version": 4, "xAvgCharWidth": 500, "usWeightClass": 400, "usWidthClass": 5, "fsType": {}, "ySubscriptXSize": 650, "ySubscriptYSize": 600, "ySubscriptXOffset": 0, "ySubscriptYOffset": 75, "ySupscriptXSize": 650, "ySupscriptYSize": 600, "ySupscriptXOffset": 0, "ySupscriptYOffset": 350, "yStrikeoutSize": 50, "yStrikeoutPosition": 300, "sFamilyClass": 0, "panose": [2,0,5,3,0,0,0,0,0,0], "ulUnicodeRange1": {"Basic_Latin": true}, "ulUnicodeRange2": {}, "ulUnicodeRange3": {}, "ulUnicodeRange4": {}, "achVendID": "TEST", "fsSelection": {"regular": true}, "usFirstCharIndex": 65, "usLastCharIndex": 66, "sTypoAscender": 800, "sTypoDescender": -200, "sTypoLineGap": 0, "usWinAscent": 800, "usWinDescent": 200, "ulCodePageRange1": {"latin1": true}, "ulCodePageRange2": {}, "sxHeight": 500, "sCapHeight": 700, "usDefaultChar": 0, "usBreakChar": 32, "usMaxContext": 2},
  "maxp": {"version": 0.5, "numGlyphs": 3},
  "post": {"version": 3, "italicAngle": 0, "underlinePosition": -100, "underlineThickness": 50, "isFixedPitch": false, "minMemType42": 0, "maxMemType42": 0, "minMemType1": 0, "maxMemType1": 0},
  "name": [{"platformID": 3, "encodingID": 1, "languageID": 1033, "nameID": 1, "nameString": "TestCFF"}, {"platformID": 3, "encodingID": 1, "languageID": 1033, "nameID": 6, "nameString": "TestCFF-Regular"}],
  "cmap": {"65": "A", "66": "B"},
  "CFF_": {"version": "1.0", "fontName": "TestCFF-Regular", "fullName": "TestCFF Regular", "familyName": "TestCFF", "weight": "Regular", "fontBBoxLeft": 0, "fontBBoxBottom": 0, "fontBBoxRight": 500, "fontBBoxTop": 700, "privates": {"blueValues": [-10, 0, 700, 710], "stdHW": 60, "stdVW": 70}},
  "glyf": {
    ".notdef": {"advanceWidth": 500, "contours": [[{"x": 50, "y": 0, "on": true}, {"x": 50, "y": 700, "on": true}, {"x": 450, "y": 700, "on": true}, {"x": 450, "y": 0, "on": true}]]},
    "A": {"advanceWidth": 600, "contours": [[{"x": 50, "y": 0, "on": true}, {"x": 300, "y": 700, "on": true}, {"x": 550, "y": 0, "on": true}]], "stemH": [{"position": 0, "width": 60}], "stemV": [{"position": 50, "width": 70}]},
    "B": {"advanceWidth": 580, "contours": [[{"x": 60, "y": 0, "on": true}, {"x": 60, "y": 700, "on": true}, {"x": 400, "y": 700, "on": true}, {"x": 480, "y": 550, "on": false}, {"x": 480, "y": 400, "on": false}, {"x": 400, "y": 350, "on": true}, {"x": 400, "y": 0, "on": true}]]}
  },
  "glyph_order": [".notdef", "A", "B"],
  "GSUB": {
    "languages": {"DFLT_DFLT": {"features": ["liga_00000"]}},
    "features": {"liga_00000": ["lookup_liga"]},
    "lookups": {"lookup_liga": {"type": "gsub_ligature", "flags": {}, "subtables": [{"substitutions": [{"from": ["A", "B"], "to": "A"}]}]}},
    "lookupOrder": ["lookup_liga"]
  },
  "GPOS": {
    "languages": {"DFLT_DFLT": {"features": ["kern_00000"]}},
    "features": {"kern_00000": ["lookup_kern"]},
    "lookups": {"lookup_kern": {"type": "gpos_pair", "flags": {}, "subtables": [{"first": {"A": 1}, "second": {"B": 1}, "matrix": [[0, 0], [0, -40]]}]}},
    "lookupOrder": ["lookup_kern"]
  },
  "GDEF": {"glyphClassDef": {"A": 1, "B": 1}}
}'''


def _make_subr_cff_json():
    """Multi-glyph CFF JSON with shared curves, stems, and long rolled ops for -O2/-O3 subroutinizer parity."""
    font = json.loads(MIN_CFF_JSON)
    # Shared contours exercising doublets, nested rules, singlet >15B rolled ops, and endchar rules
    arch = [
        {"x": 50, "y": 0, "on": True}, {"x": 50, "y": 500, "on": True},
        {"x": 50, "y": 640, "on": False}, {"x": 160, "y": 720, "on": False}, {"x": 300, "y": 720, "on": True},
        {"x": 440, "y": 720, "on": False}, {"x": 550, "y": 640, "on": False}, {"x": 550, "y": 500, "on": True},
        {"x": 550, "y": 0, "on": True}, {"x": 460, "y": 0, "on": True}, {"x": 460, "y": 480, "on": True},
        {"x": 460, "y": 580, "on": False}, {"x": 390, "y": 630, "on": False}, {"x": 300, "y": 630, "on": True},
        {"x": 210, "y": 630, "on": False}, {"x": 140, "y": 580, "on": False}, {"x": 140, "y": 480, "on": True},
        {"x": 140, "y": 0, "on": True},
    ]
    serif = [
        {"x": 20, "y": 0, "on": True}, {"x": 20, "y": 40, "on": True},
        {"x": 200, "y": 40, "on": True}, {"x": 200, "y": 0, "on": True},
    ]
    stems_h = [{"position": 0, "width": 40}, {"position": 630, "width": 90}]
    stems_v = [{"position": 50, "width": 90}, {"position": 460, "width": 90}]
    order = [".notdef", "A", "B"]
    cmap = {"65": "A", "66": "B"}
    for i in range(16):
        name = "G%02d" % i
        order.append(name)
        cmap[str(67 + i)] = name
        dx = (i % 4) * 30
        dy = (i // 4) * 20
        c1 = [{"x": p["x"] + dx, "y": p["y"] + dy, "on": p["on"]} for p in arch]
        c2 = [{"x": p["x"] + dx, "y": p["y"] + dy, "on": p["on"]} for p in serif]
        c3 = [{"x": p["x"] + dx + 380, "y": p["y"] + dy, "on": p["on"]} for p in serif]
        font["glyf"][name] = {
            "advanceWidth": 600 + (i % 3) * 20,
            "contours": [c1, c2, c3] if i % 2 == 0 else [c1, c2],
            "stemH": stems_h,
            "stemV": stems_v,
        }
    font["glyph_order"] = order
    font["cmap"] = cmap
    font["maxp"]["numGlyphs"] = len(order)
    return json.dumps(font)


def cases():
    # 1. CLI flags and error handling
    for n, args in (
        ('version', ['--version']),
        ('help', ['--help']),
        ('bad-opt', ['--no-such-option']),
    ):
        yield 'cli-' + n, {}, args, CLOCK

    yield 'missing-lua', {}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'syntax-err-lua', {'mflua.lua': 'local x = ('}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'runtime-err-lua', {'mflua.lua': 'error("boom")'}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'no-mflua-global', {'mflua.lua': 'mflua = nil'}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'hook-err-lua', {'mflua.lua': EMPTY_HOOKS + 'mflua.end_program = function() error("endboom") end\n'}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK

    # 2. Empty hooks + METAFONT options (-jobname, -output-directory, -recorder, -file-line-error, -8bit)
    yield 'empty-logo10', {'mflua.lua': EMPTY_HOOKS}, ['-ini', '-interaction=nonstopmode', '\\input plain; mode:=localfont; mode_setup; input logo10; end.'], CLOCK
    yield 'empty-recorder', {'mflua.lua': EMPTY_HOOKS}, ['-ini', '-recorder', '-jobname=myjob', '-interaction=nonstopmode', '\\input plain; mode:=localfont; mode_setup; input logo10; end.'], CLOCK
    yield 'empty-outdir', {'mflua.lua': EMPTY_HOOKS, 'sub': None}, ['-ini', '-output-directory=sub', '-interaction=nonstopmode', '\\input plain; mode:=localfont; mode_setup; input logo10; end.'], CLOCK
    yield 'empty-fle', {'mflua.lua': EMPTY_HOOKS, 'bad.mf': 'x = );\nend.\n'}, ['-ini', '-file-line-error', '-interaction=nonstopmode', 'bad.mf'], CLOCK
    yield 'empty-halt', {'mflua.lua': EMPTY_HOOKS, 'bad.mf': 'x = );\nmessage "after";\nend.\n'}, ['-ini', '-halt-on-error', '-interaction=nonstopmode', 'bad.mf'], CLOCK

    # 3. All 32 hooks + 37 MFbuiltin getters on real curves, pens, ellipses, edges
    mf_shapes = r'''
    input plain;
    mode := localfont; mode_setup;
    beginchar(65, 10pt#, 10pt#, 0);
      pickup pencircle scaled 1.5pt rotated 30;
      draw (10,10)..(50,80)..(90,10)..cycle;
      fill (20,20)--(40,60)--(60,20)--cycle;
      pickup pensquare xscaled 2pt yscaled 1pt rotated 15;
      draw (5,50)--(95,50);
    endchar;
    end.
    '''
    yield 'all-hooks-mfbuiltin', {'mflua.lua': ALL_HOOKS_SCRIPT, 'shapes.mf': mf_shapes}, ['-ini', '-interaction=nonstopmode', 'shapes.mf'], CLOCK

    # 4. runscript primitive (return string, number, nil, errors, MFbuiltin, lpeg, kpse)
    rs_mf = r'''
    string s;
    s := runscript "return 'hello_' .. tostring(6*7)";
    message s;
    s := runscript "return 12345";
    message s;
    s := runscript "return nil";
    message ("[" & s & "]");
    s := runscript "return mflua.MFbuiltin.mflua_version() .. ':' .. mflua.MFbuiltin.mflua_developid()";
    message s;
    s := runscript "return lpeg.match(lpeg.C(lpeg.R('az')^1), 'abc123')";
    message s;
    s := runscript "local bad = (";
    s := runscript "error('rsfail')";
    end.
    '''
    yield 'runscript', {'mflua.lua': EMPTY_HOOKS, 'rs.mf': rs_mf}, ['-ini', '-interaction=nonstopmode', 'rs.mf'], CLOCK

    # 5. Real upstream 124 KB mfluatrap/mflua.lua on logo10 & cmr10
    real_lua = read(os.path.join(MFLUATRAP, 'mflua.lua'))
    yield 'real-logo10', {'mflua.lua': real_lua}, ['-ini', '-interaction=nonstopmode', '\\input plain; mode:=localfont; mode_setup; input logo10; end.'], CLOCK
    yield 'real-cmr10', {'mflua.lua': real_lua}, ['-ini', '-interaction=nonstopmode', '\\input plain; mode:=localfont; mode_setup; input cmr10; end.'], CLOCK

    # 6. kpse, lpeg, potrace bindings
    yield 'kpse', {'mflua.lua': end_script(KPSE_SCRIPT)}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'lpeg', {'mflua.lua': end_script(LPEG_SCRIPT)}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'potrace', {'mflua.lua': end_script(POTRACE_SCRIPT)}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK

    # 7. otfcc: all distribution TTFs (dump + build --keep-modified-time + round-trip)
    ttfs = sorted(glob.glob(os.path.join(DIST, 'fonts/truetype/**/*.ttf'), recursive=True))
    for p in ttfs:
        base = os.path.basename(p)[:-4]
        body = (
            'mflua.otf.dump({"-o", "a.json", %r})\n'
            'mflua.otf.build({"--keep-modified-time", "-o", "b.ttf", "a.json"})\n'
            'mflua.otf.dump({"-o", "c.json", "b.ttf"})\n'
        ) % p
        yield 'otf-ttf-' + base, {'mflua.lua': end_script(body)}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK

    # 8. otfcc: CFF OTF build + round-trip dump + options (-O0, -O1, -O2, -O3, --subroutinize, --short-post, --dummy-dsig, --force-cid, --merge-features, --stub-cmap4)
    cff_body = (
        'mflua.otf.build({"--keep-modified-time", "-O1", "-o", "out1.otf", "in.json"})\n'
        'mflua.otf.dump({"--pretty", "-o", "rt1.json", "out1.otf"})\n'
        'mflua.otf.build({"--keep-modified-time", "-O0", "--short-post", "--dummy-dsig", "--merge-features", "--stub-cmap4", "-o", "out2.otf", "in.json"})\n'
        'mflua.otf.build({"--keep-modified-time", "-O1", "--force-cid", "-o", "out_cid.otf", "in.json"})\n'
        'mflua.otf.dump({"-o", "rt_cid.json", "out_cid.otf"})\n'
    )
    yield 'otf-cff-roundtrip', {'mflua.lua': end_script(cff_body), 'in.json': MIN_CFF_JSON}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK

    # 8b. otfcc: CFF subroutinization (-O2, -O3, --subroutinize, --verbose) with repeated contours, curves, and stems
    # (Skip dumping the subroutinized OTFs here because upstream's arm64 CFF reader hits UB/SIGBUS on subrs.)
    subr_json = _make_subr_cff_json()
    subr_no_otl = json.loads(subr_json)
    for k in ('GSUB', 'GPOS', 'GDEF'):
        subr_no_otl.pop(k, None)
    subr_body = (
        'mflua.otf.build({"--keep-modified-time", "-O1", "--subroutinize", "-o", "subr1.otf", "subr.json"})\n'
        'mflua.otf.build({"--keep-modified-time", "-O2", "-o", "subr2.otf", "subr.json"})\n'
        'mflua.otf.build({"--keep-modified-time", "-O3", "-o", "subr3.otf", "subr.json"})\n'
        'mflua.otf.build({"--keep-modified-time", "-O2", "--verbose", "-o", "subr_v.otf", "subr_plain.json"})\n'
    )
    yield 'otf-cff-subroutinize', {'mflua.lua': end_script(subr_body), 'subr.json': subr_json, 'subr_plain.json': json.dumps(subr_no_otl)}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK

    # 9. otfcc: dump options & CLI flags & error cases
    marvo = os.path.join(DIST, 'fonts/truetype/public/marvosym/marvosym.ttf')
    for name, call in (
        ('dump-version', 'mflua.otf.dump({"--version"})'),
        ('dump-help', 'mflua.otf.dump({"--help"})'),
        ('build-version', 'mflua.otf.build({"--version"})'),
        ('build-help', 'mflua.otf.build({"--help"})'),
        ('dump-pretty', 'mflua.otf.dump({"--pretty", "-o", "o.json", %r})' % marvo),
        ('dump-ugly', 'mflua.otf.dump({"--ugly", "-o", "o.json", %r})' % marvo),
        ('dump-hex-cmap', 'mflua.otf.dump({"--hex-cmap", "-o", "o.json", %r})' % marvo),
        ('dump-dec-cmap', 'mflua.otf.dump({"--decimal-cmap", "-o", "o.json", %r})' % marvo),
        ('dump-no-go-hints', 'mflua.otf.dump({"--ignore-glyph-order", "--ignore-hints", "-o", "o.json", %r})' % marvo),
        ('dump-name-hash', 'mflua.otf.dump({"--name-by-hash", "-o", "o.json", %r})' % marvo),
        ('dump-name-gid', 'mflua.otf.dump({"--name-by-gid", "--glyph-name-prefix", "px_", "-o", "o.json", %r})' % marvo),
        ('dump-instr-bytes', 'mflua.otf.dump({"--instr-as-bytes", "--add-bom", "-o", "o.json", %r})' % marvo),
        ('dump-verbose', 'mflua.otf.dump({"--verbose", "-o", "o.json", %r})' % marvo),
        ('dump-quiet', 'mflua.otf.dump({"-q", "-o", "o.json", %r})' % marvo),
        ('dump-stdout', 'mflua.otf.dump({%r})' % marvo),
        ('dump-bad-ttc', 'mflua.otf.dump({"-n", "9", "-o", "o.json", %r})' % marvo),
        ('dump-missing', 'mflua.otf.dump({"-o", "o.json", "no_such_font.ttf"})'),
        ('dump-noarg', 'mflua.otf.dump({"-q"})'),
        ('dump-bad-lua-arg', 'mflua.otf.dump(123)'),
        ('dump-empty-tbl', 'mflua.otf.dump({})'),
        ('build-no-out', 'mflua.otf.build({"in.json"})'),
        ('build-missing-in', 'mflua.otf.build({"-o", "o.ttf", "no_such.json"})'),
        ('build-bad-lua-arg', 'mflua.otf.build("nope")'),
        ('build-empty-tbl', 'mflua.otf.build({})'),
    ):
        yield 'otf-' + name, {'mflua.lua': end_script(call), 'in.json': MIN_CFF_JSON}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK

    # 10. Damaged / truncated SFNT files
    marvo_bytes = read(marvo)
    yield 'otf-dump-truncated-hdr', {'mflua.lua': end_script('mflua.otf.dump({"-o", "o.json", "trunc.ttf"})'), 'trunc.ttf': marvo_bytes[:32]}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'otf-dump-truncated-mid', {'mflua.lua': end_script('mflua.otf.dump({"-o", "o.json", "trunc.ttf"})'), 'trunc.ttf': marvo_bytes[:2048]}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'otf-dump-empty-file', {'mflua.lua': end_script('mflua.otf.dump({"-o", "o.json", "empty.ttf"})'), 'empty.ttf': b''}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'otf-dump-garbage', {'mflua.lua': end_script('mflua.otf.dump({"-o", "o.json", "bad.ttf"})'), 'bad.ttf': b'NOT_A_FONT_AT_ALL_12345'}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
    yield 'otf-dump-bad-ttc-hdr', {'mflua.lua': end_script('mflua.otf.dump({"-o", "o.json", "bad.ttc"})'), 'bad.ttc': b'ttcf\x00\x01\x00\x00\x00\x00\x00\x05'}, ['-ini', '-interaction=nonstopmode', '\\end.'], CLOCK
