"""METAFONT parity suite: fonts, every tracing option, errors, arithmetic, pictures, metric files, and options.

The release's `mf` needs an X11 library that this machine lacks, so run it as `run.py mf-nowin`.
"""
import os, subprocess
from run import ROOT

FONTS = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/source/public')
TRAP = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/triptrap')
CLOCK = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'TZ': 'UTC'}


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def setup(binary, d):
    """Makes the base that runs without `-ini` load."""
    subprocess.run([binary, '-ini', '-jobname=mf', '-progname=mf', '-translate-file=cp227.tcx', 'mf.ini'], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, executable=binary, env=dict(os.environ, **CLOCK))
    return {'MFBASES': d + ':'}


def ini(*words):
    return ['-ini', ' '.join(words)]


ERRORS = r'''
% expressions
x = ); show *; show (1,2; show (1,2,3); show [1; show 1[2,3; show 1[2 3]; show (1,2)[3,4];
show a.b[(1,2)]; show a["x"]3; show if 1: 2 fi; show if known: 3 fi;
show 1 + "a"; show "a" * 2; show (1,2) * (3,4); show true and 1; show not 1; show -"abc"; show +"abc"; show odd "a";
show pencircle + 1; show nullpicture & "x"; show "a" < 1; show (1,2) < "b"; show true < false; show (1,2) < (1,3);
show known "a"; show unknown whatever; show substring (1,2) of 3; show substring 1 of "abc"; show point 1 of 2;
show directiontime 1 of (0,0); show subpath 1 of (0,0); show penoffset 1 of pencircle; show cycle 1; show length true;
show char "a"; show ASCII ""; show ASCII "abc"; show oct "789"; show hex "xyz"; show hex "ffff"; show oct "17777"; show hex "12";
show decimal "a"; show decimal 1.5; show turningnumber 1; show sqrt -1; show sqrt "a"; show mlog 0; show mlog -4; show mexp 10000;
show 3 ++ 4; show 3 +-+ 4; show 5 +-+ 4; show angle (0,0); show angle 5; show floor "a"; show floor -1.5;
show uniformdeviate "a"; show normaldeviate "a"; show charexists "a"; show 1/0; show (1,2)/0; show 100000; show 4096; show 4095.99999;
show 4000 + 4000; show 200 * 200; show .000001; show 1000000000000; show 1/.0001; show makepen (0,0); show makepath 1;
'''

STATEMENTS = r'''
endgroup; 1; "string"; (1,2); a+1; ; endfor; fi; else; elseif 1; exitif true; exitif 5; endinput foo;
= 3; begingroup 1 endgroup; begingroup show 1; endgroup show 2;
numeric; numeric 1; numeric a.1; numeric a[; numeric a[]; numeric a[]b, c[]d[]; numeric begingroup; string q; show q;
string if; path p.q p.r; boolean b; show b; b = 1; b = true; show b; b = false; b := false; show b;
pair z, z'; z = 1; z = (1,2); z = (2,3); show z; z := (3,4); z' = "a";
let = ; let a; let a b; let a = b; let 1 = 2; delimiters; delimiters x; delimiters x x; delimiters <: :>; show <:1; show <:1:>;
newinternal; newinternal 1; newinternal foo, bar; foo := "a"; foo := 5; show foo; foo = 7; foo = 5; tracingonline := "x";
everyjob; everyjob "x"; shipout; shipout 1; shipout nullpicture; display; display nullpicture; display nullpicture inwindow 1;
display nullpicture inwindow 99; display q inwindow 1; openwindow 1; openwindow 17 from (0,0) to (1,1) at (0,0);
openwindow 1 from 1 to (1,1) at (0,0); openwindow 1 from (0,0) to (1,1) at 0; openwindow 1 from (0,0) to (10,10) at (0,0);
cull; cull 1; cull nullpicture; cull nullpicture keeping (1,2); picture v; cull v keeping (1,2); v = nullpicture; cull v; cull v keeping 1;
cull v keeping (2,1); cull v keeping (0,1); cull v keeping (1,2) withweight 4; cull v dropping (1,2) withweight "a"; cull v keeping (1,3);
addto; addto v; addto v contour; addto v contour 1; addto v contour (0,0); addto v contour (0,0)..(1,1); addto v also; addto v also 1;
addto v also v; addto v doublepath 1; addto v contour (0,0)..cycle withpen 1; addto v contour (0,0)..cycle withweight 0;
addto v contour (0,0)..cycle withweight "a"; addto w also v; addto w contour (0,0)..cycle; addto v contour (0,0){up}..(1,0)..(1,1)..cycle;
message; message 1; errmessage; errmessage "oh"; errhelp "help%me%%now"; errmessage "oh dear"; errhelp ""; errmessage "again"; errhelp 1;
special; special 1; special "abc"; numspecial; numspecial "a"; numspecial 5; numspecial (1,2);
show; show ,; show 1,2; showtoken; showtoken a, b, show, begingroup, [; showvariable; showvariable a, 1, x, if, z; showdependencies; showstats;
outer; outer a, b; inner a; inner 1; save; save a, 1; save a; interim; interim 1; interim a := 1; interim foo = 3; interim foo := 3;
randomseed; randomseed 1; randomseed := "a"; randomseed := 5; show uniformdeviate 1, normaldeviate;
charcode := 300; dump; input; input 1;
'''

