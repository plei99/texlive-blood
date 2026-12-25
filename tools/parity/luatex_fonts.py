"""Fonts with wide characters for luatex.py: OpenType and TrueType files of the tree and of macOS, defined by Lua code."""
import glob, os, random, struct

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'texlive-release/texmf-dist/fonts/')
START = r'\outputmode1 \scrollmode \directlua{tex.enableprimitives("",tex.extraprimitives())}'

# draws glyphs instead of the file: the programs of compact and TrueType fonts, or their widths
PROVIDER = r'''
callback.register("glyph_stream_provider", function(f, g, kind, old)
  texio.write_nl("log", "glyph " .. f .. " " .. g .. " " .. kind .. " " .. tostring(old))
  if kind == 1 then return g % 3 == 0 and "\139\14" or "\239\139\21\239\6\" .. 140 + g % 100 .. "\7\14" end
  if kind == 2 then return g % 3 == 0 and "" or "\0\1\0\0\0\0\0\100\0\100\0\2\0\0\1\1\1\0\0\100\0\0\0\0\0\100" end
  return g * 7 % 1000, g % 50 - 20
end)
'''


def files():
    found = [os.path.join(b, n) for b, _, names in os.walk(FONTS) for n in names if n.lower().endswith(('.otf', '.ttf', '.ttc'))]
    found += glob.glob('/System/Library/Fonts/*.tt[cf]') + glob.glob('/System/Library/Fonts/*.otf') + glob.glob('/System/Library/Fonts/Supplemental/*.tt[cf]')
    return [n for n in sorted(found) if os.path.getsize(n) < 12000000]


def faces(data):
    """For each font of a file: how many glyphs it has, and where its tables are."""
    n = struct.unpack('>I', data[8:12])[0] if data[:4] == b'ttcf' else 0
    for at in struct.unpack('>%dI' % n, data[12:12 + 4 * n]) if n else (0,):
        tables = {data[k:k + 4]: struct.unpack('>II', data[k + 8:k + 16]) for k in range(at + 12, at + 12 + 16 * struct.unpack('>H', data[at + 4:at + 6])[0], 16)}
        yield struct.unpack('>H', data[tables[b'maxp'][0] + 4:tables[b'maxp'][0] + 6])[0] if b'maxp' in tables else 0, tables


def lua(v):
    if isinstance(v, dict):
        return '{%s}' % ','.join('%s=%s' % ('[%d]' % k if isinstance(k, int) else k, lua(x)) for k, x in v.items())
    if isinstance(v, bool):
        return 'true' if v else 'false'
    return '[==[%s]==]' % v if isinstance(v, str) else str(v)


def font(r, path, glyphs, tables, face, faces_in_all):
    size = r.choice((655360, 786432, 500000))
    count = r.choice((1, 3, 12, 60, 300))
    top = r.choice((glyphs, min(glyphs, 300))) or 1
    codes = sorted(r.sample(range(33, 0x3000), count))
    f = {'name': 'made' + r.choice(('', ' x', ':f')), 'filename': path, 'format': 'opentype' if b'CFF ' in tables or r.random() < .3 else 'truetype', 'encodingbytes': 2, 'type': 'real', 'size': size, 'designsize': 655360,
         'units_per_em': r.choice((0, 1000, 1000, 1000, 2048)), 'parameters': {}, 'embedding': r.choice(('subset',) * 5 + ('full', 'no')), 'cidinfo': {'registry': 'Adobe', 'ordering': r.choice(('Identity', 'Japan1')), 'supplement': r.randrange(5), 'version': 1},
         'psname': r.choice(('Made-Name', 'Other', 'A-Font-With-A-Long-Name')), 'fullname': 'Full'}
    if faces_in_all:
        f['subfont'] = face + 1
    if r.random() < .1:
        del f['psname']
    if r.random() < .1:
        del f['cidinfo']
    if r.random() < .3:
        f['identity'] = 'vertical'
    if r.random() < .5:
        f['tounicode'] = 1
    if r.random() < .3:
        f['slant'], f['extend'] = r.choice(((167, 1000), (0, 1200), (-100, 900)))
    if r.random() < .3:
        f.update(r.choice(({'squeeze': 800}, {'squeeze': 1300, 'extend': 700, 'slant': 300}, {'mode': 1, 'width': 300}, {'mode': 2, 'width': 500, 'squeeze': 1100}, {'mode': 3}, {'stretch': 50, 'shrink': 50, 'step': 5}, {'extend': -900})))
    f['characters'] = {}
    for c in codes:
        x = f['characters'][c] = {'width': r.choice((0, r.randrange(size), 327680, -20000)), 'height': r.randrange(size), 'depth': r.randrange(-99999, size), 'index': r.randrange(top)}
        if r.random() < .5:
            x['tounicode'] = r.choice(('0041', '00660069', 'D835DC00'))
    return f, [r.choice(codes) for _ in range(min(count, 40) + 3)]


def document(fonts, settings):
    lines = ['local list, last']
    for f, text in fonts:
        lines.append('do local f = font.define(%s) for _, c in ipairs{%s} do local g = node.new("glyph") g.font = f g.char = c %s if last then last.next = g else list = g end last = g end end' % (lua(f), ','.join(map(str, text)), 'g.expansion_factor = c % 7 * 10000 - 30000' if f.get('step') else ''))
    lines.append('tex.box[0] = node.hpack(list)')
    return START + ''.join(r'\pdfvariable %s ' % s for s in settings) + '\n\\directlua{dofile("x.lua")}\\shipout\\box0 \\end\n', '\n'.join(lines)


def cases():
    for i, path in enumerate(files()):
        with open(path, 'rb') as f:
            data = f.read()
        found = list(faces(data))
        r = random.Random(i)
        for k in range(1 if path.startswith(FONTS) else 2):
            face = r.randrange(len(found))
            fonts = [font(r, path, *found[face], face, len(found) > 1) for _ in range(r.choice((1, 1, 2)))]
            settings = [r.choice(('compresslevel0', 'compresslevel1', 'objcompresslevel0', 'omitcidset1', 'majorversion2'))] if r.random() < .5 else []
            drawn = r.random() < .15
            if drawn:
                fonts[0][0]['streamprovider'] = 1 if fonts[0][0]['format'] == 'opentype' else r.choice((2, 3))
            tex, code = document(fonts, settings)
            code = (PROVIDER if drawn else '') + code
            yield 'wide-%d-%d-%s' % (i, k, os.path.basename(path).rsplit('.', 1)[0].replace(' ', '_')), {'x.tex': tex, 'x.lua': code}, [['-interaction=nonstopmode', 'x.tex']], b''
