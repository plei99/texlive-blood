"""Documents for luatex.py that are made rather than written: virtual fonts, and callbacks that fail or give something odd."""
import os, random, re, struct, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'
TM = ROOT + 'texlive-release/texmf-dist/fonts/'
FONTS = {}


def virtual_fonts():
    """Real virtual fonts, letter spacing, and VF files that are made up or damaged: what comes before each line, the lines, and the font files."""
    global n
    pre = r'\directlua{tex.enableprimitives("",tex.extraprimitives())}\hsize200pt \def\w{Some words of text that fill a few lines of a paragraph. }'
    cm=open(TM+'tfm/public/cm/cmr10.tfm','rb').read()
    R=random.Random(7)
    def widths(b):
        h=struct.unpack('>12H',b[:24]); lh,bc,ec,nw=h[1],h[2],h[3],h[4]
        ci=24+4*lh; w=ci+4*(ec-bc+1)
        return {c:struct.unpack('>i',b[w+4*b[ci+4*(c-bc)]:][:4])[0] for c in range(bc,ec+1) if b[ci+4*(c-bc)]}
    cw=widths(cm); ck=cm[24:28]; ds=cm[28:32]
    def u(n,k): return (n&(256**k-1)).to_bytes(k,'big')
    def fnt(n,name,size=1<<20,d=ds,c=ck,k=1,area=b''): return bytes([242+k])+u(n,k)+c+u(size,4)+d+bytes([len(area),len(name)])+area+name
    def char(c,body,long=False,w=None,size=None):
        w=cw.get(c,0) if w is None else w; n=len(body) if size is None else size
        return (b'\xf2'+u(n,4)+u(c,4)+u(w,4) if long else bytes([n,c])+u(w,3))+body
    def vf(fonts,chars,pre=b'\xf7\xca\x02hi',c=ck,d=ds,post=b'\xf8'*4): return pre+c+d+b''.join(fonts)+b''.join(chars)+post
    tests=[]; n=0
    def add(b,text='abcfi AV',size='',tfm=cm):
        global n
        name='v%03d'%n; n+=1
        FONTS[name+'.tfm']=tfm; FONTS[name+'.vf']=b
        tests.append(r'\font\v=%s %s \v \hbox{%s}\showhyphens{abc}\w\par'%(name,size,text)); return name.encode()
    F=[fnt(0,b'cmr10'),fnt(7,b'cmbx10',c=b'\0'*4),fnt(300,b'cmti10',size=1<<19,c=b'\0'*4,k=2)]
    rule=lambda op,h,w:bytes([op])+u(h,4)+u(w,4)
    sp=lambda s,k=1:bytes([238+k])+u(len(s),k)+s
    bodies=[b'a',b'\xabab',b'\xb2ab\xebX'.replace(b'\xebX',b'\xeb\x07c'),b'\xec\x01\x2cxy',b'\x80a\x81\0b\x82\0\0c\x83\0\0\0d',b'\x85a\x86\0b\x87\0\0c\x88\0\0\0d',
     rule(132,1<<18,1<<17)+b'a'+rule(137,1<<19,1<<16)+b'b',rule(132,-5,1<<18)+rule(132,1<<18,-(1<<17))+rule(132,0,0)+b'a',
     b'\x8da\x8eb\x8d\x8fa'.replace(b'a',b'a')+b'\x20\x8ec',b'\x8f\x20a\x90\x10\0b\x91\xff\0\0c\x92\0\1\0\0d',
     b'\x94\x20\x93a\x99\x10\x98b\x8d\x95\x30\x40\x9a\x40\0c\x8e\x93\x98d\x96\0\1\2\x97\0\0\1\2\x9b\0\1\2\x9c\0\0\1\2e',
     b'\x9d\x20a\x9e\x10\0b\x9f\xff\0\0c\xa0\0\1\0\0d',b'\xa2\x20\xa1a\xa7\x10\xa6b\x8d\xa3\x30\x40\xa8\x40\0c\x8e\xa1\xa6d\xa4\0\1\2\xa5\0\0\1\2\xa9\0\1\2\xaa\0\0\1\2e',
     sp(b'hello')+b'a'+sp(b'x'*300,2)+b'b',b'\x8a\x8aa\x8a',b'',b'\x8da'+b'\x8e',b'\xff',b'\x8b',b'\x8c',b'a\x8e',b'a\x8d',b'\xba',b'\x01\xb2\x02\xec\x01\x2c\x03',b'\xffa',b'\x90\x7f\xff'*3,b'\x8d'*98+b'a'+b'\x8e'*98,b'\x8d'*100+b'a'+b'\x8e'*100,b'\x8d'*101+b'a'+b'\x8e'*101,b'\x8d'*99+b'a'+b'\x8e'*99,b'\xb2\x7f\xb2\xab\x7f']
    for b in bodies:
        add(vf(F,[char(97,b,long=len(b)>200),char(98,b'\xb2b'),char(65,b'A')]))
    add(vf(F,[char(97,bodies[5],True),char(98,bodies[10],True)]),size='at 13.7pt'); add(vf(F,[char(97,bodies[5],True),char(98,bodies[10],True)]),size='scaled 2488')
    add(vf(F,[char(97,bodies[10],True)]),size='at 200pt')
    # things that do not agree
    add(vf(F,[char(97,b'a',w=5),char(98,b'b',True,w=9)])); add(vf(F,[char(200,b'a')])); add(vf(F,[char(97,b'a'),char(1<<20,b'a',True)]))
    add(vf(F,[char(97,b'ab',size=1),char(98,b'b')])); add(vf(F,[char(97,b'ab',size=5),char(98,b'b')])); add(vf(F,[char(97,b'a',True,size=70000),char(98,b'b')]))
    add(vf(F,[],c=b'\1\2\3\4')); add(vf(F,[],d=b'\0\x20\0\0')); add(vf(F,[],c=b'\1\2\3\4',d=b'\0\x20\0\0')); add(vf(F,[],c=b'\0\0\0\0')); add(vf(F,[],post=b'')); add(vf(F,[],post=b'\xf9'))
    add(vf(F,[],pre=b'\xf6\xca\0')); add(vf(F,[],pre=b'\xf7\xcb\0')); add(b''); add(b'\xf7'); add(vf(F,[])[:40])
    add(vf([fnt(0,b'cmr10',c=b'\1\2\3\4'),fnt(1,b'cmbx10',d=b'\0\x20\0\0')],[char(97,b'a')]))
    add(vf([fnt(0,b'cmr10',c=b'\1\2\3\4',d=b'\0\x20\0\0')],[char(97,b'a')]),size='at 7pt')
    add(vf([fnt(0,b'cmr10',k=3),fnt(0,b'cmbx10',k=4,area=b'abc/')],[char(97,b'a\xaba')]))
    add(vf([fnt(0,b'cmr10',size=-(1<<20))],[char(97,b'a')])); add(vf([fnt(0,b'cmr10',size=1<<28)],[char(97,b'a')])); add(vf([fnt(0,b'cmr10',size=(16<<20)-1)],[char(97,b'a')]))
    # fonts within fonts
    a=add(vf([fnt(0,b'cmr10')],[char(97,b'\x8d\x9d\x20a\x8eb')]))
    b=add(vf([fnt(0,a),fnt(1,b'cmr10')],[char(97,b'a\xac\x94\x30a\xaba'),char(98,rule(132,99999,99999)+b'a')]))
    add(vf([fnt(0,b,size=1<<19),fnt(1,a)],[char(97,b'a\xaca'),char(98,b'a\xaca')]))
    me=b'v%03d'%n; add(vf([fnt(0,me)],[char(97,b'a'),char(98,b'a'),char(99,b'd'),char(100,b'c')]),text='abd'); 
    me=b'v%03d'%n; add(vf([fnt(0,me)],[char(97,b'a'),char(98,b'a'),char(99,b'd'),char(100,b'c')]),text='abc')
    me=b'v%03d'%n; add(vf([fnt(0,me,size=1<<19)],[char(97,b'a'),char(98,b'a')]),text='ab')
    me=b'v%03d'%n; add(vf([fnt(0,me,size=1<<21)],[char(97,b'a'),char(98,b'a')]),text='ab',size='at 800pt')
    me=b'v%03d'%n; add(vf([fnt(0,me,size=3<<20)],[char(97,b'a'),char(98,b'a')]),text='ab',size='at 2pt')
    base=open(TM+'vf/adobe/times/ptmr7t.vf','rb').read(); bt=open(TM+'tfm/adobe/times/ptmr7t.tfm','rb').read()
    big=vf(F,[char(65+i,x,len(x)>200) for i,x in enumerate(bodies[:16])])
    for i in range(150):
        s=bytearray(R.choice([base,big])); t=bt if len(s)==len(base) else cm
        for _ in range(R.randint(1,4)): s[R.randrange(len(s)) if R.random()<.7 else R.randrange(200)]=R.choice([R.randrange(256),0,255,0x8d,0x8e])
        add(bytes(s),text='ABCDEFGHIJKLMNOP abc',tfm=t)
    real='ptmr7t ptmr8t ptmri8t ptmbo8t phvr8t phvbo7t pcrbc8t zptmcm7m zptmcm7v zptmcm7y phvr8c pplri9e pplb8t aesl12 aer10 aett10 waree_o norasi_o-osf futr8t psyro ptmr8c zplmr7m zeur8t'.split()
    L=[r'\font\v=%s \v\w\par\showlists'%f for f in real]+[r'\font\v=%s at 7.3pt \v\hbox{\w}\hbox{fi \char`\~ \accent 19 e}'%f for f in real]
    L+=[r'\font\a=ptmr7t \font\b=ptmr7t scaled 1200 \a\w\b\w \letterspacefont\c=\a 50 \c\w fi \letterspacefont\d=\c -30 nolig \d\w fi \showthe\font\par']
    for e in '100','-100','1000','5000','-3000','0','1','-1','3 nolig','-7 nolig': L.append(r'\letterspacefont\c=\tenrm %s \c fi ffl AV\w\par\message{\fontname\c, \number\fontid\c, \the\fontdimen6\c}\showthe\c\hbox{\char`\~}'%e)
    L+=[r'\copyfont\c=\tenrm \c fi ffl\w\par\message{\fontname\c, \number\fontid\c}\showthe\c\fontdimen2\c=9pt \message{\the\fontdimen2\tenrm} a a',
     r'\copyfont\c=\nullfont \c abc \letterspacefont\d=\nullfont 10 \d abc\message{\fontname\d}',r'\letterspacefont\c=\tenrm 50 \expandglyphsinfont\c 20 20 5 \adjustspacing2 \hsize200pt \c\w\w\par',
     r'\font\v=ptmr7t \expandglyphsinfont\v 30 30 5 \adjustspacing2 \hsize200pt \v\w\w\par',r'\expandglyphsinfont\tenrm 20 20 5 \adjustspacing2 \letterspacefont\c=\tenrm 50 \hsize200pt \c\w\w\par \copyfont\d=\tenrm\d\w\w\par',
     r'\copyfont\c=\tentt \c a~b\w\copyfont\d=\c\d\w\copyfont\tenrm=\d\w\tenrm\w',r'\global\letterspacefont\c 5 \w',r'{\copyfont\c\tenrm\global\copyfont\d\tenrm}\show\c\show\d',
     r'\letterspacefont\c=\teni 100 \textfont1=\c $abcd_{ab}^{cd}\hat x$',r'\letterspacefont\c=\tenex 100 \textfont3=\c $$\sum_a^b \left({a\over b\over c}\right)\sqrt{\vbox to 90pt{}}$$',
     r'\directlua{callback.register("find_vf_file",function(n) texio.write_nl("find "..n) return n=="ptmr7t" and kpse.find_file("ptmb7t","vf") or nil end)}\font\v=ptmr7t \v\w\font\v=ptmr8t \v\w',
     r'\directlua{callback.register("read_vf_file",function(n) texio.write_nl("read "..n:match("[^/]*$")) local f=io.open(n,"rb") local s=f:read("*a") return true,s,\#s end)}\font\v=ptmr7t \v\w',
     r'\directlua{callback.register("read_vf_file",function(n) return false end)}\font\v=ptmr7t \v\w',r'\directlua{callback.register("read_vf_file",function(n) return true,"",0 end)}\font\v=ptmr7t \v\w',
     r'\directlua{callback.register("find_vf_file",function(n) return "" end)}\font\v=ptmr7t \v\w',r'\directlua{callback.register("read_vf_file",function(n) return true,"abc",3 end)}\font\v=ptmr7t \v\w']
    return pre, L + tests, FONTS


