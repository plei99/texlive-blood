"""Images for luatex.py: every kind of file, good and damaged, with several settings, and the library `img`."""
import glob, os, random, struct
import dvipdfmx

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VENDOR = os.path.join(ROOT, 'vendor/texlive-20260301-source/')
START = r'\outputmode1 \scrollmode \directlua{tex.enableprimitives("",tex.extraprimitives())}\pdfvariable omitcidset1 '
SHOW = r'''\def\im#1{\saveimageresource #1 \immediate\write16{\the\lastsavedimageresourceindex,\the\lastsavedimageresourcepages}%
\setbox0\hbox{\useimageresource\lastsavedimageresourceindex}\immediate\write16{\the\wd0,\the\ht0,\the\dp0}\box0 }
'''


def document(body, *settings):
    return START + ''.join(r'\pdfvariable %s ' % s for s in settings) + '\n' + SHOW + body + '\n\\end\n'


def jbig2(pages=1, shared=0, in_order=True, long_page=False, striped=False, extra=(), marks=1, seed=0):
    r = random.Random(seed)
    segments = []

    def add(kind, page, data, refs=()):
        n = len(segments)
        b = struct.pack('>IB', n, kind | (64 if long_page else 0)) + bytes((len(refs) << 5,)) + bytes(refs)
        b += struct.pack('>I' if long_page else '>B', page) + struct.pack('>I', len(data))
        segments.append((b, data))
    for i in range(shared):
        add(0, 0, bytes(r.randrange(256) for _ in range(9)), (i - 1,) if i % 2 else ())
    for p in range(1, pages + 1):
        add(48, p, struct.pack('>4IBH', 70 + p, 0xffffffff if striped else 30, 3000 * marks, 6000 * marks, 0, 0x8010 if striped else 0))
        add(6, p, bytes(r.randrange(256) for _ in range(30)), tuple(range(min(shared, p + 1))))
        add(38, p, bytes(r.randrange(256) for _ in range(12)))
        if striped:
            add(50, p, struct.pack('>I', 44))
        add(49, p, b'')
    for kind, data in extra:
        add(kind, 1, data)
    add(51, 0, b'')
    head = b'\x97JB2\r\n\x1a\n' + (bytes((1,)) if in_order else b'\0') + struct.pack('>I', pages)
    if in_order:
        return head + b''.join(a + b for a, b in segments)
    return head + b''.join(a for a, _ in segments) + b''.join(b for _, b in segments)


def scans():
    good = jbig2(2, 3)
    yield 'plain', jbig2()
    yield 'shared', good
    yield 'apart', jbig2(2, 3, in_order=False)
    yield 'long', jbig2(2, 2, long_page=True)
    yield 'stripes', jbig2(striped=True)
    yield 'stripes2', jbig2(2, 1, in_order=False, striped=True)
    yield 'nomarks', jbig2(marks=0)
    yield 'many', jbig2(3, 4, seed=3)
    yield 'odd', jbig2(extra=((62, b'x'), (52, b'yy')))
    yield 'unknown', jbig2(extra=((9, b'x'),))
    yield 'badid', good[:5] + b'x' + good[6:]
    for n in (8, 9, 12, 20, 40, len(good) - 20):
        yield 'cut%d' % n, good[:n]


def pdf_files():
    names = sorted(glob.glob(VENDOR + '**/*.pdf', recursive=True)) + sorted(glob.glob(ROOT + '/texlive-release/texmf-dist/tex/latex/beamer/*.pdf'))
    return [n for n in names if os.path.getsize(n) < 3000000]