MACROS = r'''
def; def a; def a =; enddef; def a = 1 enddef; show a; def b(expr x) = x enddef; show b; show b(1); show b(1,2); show b 1; show b[1);
def c(suffix s) = s enddef; show c(a.b); show c(1); def d(text t) = begingroup t endgroup enddef; show d(1;2); show d(1;;2);
def e(expr x)(suffix s)(text t) = (x, str s, t) enddef; show e(1)(a)(3); show e(1,a,3); show e(1); show e(1,2,3,4);
def f expr x = x enddef; show f 1+2; def g primary x = x enddef; show g 1+2; def h secondary x = x enddef; show h 1*2+3;
def i tertiary x = x enddef; show i 1+2<3; def j suffix s = str s enddef; show j a.b 3; def k text t = show t enddef; k 1,2; k 1;
def l expr x of y = (x,y) enddef; show l 1 of 2; show l 1; def m(expr x) expr = x enddef; def n(foo x) = x enddef; def o(expr) = 1 enddef;
def p(expr x y) = 1 enddef; def q expr = 1 enddef; def r of = 1 enddef;
primarydef a @ b = a+b enddef; secondarydef a @@ b = a-b enddef; tertiarydef a @@@ b = a*b enddef; show 1 @ 2; show 1 @@ 2; show 1 @@@ 2;
primarydef a = 1 enddef; primarydef a b = 1 enddef; showtoken @, @@, @@@;
vardef s.t[]@#(expr x) text y = x; str @; str #@; str @#; y enddef; show s.t5.foo(1) 2; showvariable s; s.t = 5; s.t[1] = 3; numeric s.t; show s.t5;
vardef u = 5 enddef; show u; show u.v; u.v = 3; vardef u.v = 4 enddef; showvariable u; vardef w.x expr y = y enddef; show w.x 3; vardef w = enddef; show w;
for; for i; for i =; for i = 1; endfor for i = 1: show i; endfor for i = 1, 2, "a", (1,2): show i; endfor
for i = 1 step 2 until 7: show i; endfor for i = 3 step -1 until 1: show i; endfor for i = 1 step 1: show i; endfor
for i = 1 step 0 until 1: exitif true; endfor for i = "a" step 1 until 2: show i; endfor for i = 1 step "x" until 2: show i; exitif true; endfor for i = 1 step 1 until "x": show i; endfor
forsuffixes; forsuffixes s = a, b.c, 1: show str s; endfor forsuffixes s := a.b: show s; endfor
forever: exitif true; endfor k := 0; forever: k := k+1; exitif k > 3; show k; endfor
if: 1; fi if true: show 1; else: show 2; fi if false: show 1; elseif true: show 2; else: show 3; fi if true show 1; fi if (1,2)=(1,2): show 5; fi
if true: show 1; elseif; else; fi if false: else: show 7; fi if unknown zz: show 8; fi if zz=1: show 9; fi
expandafter show 1; expandafter 1 show 2; scantokens; scantokens 1; scantokens "show 3"; scantokens "show 4;"; scantokens "show 5"&";show 6;"; scantokens "";
show str; show str a.b.c[1.5]d; show str 1; show str (1); quote; show quote; begingroup; endgroup;
def big(text t) = for q = t: show q; endfor enddef; big(1,2,3); big(); big(a);
def nest(expr n) = if n > 0: show n; nest(n-1); fi enddef; nest(5);
'''