CALLBACK_PRE = r'''\directlua{tex.enableprimitives("",tex.extraprimitives())}\showboxbreadth=100 \showboxdepth=100 \hsize200pt
\def\w{Some words of text that fill a few lines of a paragraph with hyphenation of extraordinary representatives. }
\def\t{\w\w\par\vadjust{}\setbox0\hbox{fi Va}\setbox0\hbox to 90pt{a}\setbox0\hbox to 2pt{abc}\setbox0\vbox to 90pt{\hbox{x}}\setbox0\vbox to 2pt{\hbox{x}\hbox{x}}\setbox0\hbox to 19pt{a\hskip 5pt minus 2pt b\hskip 0pt plus 5pt}
\localinterlinepenalty4 \w$\left(\vcenter to 90pt{}\right)^a$\par$$a\over b$$\insert100{\hbox{a}}\hbox{\char200}\font\a=cmr7 \a\w\showbox0 \input story \number5 \message{abc}\immediate\openout3=q \immediate\write3{abc}\immediate\write16{abc}\immediate\closeout3 \openin3=story \read3to\x\closein3\vfill\eject\undefined}
'''


def callbacks():
    """Every callback with functions that fail, give odd results, or say what they got."""
    names=re.search(r'const CALLBACKS: str = "([^"]*)"',open(ROOT+'lib/luacore/callback.blood').read()).group(1).split()
    R=['error("x")','error({})','error()','','return nil','return 5','return "a"','return true','return false','return {}','return ...','return true,true,true','return select(2,...)']
    L=[r'\directlua{callback.register("%s",function(...) %s end)}\t'%(n,r) for n in names for r in R]
    L+=[r'\directlua{callback.register("%s",function(...) texio.write_nl("%s",#{...}) for i=1,select("#",...) do local a=select(i,...) texio.write(" ",type(a)=="userdata" and "node" or type(a)=="table" and "table" or tostring(a)) end return %s end)}\t'.replace('#','\\csstring\\#')%(n,n,r) for n in names for r in ('nil','true','...')]
    L+=[r'\directlua{callback.register("%s",false)}\t'%n for n in names]
    return CALLBACK_PRE, L, {}


