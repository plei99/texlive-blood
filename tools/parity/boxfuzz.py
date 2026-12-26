#!/usr/bin/env python3
# boxfuzz.py N SEED: random box operations in e-TeX, DVI and log compared with the release
import random,sys,subprocess,re,os
B=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))+'/'; E=B+'build/sp/en/'; W='some words of text to set in lines of a paragraph with difficult hyphenation and office fluff AVAWA'.split()
def doc(r,rtl):
    o=['\\catcode`@=11 \\tolerance=9999 \\hbadness=10000 \\vbadness=10000 \\hfuzz=\\maxdimen \\vfuzz=\\maxdimen \\showboxdepth=9 \\showboxbreadth=60 \\tracingonline=0 \\scrollmode']
    if rtl: o.append('\\TeXXeTstate=1 ')
    words=lambda n:' '.join(r.choice(W) if r.random()>.1 else r.choice(['$x^2+\\sqrt y$','\\vrule width2pt','\\hbox{in \\hbox{box}}','\\leaders\\hbox{.}\\hskip 1em plus 1fil ','\\discretionary{a-}{b}{ab}','fi\\/ ']+(['\\beginR right \\hbox{x fi y} left\\endR '] if rtl else [])) for _ in range(n))
    H=range(1,5); V=range(5,10)
    for _ in range(140):
        a,b,c,d=r.choice(H),r.choice(H),r.choice(V),r.choice(V); g=r.choice(['','\\global'])
        o.append(r.choice([
          lambda:f'{g}\\setbox{a}\\hbox{{{words(r.randint(0,9))}}}',
          lambda:f'{g}\\setbox{c}\\vbox{{\\hsize={r.randint(60,300)}pt \\noindent {words(r.randint(1,60))}\\par}}',
          lambda:f'{g}\\setbox{c}\\vbox{{\\unvcopy{d} \\unskip \\copy{a} \\kern1pt \\unvcopy{c}}}',
          lambda:f'{g}\\setbox{c}\\vbox{{\\unvcopy{d}}}',
          lambda:f'\\setbox{c}\\vbox{{\\unvcopy{d} \\setbox0\\lastbox \\setbox{a}\\hbox{{\\unhbox0 more}}}}',
          lambda:f'\\setbox{c}\\vbox{{\\unvcopy{d} \\setbox0\\lastbox \\unskip\\unpenalty \\global\\setbox{a}\\lastbox \\setbox{b}\\hbox{{\\unhcopy{a} and \\unhbox{a}}}\\box{b}}}',
          lambda:f'{g}\\setbox{c}\\copy{d} ',
          lambda:f'\\setbox{d}\\vsplit{c} to {r.randint(5,60)}pt ',
          lambda:f'\\setbox{c}\\vbox{{\\copy{d} \\copy{d} }}',
          lambda:f'\\setbox{c}\\vbox to 40pt{{\\leaders\\copy{d} \\vfill\\cleaders\\copy{a} \\vskip9pt}}',
          lambda:f'\\setbox{a}\\hbox{{$\\vcenter{{\\unvcopy{c}}}{{\\copy{b}}}\\over \\copy{b}$}}',
          lambda:f'\\setbox{c}\\vbox{{\\unvcopy{d} \\setbox0\\lastbox $$\\copy0 \\over {{\\box0}}^{{\\copy{a}}}$$}}',
          lambda:f'\\setbox{a}\\hbox{{$\\mathaccent"7E {{\\copy{a}}}\\left(\\copy{b}\\right)\\underline{{\\copy{a}}}\\buildrel \\copy{a} \\over \\copy{b}$}}',
          lambda:f'\\showbox{r.choice([a,c])} ',
          lambda:f'\\begingroup\\setbox{c}\\copy{d} \\setbox{a}\\hbox{{\\unhcopy{b}}}\\endgroup',
          lambda:f'\\shipout\\copy{c} ', lambda:f'\\shipout\\box{c} ', lambda:f'\\shipout\\vbox{{\\unvcopy{c} \\copy{d}}}',
          lambda:f'\\setbox{c}\\vbox{{\\halign{{#&#\\cr \\copy{a}&\\copy{b}\\cr \\vtop{{\\unvcopy{d}}}&x\\cr}}}}',
          lambda:f'{words(r.randint(3,50))} \\copy{a}\\par \\unvcopy{c} \\insert\\footins{{\\unvcopy{d}}}',
        ])()+'%')
    return '\n'.join(o)+'\n\\bye\n'
n,seed=int(sys.argv[1]),int(sys.argv[2]); bad=0; new=sys.argv[3] if len(sys.argv)>3 else 'new'
mask=lambda x: re.sub(rb'(?m)^ *\d+ words of memory',b' N words of memory',x)
for i in range(seed,seed+n):
    t=doc(random.Random(i),i%3==0); res=[]
    for d,b in (('a','universal-darwin'),('b',new)):
        open(E+d+'/fz.tex','w').write(t)
        for f in ('fz.dvi','fz.log'):
            if os.path.exists(E+d+'/'+f): os.remove(E+d+'/'+f)
        p=subprocess.run([B+'texlive-release/bin/'+b+'/etex','-fmt=etexp','fz'],cwd=E+d,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        g=lambda f: open(E+d+'/'+f,'rb').read() if os.path.exists(E+d+'/'+f) else b''
        res.append((p.returncode,g('fz.dvi'),mask(g('fz.log'))))
    if res[0]!=res[1]: bad+=1; print('seed',i,'differs: rc',res[0][0],res[1][0],'dvi',res[0][1]==res[1][1],'log',res[0][2]==res[1][2])
print(n,'documents',bad,'differ')