EQUATIONS = r'''
tracingequations := 1; tracingonline := 1;
x + y = 3; x - y = 1; show x, y; a + 2b + 3c = 4; showdependencies; 2a - b = 7; show a, b, c; c = 1; show a, b, c; a + b + c = 100;
pair p, q, r; p + q = (3,4); p - 2q = (1,1); show p, q; r = whatever[p,q]; showvariable r; xpart r = 5; show r;
transform t, u; (0,0) transformed t = (1,2); (1,0) transformed t = (3,2); (0,1) transformed t = (1,5); show t; show (7,8) transformed t;
u = t; showvariable u; show xxpart t, xypart t, yxpart t, yypart t, xpart t, ypart t; show t transformed t; show (1,2) transformed (1,2);
.5d = e + 1.3333f; 1/7e = 2d - f; showvariable d, e, f; f = 3; showdependencies; g = 1/3 h; h = 3000j; showvariable g, h, j; j = k + .00002; k = 5l; showdependencies;
m1 = .1m2; m2 = .1m3; m3 = .1m4; m4 = .1m5; showvariable m; m5 = 1000; showvariable m; n1 = 100n2 + .001n3; n2 = 100n3; n3 = 40n4; showvariable n;
string s, s'; s = s'; s' = "x"; show s; boolean b, c'; b = c'; c' = true; show b; pen pp, qq; pp = qq; qq = pencircle; show pp; path w, w'; w = w'; w' = (0,0)..(1,1); show w;
picture v, v'; v = v'; v' = nullpicture; show v; s = "y"; b = false; pp = pencircle; w = (1,1); v = nullpicture;
1 = 2; 1 = 1; x = "a"; (1,x) = (2,y); o = o; o = o + 1; 2o = o; show o; aa = bb = cc = 3; show aa, bb, cc; dd := ee := 5; show dd, ee; dd := unknown;
whatever = 3; z1 = 5z2 = 7z3; showvariable z; showdependencies; a1 + a2 + a3 + a4 = 0; a1 - a2 = 1.5a3; a4 = .333a2; a3 = -4a1 + 5; show a1, a2, a3, a4;
4000 yy = 4000; 3000 = .5uu; show uu; 1000 vv = .001; show vv; 32000/64000 = ww/3; show ww; -xx = 3; show xx; xx' = -yy'; showvariable xx, yy; 
begingroup save x; x = 9; show x; endgroup; show x; interim tracingequations := 0; qx + qy + qz = 1; 3qx - qy = 2; qx * qy = 3; qx / qy = 2; show qx * 3, qx * qz, 3 * qx, qx / 3;
'''

PATHS = r'''
tracingchoices := 1; tracingspecs := 1; tracingpens := 1; tracingonline := 0;
path p[]; p1 = (0,0)..(10,5)..(3,20)..cycle; p2 = (0,0){right}..{up}(10,10); p3 = (0,0){curl 2}..(5,5)..(10,0){curl 0};
p4 = (0,0)..tension 1.5..(5,9)..tension atleast 1 and 2..(20,3)..tension .5..(1,1); p5 = (0,0)..controls (1,5) and (3,3)..(10,0)..controls (0,0)..(3,4);
p6 = (0,0)--; p6 = (0,0)..(0,0)..(1,1)..(1,1)..cycle; p7 = (0,0){1,2}..{0,0}(3,3){"a"}..(4,4){curl -1}..(7,7){curl "x"}..(8,8); p8 = (0,0)..{up}cycle;
p9 = (0,0)..tension 0..(3,3)..tension "a"..(4,4)..controls 1..(5,5)..controls (1,x) and "q"..(6,6); p10 = p2 & p3; p11 = p3 & (10,0)..(1,1) & cycle; p12 = p1 & p2;
p13 = (0,0)..(3000,3000)..(-3000,4000)..cycle; p14 = reverse p1; p15 = subpath (.5,2.3) of p1; p16 = subpath (3,-1) of p3; p17 = subpath (-1,7) of p1; p18 = (1,2);
show p1, p2, p3, p4, p5, p6, p7, p8, p9, p10, p11, p12, p13, p14, p15, p16, p17, p18;
for i = 1 upto: endfor show point 1.5 of p1, precontrol 1.2 of p1, postcontrol 0 of p1, direction 1 of p1; show directiontime (1,0) of p1, directiontime (0,0) of p1, directiontime (-1,-3) of p13;
show p1 intersectiontimes p2, p1 intersectiontimes p3, p2 intersectiontimes p2, (0,0) intersectiontimes (0,0), ((0,0)..(9,9)) intersectiontimes ((0,9)..(9,0)), (0,0) intersectiontimes (1,1);
show turningnumber p1, turningnumber reverse p1, turningnumber p2, turningnumber p13, length p1, length p5, length (0,0); show cycle p1, cycle p2, cycle 1;
show p1 shifted (1,2), p1 scaled 2, p1 rotated 30, p1 slanted .3, p1 xscaled 2, p1 yscaled -1, p1 zscaled (1,1), p1 transformed "a", p1 scaled x, p1 rotated "b", p1 zscaled 1;
pen q[]; q1 = pencircle; q2 = pencircle scaled 5; q3 = pencircle xscaled 7 yscaled 2 rotated 30; q4 = makepen ((0,0)..(5,0)..(3,4)..cycle); q5 = makepen ((0,0)..(1,1));
q6 = makepen ((0,0)..(1,1)..cycle); q7 = makepen ((0,0)..(5,0)..(1,1)..(0,5)..cycle); q8 = makepen ((0,0)..(0,0)..cycle); q9 = pencircle scaled 0; q10 = pencircle scaled 5000; q11 = nullpen; q12 = makepen ((0,0)..(5000,0)..(1,1)..cycle);
show q1, q2, q3, q4, q5, q6, q7, q8, q9, q10, q11, makepath q1, makepath q2, makepath q3, makepath q4, makepath q11; q13 = makepen reverse p1; q14 = pencircle rotated 45 scaled 3; show q14 shifted (1,1), q14 scaled .5, makepath pencircle scaled 1.5;
show penoffset (1,0) of q3, penoffset (0,0) of q3, penoffset (-1,2) of q4, penoffset (1,1) of nullpen; show floor (1,2); show (3,4) ++ (1,2); show (1,2) dotprod (3,4);
'''