WORDS = 'some words of text to set in lines of a paragraph with difficult hyphenation and office fluff AVAWA characteristic justification typographical'.split()
DIRS = 'TLT TRT LTL RTT'.split()
RANDOM_PRE = r'''\directlua{tex.enableprimitives("",tex.extraprimitives())}\tolerance=9999 \hbadness=10000 \vbadness=10000 \hfuzz=\maxdimen \vfuzz=\maxdimen
\showboxdepth=9 \showboxbreadth=60 \tracingonline=0 \scrollmode
'''


def random_document(seed):
    """Boxes of all kinds, put together, taken apart, split, shown and shipped out in a random order."""
    r = random.Random(seed)
    pick, n = r.choice, r.randint
    lua = seed % 2 == 1  # with directions and other things that TeX doesn't have
    H, V = range(1, 5), range(5, 10)

    def size(low=-20, high=60):
        return '%.3fpt' % r.uniform(low, high)

    def glue():
        return size() + (' plus ' + pick([size(0), '1fil', '2fill', '1filll', '-1fil', '3fi'][:6 if lua else 5]) if n(0, 1) else '') + (' minus ' + pick([size(0), '1fil', '1filll']) if n(0, 1) else '')

    def piece(depth=0):
        k = n(0, 26 if lua else 19)
        inner = lambda: text(n(0, 5), depth + 1) if depth < 3 else 'z'
        return [
            lambda: '$x^2+\\sqrt y$', lambda: '\\vrule width2pt height%s' % size(0), lambda: '\\hbox{%s}' % inner(), lambda: '\\leaders\\hbox{.}\\hskip %s ' % glue(),
            lambda: '\\discretionary{a-}{b}{ab}', lambda: 'fi\\/ ', lambda: '\\hskip %s ' % glue(), lambda: '\\kern%s ' % size(), lambda: '\\penalty%d ' % n(-300, 300),
            lambda: '\\raise%s\\hbox{%s}' % (size(), inner()), lambda: '\\vtop{\\hsize=%s %s}' % (size(40, 150), inner()), lambda: '\\vadjust{%s\\hbox{%s}}' % ('\\kern%s ' % size(), inner()),
            lambda: '\\mark{%d}' % n(0, 99), lambda: '\\accent%d %s' % (n(17, 24), pick('aeiou')), lambda: '{\\%s %s}' % (pick(['bf', 'it', 'sl', 'tt']), inner()), lambda: '\\unhcopy%d ' % pick(H),
            lambda: '$\\displaystyle{%s\\over %s}_{%d}$' % (pick('abc'), pick(['x+y', '\\int_0^1 z', '\\left(x\\over y\\right)']), n(0, 9)), lambda: '\\insert\\footins{\\hbox{%s}}' % inner(), lambda: '\\char%d ' % n(0, 127),
            lambda: '\\vbox to %s{\\hsize=60pt %s}' % (size(0), inner()), lambda: '\\hbox dir %s{%s}' % (pick(DIRS), inner()), lambda: '{\\textdir %s %s}' % (pick(DIRS), inner()), lambda: '\\vbox dir %s{\\hsize=80pt\\pardir %s %s}' % (pick(DIRS), pick(DIRS), inner()),
            lambda: '\\hbox bdir %d{%s}' % (n(0, 1), inner()), lambda: '\\vadjust pre{\\hbox{%s}}' % inner(), lambda: '\\localleftbox{%s}' % pick(['', 'l']), lambda: '\\attribute%d=%d ' % (n(0, 9), n(-5, 5)),
        ][k]()

    def text(count, depth=0):
        return ' '.join(pick(WORDS) if r.random() > .15 else piece(depth) for _ in range(count))

    def command():
        a, b, c, d, g = pick(H), pick(H), pick(V), pick(V), pick(['', '\\global'])
        return pick([
            lambda: '%s\\setbox%d\\hbox{%s}' % (g, a, text(n(0, 9))),
            lambda: '%s\\setbox%d\\hbox %s %s{%s}' % (g, a, pick(['to', 'spread']), size(0, 200), text(n(0, 9))),
            lambda: '%s\\setbox%d\\vbox{\\hsize=%dpt \\%s %s\\par}' % (g, c, n(60, 300), pick(['noindent', 'indent']), text(n(1, 60))),
            lambda: '%s\\setbox%d\\vbox{\\hsize=%dpt \\parshape 3 0pt 80pt 10pt 90pt 5pt 150pt \\looseness=%d \\hangafter=%d \\hangindent=%s \\lefthyphenmin=%d \\linepenalty=%d %s\\par}' % (g, c, n(60, 300), n(-1, 2), n(-3, 3), size(), n(0, 4), n(-20, 200), text(n(30, 90))),
            lambda: '%s\\setbox%d\\vbox{\\unvcopy%d \\unskip \\copy%d \\kern1pt \\unvcopy%d}' % (g, c, d, a, c),
            lambda: '\\setbox%d\\vbox{\\unvcopy%d \\setbox0\\lastbox \\setbox%d\\hbox{\\unhbox0 more}}' % (c, d, a),
            lambda: '\\setbox%d\\vbox{\\unvcopy%d \\setbox0\\lastbox \\unskip\\unpenalty \\global\\setbox%d\\lastbox \\setbox%d\\hbox{\\unhcopy%d and \\unhbox%d}\\box%d}' % (c, d, a, b, a, a, b),
            lambda: '\\splittopskip=%s \\splitmaxdepth=%s \\setbox%d\\vsplit%d to %s ' % (glue(), size(0, 9), d, c, size(5, 60)),
            lambda: '\\setbox%d\\vbox to %s{\\leaders\\copy%d \\vfill\\cleaders\\copy%d \\vskip%s \\xleaders\\hrule\\vskip9pt}' % (c, size(20, 90), d, a, glue()),
            lambda: '\\setbox%d\\hbox{$\\vcenter{\\unvcopy%d}{\\copy%d}\\over \\copy%d$}' % (a, c, b, b),
            lambda: '\\setbox%d\\vbox{\\hsize=%s\\unvcopy%d \\setbox0\\lastbox %s$$\\copy0 \\over {\\box0}^{\\copy%d}%s$$}' % (c, size(50, 300), d, text(n(0, 9)), a, pick(['', '\\eqno(1)', '\\leqno(2)'])),
            lambda: '\\setbox%d\\hbox{$\\mathaccent"7E {\\copy%d}\\left(\\copy%d\\right)\\underline{\\copy%d}\\buildrel \\copy%d \\over \\copy%d$}' % (a, a, b, a, a, b),
            lambda: '\\showbox%d ' % pick([a, c]),
            lambda: '\\begingroup\\setbox%d\\copy%d \\setbox%d\\hbox{\\unhcopy%d}\\endgroup' % (c, d, a, b),
            lambda: '\\shipout\\copy%d ' % c, lambda: '\\shipout\\box%d ' % c, lambda: '\\shipout\\vbox{\\unvcopy%d \\copy%d}' % (c, d),
            lambda: '\\setbox%d\\vbox{\\tabskip=%s\\halign %s{%s#%s&#\\hfil\\cr \\copy%d&\\copy%d\\cr \\noalign{\\kern2pt}\\multispan2 %s\\hfil\\cr \\vtop{\\unvcopy%d}&x\\cr}}' % (c, glue(), pick(['', 'to %s' % size(50, 300), 'spread 9pt']), pick(['', '\\hfil']), pick(['', '\\hfil']), a, b, text(3), d),
            lambda: '\\setbox%d\\hbox{\\valign{#\\vfil&\\vfil#\\cr \\copy%d&\\copy%d\\cr \\hbox{%s}\\cr}}' % (a, a, b, text(3)),
            lambda: '%s \\copy%d\\par \\unvcopy%d \\insert\\footins{\\unvcopy%d}' % (text(n(3, 50)), a, c, d),
            lambda: '%s\\footnote*{%s}\\par' % (text(n(3, 30)), text(n(1, 30))),
            lambda: '\\midinsert\\copy%d \\endinsert ' % c, lambda: '\\vskip%s \\penalty%d ' % (glue(), n(-9999, 9999)),
            lambda: '\\message{\\the\\ht%d,\\the\\dp%d,\\the\\wd%d,\\topmark,\\firstmark,\\botmark,\\splitbotmark}' % (a, c, d),
            lambda: '\\ht%d=%s \\dp%d=%s \\wd%d=%s ' % (a, size(), pick([a, c]), size(), pick([a, c]), size(0, 90)),
            lambda: '%s$$\\eqalign{x&=%s\\cr y&=\\copy%d\\cr}$$ ' % (text(5), pick(['\\sum_i z^i', '\\root 3\\of y', '\\overbrace{a+b}^k']), a),
            lambda: '\\%sskip=%s ' % (pick(['par', 'left', 'right', 'baseline', 'line', 'space', 'xspace', 'parfill']), glue()) if n(0, 2) == 0 else '\\relax ',
            lambda: '\\vbox{\\unvbox%d %s}\\par ' % (c, piece()),
        ] + ([
            lambda: '\\setbox%d\\vbox dir %s{\\pardir %s\\textdir %s\\hsize=%s %s}' % (c, pick(DIRS), pick(DIRS), pick(DIRS), size(50, 200), text(n(1, 40))),
            lambda: '\\boxdir%d=%s ' % (pick([a, c]), pick(DIRS)), lambda: '\\savingvdiscards=%d ' % n(0, 1), lambda: '\\lastlinefit=%d ' % pick([0, 500, 1000]),
            lambda: '\\mathdir TRT $x\\hbox{%s}$ \\mathdir TLT ' % text(4), lambda: '\\matheqnogapstep=%d ' % n(0, 1000), lambda: '\\pagedir %s ' % pick(DIRS[:2]), lambda: '\\bodydir %s ' % pick(DIRS[:2]),
        ] if lua else []))()

    return RANDOM_PRE + '\n'.join(command() + '%' for _ in range(90)) + '\n\n\\bye\n'