def pdf_documents():
    levels = (), ('compresslevel0', 'objcompresslevel0'), ('recompress1',), ('suppressoptionalinfo15', 'majorversion1', 'minorversion7'), ('compresslevel0', 'recompress1', 'ptexprefix1'), ('imageaddfilename0', 'inclusionerrorlevel1', 'minorversion4')
    for i, path in enumerate(pdf_files()):
        with open(path, 'rb') as f:
            data = f.read()
        for k in (i % 6, (i + 1 + i // 6) % 6):
            box = ('mediabox', 'cropbox', 'bleedbox', 'trimbox', 'artbox', '')[(i + k) % 6]
            body = r'\im{%s {i.pdf}}\eject \im{height 5cm page 2 {i.pdf}}\eject \im{width 3cm depth 1cm attr{/A /B} page 1 {i.pdf}}' % box
            yield 'pdf%d-%d-%s' % (i, k, os.path.basename(path)[:-4]), {'i.pdf': data}, document(body, *levels[k])


def damaged_pdfs():
    r = random.Random(7)
    paths = [p for p in pdf_files() if os.path.getsize(p) < 20000][:24]
    for i, path in enumerate(paths):
        data = bytearray(open(path, 'rb').read())
        for k in range(4):
            b = bytearray(data)
            if k == 3:
                b = b[:r.randrange(len(b))]
            else:
                for _ in range((1, 4, 30)[k]):
                    b[r.randrange(len(b))] = r.choice(b'0123456789<>[]()/ \nabcRfn%\0\xff')
            yield 'broken%d-%d' % (i, k), {'i.pdf': bytes(b)}, document(r'\im{{i.pdf}}\eject\im{page 2{i.pdf}}', *(('compresslevel0',) if i % 2 else ()))


NAMES = 'a.jpg b.png c.jp2 d.pdf e.jb2 f.xyz none.png d.jpg'.split()


def lua_documents(count):
    """Random calls of the library `img`."""
    fields = {
        'width': ('100', '3000000', '"3cm"', '"x"', 'nil', '{}', '2.7'), 'height': ('100', '3000000', '"3cm"', 'nil', '{}'), 'depth': ('100', '"3pt"', 'nil', 'true'),
        'transform': ('0', '1', '2', '3', '4', '5', '6', '7', '"2"', 'nil', '-1'), 'filename': tuple('"%s"' % n for n in NAMES) + ('nil', '7'),
        'visiblefilename': ('"shown (x)"', '""', '3'), 'attr': ('"/A 1"', 'nil', '""', '4'), 'page': ('1', '2', '9', '"name"', 'nil', '0', '{}'),
        'colorspace': ('0', '1', 'nil', '"x"'), 'pagebox': ('"media"', '"crop"', '"trim"', '"none"', '"x"', '2', '9', 'nil', '{}'), 'keepopen': ('true', 'false', '1'),
        'nolength': ('true', 'false'), 'notype': ('true', 'false'), 'nobbox': ('true', 'false'), 'bbox': ('{0,0,1000000,2000000}', '{"1cm","0pt","3cm","4in"}', '{1,2,3}', '{1,2,3,{}}', '4', '{-5,-6,70000,80000}'),
        'stream': ('"0 0 10 10 re f"', '""', '"1 0 0 rg 5 5 m 90 90 l S"'), 'userpassword': ('"x"',), 'ownerpassword': ('"y"', '3'), 'zork': ('1',), 'index': ('5',), 'objnum': ('3',), 'xsize': ('4',)}
    good = 'width height depth transform attr page pagebox bbox colorspace visiblefilename keepopen'.split()
    for seed in range(count):
        r = random.Random(seed)

        def pair(some):
            f = r.choice(some)
            return f, r.choice(fields[f][:3] if r.random() < .8 else fields[f])

        def table():
            some = [('stream', '"0 0 10 10 re f"'), ('bbox', '{0,0,1000000,2000000}')] if r.random() < .25 else [('filename', '"%s"' % r.choice(NAMES if r.random() < .15 else NAMES[:5]))]
            return '{' + ','.join('%s=%s' % x for x in some + [pair(good) for _ in range(r.randrange(3))]) + '}'
        lines = ['local x={} for i=1,9 do x[i]=img.new() end']
        for _ in range(r.randrange(4, 18)):
            i, j = r.randrange(1, 10), r.randrange(1, 10)
            lines.append(r.choice((
                't(function() x[%d]=img.new(%s) end)' % (i, table()), 't(function() x[%d]=img.scan(%s) end)' % (i, table()), 't(function() x[%d]=img.copy(x[%d]) end)' % (i, j),
                't(function() x[%d]=img.scan(x[%d]) end)' % (i, j), 't(function() x[%d]=x[%d]*%s end)' % (i, j, r.choice(('2', '.5', '-1', '0', '"3"', 'nil'))),
                't(function() x[%d]=2*x[%d] end)' % (i, j), 't(function() x[%d].%s=%s end)' % ((i,) + pair(sorted(fields))), 't(function() x[%d].%s=%s end)' % ((i,) + pair(good)),
                't(function() img.write(x[%d]) end)' % i, 't(function() node.write(img.node(x[%d])) end)' % i, 't(function() img.immediatewrite(x[%d]) end)' % i,
                't(function() img.write(%s) end)' % table(), 't(function() node.write(img.node(%s)) end)' % table(), 't(function() s(x[%d]) end)' % i, 't(function() s(x[%d]) end)' % i,
                't(function() tex.print("\\\\par\\\\eject") end)', 't(function() s{img.immediatewriteobject(x[%d],%d)} end)' % (i, r.randrange(1, 9)))))
        lines += ['for i=1,9 do t(function() s(x[i]) end) end']
        text = r'''local function show(v) if type(v)=="table" then local r="{" for i,w in ipairs(v) do r=r..tostring(w).."," end return r.."}" end return tostring(v) end
function s(x) if type(x)=="table" then texio.write_nl("got "..show(x)) return end
for _,k in ipairs(img.keys()) do if k~="filepath" then texio.write_nl(k.."="..show(x[k])) end end for _,k in ipairs{"orientation","nobbox","notype","nolength","userpassword"} do texio.write_nl(k.."="..show(x[k])) end end
function t(f) local a,b=pcall(f) if not a then texio.write_nl(tostring(b)) end end
''' + '\n'.join(lines)
        yield 'lua%d' % seed, {'x.lua': text}, START + (r'\pdfvariable compresslevel0 ' if seed % 2 else '') + '\\hsize20cm\\vsize40cm\n' + r'\leavevmode a\directlua{dofile("x.lua")}b\par\end' + '\n'


def cases():
    """Name, files, the arguments, and nothing to type."""
    def one(name, files, text, args=()):
        return 'image-' + name, dict(files, **{'x.tex': text}), [['-interaction=nonstopmode'] + list(args) + ['x.tex']], b''
    for i, (n, b) in enumerate(dvipdfmx.pngs()):
        sets = (('minorversion7',), ('minorversion3',), ('minorversion4', 'inclusionerrorlevel2'), ('compresslevel0', 'imageapplygamma1', 'imagehicolor1'), ('imageapplygamma1', 'imagegamma1800', 'gamma2200', 'imagehicolor0'), ('imagehicolor1', 'inclusionerrorlevel2', 'compresslevel1'))
        for k in ({0, 1 + i % 5, 1 + i // 5 % 5} if n.startswith('made') else {i % 6}):
            yield one('png-%s-%d' % (n, k), {'i.png': b}, document(r'\im{%s{i.png}}' % ('colorspace 1 ' if i % 9 == 1 else ''), *sets[k]))
    for kind, all_files in (('jpg', dvipdfmx.jpegs()), ('jp2', dvipdfmx.jp2s()), ('jb2', scans())):
        for n, b in all_files:
            for page in (1, 2) if kind == 'jb2' else (1,):
                yield one('%s-%s-%d' % (kind, n, page), {'i.' + kind: b}, document(r'\im{page %d attr{/A 1}{i.%s}}\im{{i.%s}}' % (page, kind, kind), 'minorversion%d' % (2 if n == 'plain' else 7), 'imageresolution300' if n == 'none' else 'compresslevel0'))
    for name, files, text in list(pdf_documents()) + list(damaged_pdfs()):
        yield one(name, files, text)
    samples = {'a.jpg': dvipdfmx.SAMPLES['image.jpeg'], 'b.png': dvipdfmx.SAMPLES['image.png'], 'c.jp2': dvipdfmx.SAMPLES['image.jp2'], 'd.pdf': dvipdfmx.SAMPLES['image.pdf'], 'e.jb2': jbig2(2, 3), 'f.xyz': b'some text, no image', 'd.jpg': dvipdfmx.SAMPLES['image.png']}
    for name, files, text in lua_documents(150):
        yield one(name, dict(samples, **files), text)
    for i, line in enumerate(LINES):
        args = [a for a in ('-draftmode', '-output-format=dvi', '-recorder') if a in line]
        yield one('line%d' % i, samples, START + SHOW + line.split('|')[-1] + '\n\\end\n', args)


LINES = [l for l in r'''
\im{{none.png}}
\im{{f.xyz}}
\pdfvariable ignoreunknownimages1 \im{{f.xyz}}a
\im{{}}
\im{named{x}{d.pdf}}
\im{page 3{d.pdf}}
\im{page 0{d.pdf}}
\im{page -1{e.jb2}}
\im{userpassword{a}ownerpassword{b}visiblefilename{c(d)\string\e}colorspace 7 artbox{d.pdf}}
\im{visiblefilename{}{d.pdf}}
\im{width-3cm{a.jpg}}
\im{width0pt{a.jpg}}
\im{height2cm{a.jpg}}\im{depth2cm{a.jpg}}\im{height2cm depth3cm{a.jpg}}\im{width1cm depth3cm{a.jpg}}\im{width1cm height4cm{a.jpg}}\im{width1cm height4cm depth3cm{a.jpg}}
\saveimageresource{a.jpg}\hbox{\useimageresource\lastsavedimageresourceindex\useimageresource width1cm\lastsavedimageresourceindex\useimageresource keepopen \lastsavedimageresourceindex}
\immediate\saveimageresource{d.pdf}\hbox{\useimageresource1\useimageresource2}
\useimageresource7
\saveimageresource{a.jpg}\setbox0\hbox{\useimageresource1}\copy0\copy0\eject\box0
\pdfvariable imageresolution100 \im{{b.png}}\pdfvariable imageresolution99999 \im{{b.png}}
\pdfvariable pagebox2 \im{{d.pdf}}\pdfvariable pagebox4 \im{{d.pdf}}
\im{{a.jpg}}\pdfvariable minorversion3 \im{{a.jpg}}\pdfvariable majorversion2 \im{{a.jpg}}
\pdfvariable majorversion0 \im{{a.jpg}}
\pdfvariable majorversion2 \pdfvariable minorversion0 \im{{a.jpg}}\im{{d.pdf}}
\pdfvariable minorversion12 \im{{a.jpg}}
\pdfvariable compresslevel0 \directlua{pdf.setcompresslevel(0) callback.register("process_pdf_image_content",function(s) texio.write_nl(s) return s:upper() end)}\im{{d.pdf}}
\pdfvariable compresslevel0 \directlua{callback.register("process_pdf_image_content",function(s) return s.."xxxxx" end)}\im{{d.pdf}}
\directlua{callback.register("find_image_file",function(s) texio.write_nl(s) return "a.jpg" end)}\im{{zork}}
\directlua{callback.register("find_image_file",function(s) return nil end)}\im{{a.jpg}}
\directlua{callback.register("find_image_file",function(s) return "nowhere" end)}\im{{a.jpg}}
\directlua{callback.register("find_image_file",false)}\im{{a.jpg}}
\directlua{callback.register("start_file",function(...) print("start",...) end) callback.register("stop_file",function(...) print("stop",...) end)}\im{{a.jpg}}\im{{d.pdf}}
-draftmode|\im{{a.jpg}}\im{{d.pdf}}\directlua{img.write{filename="b.png"}}
-output-format=dvi|\im{{a.jpg}}
-output-format=dvi|\directlua{img.scan{filename="b.png"} img.write{filename="b.png"}}
-output-format=dvi|\directlua{img.immediatewrite{filename="b.png"}}
-recorder|\im{{a.jpg}}\im{{d.pdf}}\im{{e.jb2}}
\directlua{local a=img.scan{filename="a.jpg"} img.write(a) print(pdf.includeimage(1)) print(pdf.includeimage(1))}
\directlua{print(img.new()*3) print(img) for k,v in pairs(img.types()) do print(k,v) end for i,v in ipairs(img.boxes()) do print(i,v) end for i,v in ipairs(img.fields()) do print(i,v) end}
\directlua{for _,f in ipairs{"new","copy","scan","write","immediatewrite","immediatewriteobject","node"} do print(f,pcall(img[f])) print(f,pcall(img[f],1)) print(f,pcall(img[f],{},2)) end}
\directlua{print(pcall(function() return img.new()+1 end)) print(pcall(function() return img.new().x.y end))}
\directlua{local a=img.immediatewrite{filename="a.jpg"} img.write(a) img.write(a) img.write{filename="a.jpg"}}
\latelua{img.write{filename="a.jpg"}}\latelua{img.immediatewrite{filename="a.jpg"}}a
\latelua{img.immediatewriteobject(img.new{filename="d.pdf"},1)}a
\saveimageresource{d.pdf}\setbox0\hbox{\useimageresource1}\saveboxresource0 \useboxresource\lastsavedboxresourceindex
\textdir TRT\im{{a.jpg}}\pardir TRT\im{{d.pdf}}\bodydir RTT\im{{d.pdf}}
\directlua{for i=0,7 do img.write{filename="d.pdf",transform=i,width=1000000} img.write{filename="a.jpg",transform=i,height=5000000} end}
\directlua{local f=font.getfont(1) local g={name="v",type="virtual",size=655360,parameters={},fonts={{id=1}},characters={[65]={width=655360,height=655360,depth=0,commands={{"image",img.new{filename="a.jpg",width=655360}},{"image",{filename="d.pdf"}}}}}} tex.definefont("zz",font.define(g))}\zz A
\directlua{local s=io.open("d.pdf","rb"):read("*a") img.write{filename="data:application/pdf,"..s}}
\directlua{local n=node.new("rule","image") print(n.index,n.transform,n.width) node.write(n)}
'''.split('\n') if l.strip()]