PICTURES = r'''
tracingedges := %d; tracingspecs := 1; autorounding := %d; smoothing := %d; granularity := %d; fillin := %d; turningcheck := %d; tracingonline := 0;
picture v[]; for i = 1 step 1 until 9: v[i] = nullpicture; endfor
addto v1 contour (0,0)..(10,3)..(7,17)..(-4,9)..cycle; addto v1 contour (2,2)..(5,8)..(9,3)..cycle withweight -1; show v1;
addto v2 contour (0,0)..controls (0,0) and (10,0)..(10,0)..controls (10,0) and (5,20)..(5,20)..controls (5,20) and (0,0)..cycle withpen pencircle scaled 3; show v2;
addto v3 doublepath (0,0)..(10,10)..(20,5) withpen pencircle scaled 2.5; addto v3 doublepath (0,0)..(10,10)..(20,5)..cycle withpen makepen ((0,0)..controls (0,0) and (2,1)..(2,1)..controls (2,1) and (0,3)..(0,3)..controls (0,3) and (0,0)..cycle) withweight 2; show v3;
addto v4 doublepath (3,3) withpen pencircle xscaled 7 yscaled 3 rotated 20; addto v4 contour (0.5,0.5)..(1.5,9.5)..(20.3,14.7)..cycle; show v4; show totalweight v4, totalweight v1, totalweight nullpicture;
addto v5 also v1; addto v5 also v2 shifted (3,-2); addto v5 also v3 rotated 90; addto v5 also v4 scaled 2; addto v5 also v1 xscaled -1; addto v5 also v1 slanted .5; addto v5 also v1 shifted (1.5,2.7); addto v5 also v1 scaled 1.5; show v5;
cull v5 keeping (1,2); show v5; cull v5 dropping (1,1) withweight 2; show v5; cull v2 keeping (1,infinity) withweight 3; addto v6 also v1 - v2 + v3; show v6, -v6, v1 + v2, v6 rotated 180, v6 reflectedabout 1;
addto v7 contour (0,0)..(0,9)..(9,9)..(9,0)..cycle; addto v7 contour (0,0)..(9,9)..(9,0)..(0,9)..cycle; addto v7 contour (0,0)..(30,0)..(30,30)..(0,30)..cycle withpen pencircle scaled 1.3; show v7;
addto v8 contour (0,0)..(2000,30)..(-2000,35)..cycle; addto v8 contour ((0,0)..(100,30)..(30,100)..cycle) rotated 77 withpen pencircle xscaled 20 yscaled 3 rotated 40; show totalweight v8;
addto v9 doublepath (0,0)..(0,0) withpen nullpen; addto v9 doublepath (0,0)..(50,20){down} withpen nullpen; addto v9 contour (0,0)..(5000,0)..(1,1)..cycle; show v9; showstats;
'''