WEBS = 'tex mf bibtex weave gftodvi dvicopy tangle vptovf dvitype pltotf gftopk vftovp patgen mft pktogf tftopl gftype pktype pooltype pdftexdir/pdftex xetexdir/xetex'.split()
CWEBS = 'cwebdir/ctangle cwebdir/cweave tiedir/tie texprofdir/texprofile mplibdir/mpmathbinary mplibdir/svgout mplibdir/mp'.split()
TESTFONT = '\\init\n\\table\\text\\sample\\bigtest\\bye\n'


def books():
    """Long documents of plain TeX: the listings of TeX, METAFONT and others that `weave` and `cweave` make, and tables of fonts."""
    source, bin_dir = ROOT + 'vendor/texlive-20260301-source/texk/web2c/', ROOT + 'texlive-release/bin/universal-darwin/'
    with open(source + 'cwebdir/cwebmac.tex', 'rb') as f:
        macros = f.read()
    with tempfile.TemporaryDirectory() as d:
        for program, names, end in ('weave', WEBS, '.web'), ('cweave', CWEBS, '.w'):
            for n in names:
                if not os.path.exists(source + n + end):
                    continue
                e = dict(os.environ, CWEBINPUTS=os.path.dirname(source + n), PATH=bin_dir + ':/usr/bin:/bin')
                subprocess.run([(bin_dir if program == 'weave' else ROOT + 'texlive-release/bin/new/') + program, source + n + end], cwd=d, env=e, stdin=subprocess.DEVNULL, capture_output=True)
                made = os.path.join(d, os.path.basename(n) + '.tex')
                if os.path.exists(made):
                    with open(made, 'rb') as f:
                        yield os.path.basename(n), {'x.tex': f.read(), 'cwebmac.tex': macros}, b''
    for font in 'cmr10 cmmi10 cmsy10 cmex10 cmtt10 cmsl8 cmbx12 cmdunh10 cmfib8 cmcsc10 cmss10 cmssq8 cmti12 cmu10 cminch manfnt logo10 msam10 msbm10 eufm10 euex10 ptmr8r'.split():
        yield 'font-' + font, {'x.tex': '\\input testfont\n'}, (font + '\n' + TESTFONT).encode()
    yield 'story', {'x.tex': '\\input story\n\\hsize=2in \\input story\n\\end\n'}, b''
    many = ''.join('\\font\\zz%s=cmr10 at %d.%dpt \\zz%s Text %d \\par\n' % (''.join(chr(97 + int(c)) for c in str(i)), 5 + i // 10, i % 10, ''.join(chr(97 + int(c)) for c in str(i)), i) for i in range(400))
    yield 'many-fonts', {'x.tex': many + '\\bye\n'}, b''