METRICS = r'''
designsize := 10; fontmaking := 1; tracingstats := 1; boundarychar := %s; proofing := %d; hppp := 3; vppp := 3; granularity := 1; tracingonline := 0;
def cc(expr c, w, h, d, i) = charcode := c; charwd := w; charht := h; chardp := d; charic := i; chardx := 10; chardy := 0; shipout v enddef;
picture v; v = nullpicture; addto v contour (0,0)..(10,0)..(10,10)..(0,10)..cycle;
for i = 0 step 1 until 70: cc(i, 5+i/31, i/7, i/13, i/3); endfor
cc(200, 2000, 0, 0, 0); cc(-1, 1, 1, 1, 1); cc(300, 1, 2, 3, 4); cc(65.6, 1, 2, 3, 0);
ligtable "A": "B" =: "C", "D" kern .5, "E" |=: 5, "F" =:| 6, "G" |=:| 7, "H" |=:> 8, "I" =:|> 9, "J" |=:|> 10, "K" |=:|>> 11, skipto 3;
ligtable "a": "b": "b" kern .5, "c" kern -.25, 3:: "d" kern 1; ligtable ||: "x" kern .1; ligtable "z": "q" kern 1.5, skipto 5; ligtable 5:: "r" kern 2; ligtable "y": skipto 9;
ligtable 1; ligtable "a": 3; ligtable "Q": "a" kern "b"; ligtable; ligtable "a": "b" kern 1; ligtable 300: "a" kern 1; ligtable "R": "a" foo;
charlist 1: 2: 3: 4; charlist 1: 5; charlist 9, 10; extensible 20: 21, 22, 23, 24; extensible 25: 0, 0, 0, 5; extensible 26; extensible 20: 1,2,3,4; extensible 27: 1,2,3;
fontdimen 1: .25, 3.3, 1.1, 1.2; fontdimen 8: 5, 6; fontdimen 0: 1; fontdimen "a"; fontdimen 3: "b"; fontdimen 1 5;
headerbyte 9: 65, "B", 67; headerbyte 0: 5; headerbyte 1: %s; headerbyte 90: 1, 300, -5; headerbyte "a": 5;
show charexists 5, charexists 100, charexists 256+5;
'''

KERNS = r'''
designsize := %s; fontmaking := 1; tracingstats := 1; boundarychar := %s;
def cc(expr c) = charcode := c; charwd := 5; shipout nullpicture enddef; for i = 0 step 1 until 200: cc(i); endfor
for i = 0 step 1 until 150: ligtable i: for j = 0 step 1 until 9: j kern i/100 + j/50, endfor 11 =: 12; endfor
ligtable 200: 5 kern 100, 6 kern -200, 7 kern 3000; ligtable ||: 7 kern 3, 200 =: 3; ligtable 3 : 4 kern 5;
'''

TRANSFORMS = r'''
transform t; show identity; t = identity scaled 3 shifted (1,2) rotated 45; show t; for i = 0 step 37 until 400: show (1,0) rotated i, sind i, cosd i, angle (cosd i, sind i); endfor
for i = -3 step .777 until 9: show mexp i, mexp (100i), mlog (abs i + .001), sqrt (i*i), i ++ 3, i +-+ .5, floor i, uniformdeviate 100, normaldeviate, i/7, 7/i, i*i, i*1.7, round i, odd i, abs i; endfor
show 1/3 + 2/3, 1.00001, .99999, 32767, 4095.999, -4095.999, 0.5 + .000008, 1/2, 1/65536, 3/1000, .5/3/7, 7/9*3; show 5-3-1, 2*3/4*5, 1<2, 1>2, 1<=1, 1>=1, 1<>1, 1=1, "a"<"b", "a"="a", "ab"<"a", "b">"ab";
show "abc" & "def", substring (1,2) of "abcdef", substring (4,1) of "abcdef", substring (-3,99) of "abc", length "abc", str a.b, decimal 3.14159, decimal -2, char 65 & char 200 & char 10, jobname;
show 2 3; show 2x3; x = 5; show 2x, 2x*3, 1/2x, -x, 3-x, x[1,2], (x,x)*2, 2(x,x), (x,x)/2, .5[(1,2),(3,4)], 2[x,3]; show max(1,2); show min(3); show hex "a", oct "10", ASCII "a", ASCII "ab", byte "a";
show year, month, day, time, charcode, xoffset, tracingtitles; warningcheck := 0; show 5000, 20000+20000; warningcheck := 1; show 5000, 30000; show 32767+1, 32768;
'''

TITLES = r'''
"A title"; tracingtitles := 1; "Another title"; "";  tracingall; tracingonline := 1; "Third"; showstopping := 1; show 1; pausing := 0;
message "x" & "y"; message "%x%%y"; message char 7 & char 200; show char 255, "caf''e"; show "%long" & "abcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyz";
begingroup interim charcode := 65; shipout nullpicture; endgroup; charcode := 66; shipout nullpicture;
special "some special"; numspecial 7.5; special "z" & decimal 3; xoffset := 3; yoffset := -2; charcode := 67; charext := 2; chardx := 5.5; chardy := 1; charwd := 1; shipout nullpicture; charext := 300; charcode := 5; shipout nullpicture;
'''


def plain(name, body, before=''):
    return ('plain ' + name, {'x.mf': body}, ini('\\input plain;', before, 'scrollmode; input x'), CLOCK)


def bare(name, body, *more):
    return ('bare ' + name, {'x.mf': body + '\nend\n'}, list(more) + ini('\\scrollmode; tracingonline := 1; input x'), CLOCK)


def loaded(name, body, before='scrollmode; tracingonline := 1;'):
    """A run as users make them. Pictures are kept in another way than under `-ini`."""
    return ('loaded ' + name, {'x.mf': body + '\nend\n'}, ['-progname=mf', '-base=mf', '\\' + before + ' input x'], CLOCK)


# more edges in a row than 16 bits count, and pictures added, taken away, copied, culled, turned and shifted
FULL_ROW = '''path p; p := (0,0)--(3,0)--(3,2)--(0,2)--cycle; picture v; v := nullpicture;
for j = 1 upto 12: for i = 1 upto 3400: addto v contour p; endfor endfor
show totalweight v; cull v keeping (1,infinity); show totalweight v; show v;'''
ALGEBRA = '''picture a, b, c, d; a := nullpicture; addto a contour fullcircle scaled 20; addto a doublepath (0,0)..(9,30)..(40,2) withpen pencircle scaled 3;
b := a shifted (5,7); addto b contour unitsquare scaled 17 withweight -2; show a, b; c = a + b; show c; c := c - a; show c; c := -c; show c; show totalweight c, length c;
d := a + b + (b shifted (-30,-9)) - a; show d; cull d keeping (1,2) withweight 3; show d; cull d dropping (3,3); show d; cull d keeping (-1,-1); show d;
c := b rotated 90; show c; c := b reflectedabout ((0,0),(1,1)); show c; c := a xscaled 2 yscaled 3; show c; c := (a + b) yscaled -1; show c; addto c also b; show c;
for i = 1 upto 9: addto a contour unitsquare scaled 9 shifted (i,i); addto a also a shifted (i,-i); endfor show a; cull a keeping (2,infinity); show a;
addto a also b withweight 2; show a; a := a shifted (4000,0); show a; a := a shifted (4000,0); b := a - a; show b; cull b keeping (1,1); show b;
charwd := 5; charht := 9; chardp := 0; charcode := 65; shipout d; charcode := 66; shipout a; charcode := 67; shipout nullpicture; charcode := 68; shipout -d;'''


def cases():
    for a in (['-help'], ['--version'], ['-version', '-ini'], ['-bogus'], ['-ini', '-bogus', '\\end'], ['-interaction=foo', '-ini', '\\end'],
              ['-ini'], [], ['-ini', '-jobname', 'foo', '\\show 1; end'], ['-ini', '-jobname=foo bar', '\\show 1; end'], ['-ini', '-jobname="foo', '\\end'],
              ['-ini', '-halt-on-error', '\\show 1; foo) end'], ['-ini', '-file-line-error', 'x'], ['-ini', '-halt-on-error', '-file-line-error', 'x'],
              ['-ini', '-recorder', 'x'], ['-ini', '-output-directory=out', 'x'], ['-ini', '-output-directory=none', 'x'], ['-ini', '-recorder', '-output-directory=out', 'x'],
              ['-ini', '-interaction=batchmode', 'x'], ['-ini', '-interaction=nonstopmode', 'x'], ['-ini', '-interaction=scrollmode', 'x'], ['-ini', '-interaction=errorstopmode', 'x'],
              ['-ini', '-translate-file=cp227.tcx', 'x'], ['-ini', '-translate-file=il2-t1', 'x'], ['-ini', '-translate-file=nothere', 'x'], ['-ini', '-default-translate-file=cp1250cs', 'x'],
              ['-ini', '-8bit', 'x'], ['-ini', '-no-mktex=mf', 'nothere'], ['-ini', 'nothere'], ['-ini', '-kpathsea-debug=0', 'x'], ['-ini', '-progname=foo', 'x'],
              ['-ini', '-cnf-line=max_print_line=50', '-cnf-line=error_line=40', '-cnf-line=half_error_line=20', 'x'], ['-ini', '-cnf-line=main_memory=5000', '\\input plain'],
              ['-ini', '-cnf-line=max_print_line=20', 'x'], ['-ini', '"x"'], ['-ini', 'x.mf'], ['-ini', './x'], ['-ini', 'sub/y'], ['-ini', 'x', 'y'], ['-ini', '\\input', 'x;', 'show 5;', 'end'],
              ['-ini', '--', 'x'], ['-ini', '-parse-first-line', 'f'], ['-ini', '-no-parse-first-line', 'f'], ['-ini', '-no-parse-first-line', '-no-file-line-error', 'f'], ['&nobase', 'x'], ['-base=nobase', 'x'], ['-base', 'nobase', '-no-mktex=fmt', 'x']):
        yield ('option ' + ' '.join(a), {'x.mf': 'show 1; message "caf\xe9 \x80 \x7f"; show foo) ;\nshow (1,2;\nerrmessage "oops"; end\n'.encode('latin-1'),
                                         'f.mf': '%&foo -translate-file=cp227.tcx\nshow 1; message "\x7f"; end\n', 'sub/y.mf': 'show jobname; end\n', 'out': None}, a, CLOCK)
    for name, body in (('errors', ERRORS), ('statements', STATEMENTS), ('macros', MACROS), ('equations', EQUATIONS), ('paths', PATHS), ('transforms', TRANSFORMS), ('titles', TITLES)):
        # each statement on its own, so that one does not hide the next, in runs short of a hundred errors
        lines = [s + ';' for l in body.strip().split('\n') for s in l.split('; ')]
        yield bare(name, body)
        yield plain(name, body, 'tracingonline := 1;')
        for i in range(0, len(lines), 40):
            yield bare('%s %d' % (name, i), '\n'.join(lines[i:i + 40]))
        yield loaded(name, body)
        yield loaded(name + ' traced', body, 'tracingall; tracingonline := 0; tracingstats := 0; tracingcapsules := 0; scrollmode;')
        yield bare(name + ' traced', 'tracingcommands := 3; tracingmacros := 1; tracingequations := 1; tracingrestores := 1; tracingcapsules := 1; tracingchoices := 1;\n' + body)
        yield plain(name + ' traced', body, 'tracingall; tracingonline := 0;')
    for v in ((1, 0, 0, 0, 0, 0), (0, 1, 1, 1, 0, 1), (1, 2, 1, 1, 1, 2), (1, 2, 1, 3, -1, 2), (0, 0, 1, 0, 1, 2)):
        yield bare('pictures %s' % (v,), PICTURES % v)
        yield plain('pictures %s' % (v,), PICTURES % v)
        yield loaded('pictures %s' % (v,), PICTURES % v)
        yield loaded('traced pictures %s' % (v,), PICTURES % v, 'scrollmode; tracingedges := 1; tracingoutput := 1; tracingpens := 1; tracingspecs := 1;')
    yield loaded('full row', FULL_ROW)
    yield loaded('algebra', ALGEBRA)
    yield plain('algebra', ALGEBRA + ' end')
    for v in (('-1', 0, '1, 2, 3'), ('200', 1, '255'), ('65', 2, '"abc"'), ('300', 3, '"x", 5')):
        yield bare('metrics %s' % (v,), METRICS % v)
    for v in (('10', '-1'), ('0', '3'), ('.5', '250'), ('3000', '255'), ('128', '0')):
        yield bare('kerns %s %s' % v, KERNS % v)
    for name, body in (('incomplete if', 'if false:\nshow 1;\n'), ('incomplete def', 'def a =\nshow 1;'), ('incomplete loop', 'for i = 1:\nshow i;'), ('incomplete group', 'begingroup show 1;'),
                       ('incomplete string', 'show "abc\nshow 1;'), ('incomplete parameters', 'def a(expr'), ('incomplete argument', 'def a(text t) = t enddef; a(1'), ('no end', 'show 1;'),
                       ('bad character', b'show 1\xff2; show \x01;\x7f'), ('endless', 'def a = a a enddef; show a;'), ('endless group', 'def a = begingroup a endgroup enddef; show a;'),
                       ('endless input', 'input x;'), ('readstring', 'show readstring;'), ('nonstop readstring', 'nonstopmode; show readstring;'), ('batch', 'batchmode; show 1; errmessage "a"; show readstring;'),
                       ('hundred errors', 'for i = 1 step 1 until 150: errmessage "x"; endfor'), ('hash', 'scantokens for i = 1 step 1 until 3000: "a" & char(97 + i mod 26) & endfor "b";'),
                       ('strings', 'string s[]; for i = 1 step 1 until 4095: s[i] = "ab" & decimal i; endfor for i = 1 step 1 until 4095: s[4096+i] = "ab" & decimal i; endfor'),
                       ('long string', 'string s; s = "0123456789"; for i = 1 step 1 until 20: s := s & s; endfor'), ('long lines', 'show ' + '1+' * 3000 + '1; message "' + 'abc' * 400 + '";'),
                       ('internals', 'forsuffixes s = ' + ','.join('a' * i for i in range(1, 100)) + ': newinternal s, s.a; endfor' + ' '.join('newinternal q%s;' % (chr(97 + i % 26) * (i // 26 + 1)) for i in range(300))),
                       ('crlf', 'show 1;\r\nshow 2;\r\n'), ('trailing', 'show 1;   \n  \t show 2;\n\n\nshow foo;'), ('forbidden', 'outer q; def a = q enddef; if false: q fi; a(1; for i = 1: q endfor; def b text t = t enddef; b q;'),
                       ('dump', 'dump;'), ('big ligtable', 'ligtable 1: for i = 1 step 1 until 4000: for j = 1 step 1 until 5: j kern 1, endfor endfor 1 kern 2;'),
                       ('screen', 'screenrows := 50; openwindow 1 from (0,0) to (50,60) at (-5,30); picture v; v = nullpicture; addto v contour (0,0)..(20,0)..(20,20)..cycle; display v inwindow 1; display v + v inwindow 1; display nullpicture inwindow 1; showstats;')):
        body = body if isinstance(body, bytes) else body.encode()
        yield ('file ' + name, {'x.mf': body}, ini('\\tracingstats := 1; input x'), CLOCK)
        yield ('file scroll ' + name, {'x.mf': body}, ini('\\tracingstats := 1; scrollmode; input x'), dict(CLOCK, MFTERM='trap'))
    yield ('trap', {'trap.mf': read(TRAP + '/trap.mf')}, ['-ini', '-progname=inimf', '\\input trap'], dict(CLOCK, TEXMFCNF=TRAP))
    yield ('trap traced', {'trap.mf': read(TRAP + '/trap.mf')}, ['-ini', 'trap'], CLOCK)
    for font in ('cm/cmr10', 'cm/cmr5', 'cm/cmti10', 'cm/cmbx12', 'cm/cmsy7', 'cm/cmex10', 'cm/cmmi8', 'cm/cmtt10', 'cm/cmss17', 'cm/cmfib8', 'cm/cmcsc10', 'cm/cmdunh10', 'cm/cmff10', 'cm/cminch',
                 'knuth-lib/logo10', 'knuth-lib/logobf10', 'knuth-lib/manfnt', 'latex-fonts/lasy10', 'latex-fonts/line10', 'latex-fonts/circlew10', 'amsfonts/symbols/msam10', 'rsfs/rsfs10', 'wasy/wasy10', 'stmaryrd/stmary10',
                 'ec/ecrm1000', 'dingbat/ark10', 'bbm/bbm10', 'gothic/yfrak'):
        font = font.split('/')[-1]
        for mode in ('cx', 'ljfour', 'proof') if font in ('cmr10', 'logo10', 'manfnt', 'cmex10') else ('cx',):
            yield ('font %s %s' % (font, mode), {}, ini('\\input plain; input modes; mode := %s; tracingstats := 1; batchmode; input %s' % (mode, font)), CLOCK)
            yield ('loaded font %s %s' % (font, mode), {}, ['-progname=mf', '-base=mf', '\\mode=%s; batchmode; input %s' % (mode, font)], CLOCK)
    for mode in ('smoke', 'epson', 'supre'):
        yield ('font mag ' + mode, {}, ini('\\input plain; input modes; mode := %s; mag := magstep 1.5; input logo8' % mode), CLOCK)
    for t in ('tracingtitles', 'tracingequations', 'tracingcapsules', 'tracingchoices', 'tracingspecs', 'tracingpens', 'tracingcommands', 'tracingrestores', 'tracingmacros', 'tracingedges', 'tracingoutput', 'tracingstats'):
        yield ('traced font ' + t, {}, ini('\\input plain; input modes; mode := cx; %s := 1; batchmode; input logo10' % t), CLOCK)
    yield ('base mf.ini', {}, ['-ini', '-jobname=mf', '-translate-file=cp227.tcx', 'mf.ini'], CLOCK)
    yield ('base plain', {}, ['-ini', '\\input plain; dump'], CLOCK)
