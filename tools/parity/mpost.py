"""MetaPost parity suite: the language, figures in every format, fonts, dashes, TFM files, TeX material, number systems and options."""
import os
import re
import mf
import troff
from run import ROOT

CLOCK = {'SOURCE_DATE_EPOCH': '1700000000', 'FORCE_SOURCE_DATE': '1', 'TZ': 'UTC', 'TEX': os.path.join(ROOT, 'texlive-release/bin/universal-darwin/tex')}


INTERVALS = r'''
def ends(expr x) = show interval_get_left_endpoint x, interval_get_right_endpoint x; enddef; def span = interval_set enddef;
for x = 1/3, span(1,2), span(-1,1), span(-3,-2), span(0,1), span(-4,0), 0, .1, 7.5, -2.25: ends(x); ends(abs x); ends(floor x); ends(sqrt x); ends(mexp x); ends(mlog x); ends(sind x); ends(cosd x); ends(sind (90x)); ends(cosd (90x)); ends(round x); show odd x;
for y = 1/3, span(1,2), span(-1,1), span(-3,-2), span(0,1), span(-4,0), 5, .1: show x, y; ends(x + y); ends(x - y); ends(x * y); if not (y = 0): ends(x / y); ends(x mod y); ends(y div 2); fi ends(x ++ y); ends(y +-+ x); ends(angle(x, y)); show x < y, x = y, x <= y, x > y, x >= y, x <> y; ends(max(x, y)); ends(.3[x, y]); endfor endfor
path p[]; p1 = (0,0)..(20,40)..(60,30); p2 = (0,0){up}..{right}(40,40); p3 = (0,0){dir 100}..{dir 3}(3,17); p4 = (0,0)..tension 1.3..(5,6)..tension atleast 2..(8,4)..controls (1,2) and (3,3)..(4,5)..cycle; p5 = (0,0){curl 3}..(5,9)..{curl .2}(20,1); p6 = (span(0,1),0)..(10,span(9,10))..cycle;
for i = 1 upto 6: show p[i]; for t = 0 upto 2: ends(xpart postcontrol t of p[i]); ends(ypart precontrol t of p[i]); endfor show arclength p[i], directiontime (1,1) of p[i]; show p[i] intersectiontimes p1; endfor
x = span(1,2) * y; 3 = y; ends(x); 3a + b = span(6,7); showdependencies; b = 2; ends(a); numberprecision := 10; ends(1/3); ends(sqrt 2); ends(2 ++ 3); show 1/3; numberprecision := 200; ends(1/3); ends(mexp 300); show sind 30;
'''


def mask(data, digits=b'9'):
    """Drops the addresses of nodes in memory and the random names of temporary files."""
    address = b'\n?'.join(re.escape(bytes([c])) for c in b'CAPSULE0x')
    data = re.sub(address + rb'(\n?[0-9a-f]){' + digits + b'}', lambda m: b'CAPSULE' + b'\n' * m.group().count(b'\n'), data)
    data = data.replace(os.path.join(ROOT, 'texlive-release/bin/universal-darwin').encode(), b'BIN')
    data = re.sub(rb'(?<=\n)( ?)D\(', rb'\1_D(', data)
    return re.sub(rb'mp[0-9A-Za-z]{6}(?=\.(tex|log|dvi))', b'mpXXXXXX', data)


# Not compared: a TeX program that cannot be started, after which the release goes on in two copies of itself, and the
# colour parts of an empty picture, which end it.
DRAWING = r'''
draw (0,0)..(30,20)..(60,0); draw (0,0){up}..{right}(40,40) withpen pensquare scaled 3; fill fullcircle scaled 40 shifted (100,0) withcolor .3[red,blue];
unfill unitsquare scaled 20; filldraw unitsquare scaled 15 rotated 30 withpen pencircle xscaled 3 yscaled 1; undraw (0,0)--(5,5);
draw (0,0)--(50,0) dashed evenly; draw (0,5)--(50,5) dashed withdots scaled .5; draw (0,10)--(50,10) dashed evenly scaled 2 shifted (3,0) withpen pencircle scaled 2;
draw fullcircle scaled 30 dashed dashpattern(on 3 off 2 on 1 off 2); drawarrow (0,0)..(20,40)..(60,30); drawdblarrow (5,0)--(50,40);
pickup pencircle scaled 2; drawdot (3,4); pickup penrazor rotated 30 scaled 4; draw (0,0)..(10,30)..(40,10); pickup makepen((0,0)--(3,0)--(1,2)--cycle); draw (0,0)--(20,0)--(20,20)--cycle;
pickup defaultpen; draw (0,0) withcolor (.1,.2,.3,.4); draw (1,1)--(2,2) withcmykcolor (0,1,0,.5); draw (1,2)--(3,2) withgreyscale .4; draw (1,3)--(3,3) withoutcolor; draw (1,3)--(3,3) withrgbcolor (1,0,0);
fill (0,0)--(10,0)--(10,10)--cycle withprescript "pre one" withprescript "pre two" withpostscript "post"; special "% a special"; linecap := butt; linejoin := mitered; miterlimit := 2;
draw (0,0)--(20,1)--(0,2); linecap := squared; linejoin := beveled; draw (0,0)--(20,1)--(0,2) withpen pencircle scaled 5; clip currentpicture to unitsquare scaled 70 shifted (-10,-10);
draw bbox currentpicture; label.rt("plain text", (30,3)); dotlabel.ulft("(x\y)", (3,3)); draw "Rotated" infont "cmr10" scaled 2 rotated 30; draw "caf" & char 233 & "(" infont "ptmr8r" slanted .3;
setbounds currentpicture to unitsquare scaled 100; draw thelabel("over", origin) withcolor green; fill buildcycle(fullcircle scaled 30, (0,-50)--(0,50)); draw unitsquare scaled 10 withpen pencircle yscaled 0 scaled 3;
picture pp; pp := currentpicture; currentpicture := nullpicture; draw pp rotated 45; draw pp scaled .5 shifted (100,100) withcolor red; draw pp xscaled -1;
'''

PARTS = r'''
picture p; p = nullpicture; addto p contour unitsquare scaled 10 withcolor red withpen pencircle; addto p doublepath (0,0)--(9,9) dashed evenly withcolor (1,2,3,4) withprescript "a" withpostscript "b";
addto p also "text" infont "cmr10" shifted (3,4) scaled 2; clip p to unitsquare scaled 5; setbounds p to fullcircle; addto p contour unitsquare withgreyscale .3;
for q within p: show filled q, stroked q, textual q, clipped q, bounded q, colormodel q; show pathpart q, penpart q, dashpart q, textpart q, fontpart q; show redpart q, greenpart q, bluepart q; show cyanpart q, magentapart q, yellowpart q, blackpart q, greypart q; show xpart q, xxpart q, xypart q; show prescriptpart q, postscriptpart q; show llcorner q, urcorner q; endfor
show length p; show p; show nullpicture; show llcorner nullpicture; show urcorner p; show ulcorner unitsquare, lrcorner pencircle; show center p; show colormodel nullpicture;
show evenly; show dashpart evenly; show p rotated 30; show p xscaled 2; show -p; show arclength fullcircle; show arctime 1 of fullcircle; show arctime -1 of (0,0)..(3,4); show arctime 100 of (0,0)..(3,4)..(6,0);
show arclength ((0,0)..(10,3)..tension 3..(4,4)..cycle); show arctime 9 of ((0,0)..(4,4)..cycle); show envelope pensquare of ((0,0)..(10,10)); show envelope pencircle of ((0,0)..(1,1)); show envelope 3 of (0,0);
linejoin := 0; show envelope (pensquare rotated 20) of ((0,0)--(10,0)--(10,10)--cycle); linejoin := 1; show envelope (pensquare rotated 20) of ((0,0)--(10,0)--(10,10)--cycle); linejoin := 2; show envelope (makepen((0,0)--(3,0)--(1,2)--cycle)) of ((0,0)--(10,0)--(10,10));
show glyph "A" of "cmr10"; show glyph 65 of "logo10"; show glyph "nothere" of "cmr10"; show glyph 300 of "cmr10"; show glyph "a" of "nofont"; show "a" infont "nofont"; show fontsize "cmr10"; show fontsize "nofont";
show substring (1,3) of "abcdef"; show length "abc"; show ASCII "a"; show char 65; show 7 div 2, 7 mod 2, -7 div 2, -7 mod 2, 7.5 mod 2; show (1,2) dotprod (3,4); show decimal 3.14159;
show turningnumber fullcircle, turningnumber reverse fullcircle; show path fullcircle, pen pencircle, picture nullpicture, color red, cmykcolor (1,2,3,4), pair (1,2), string "s", boolean true, numeric 1, transform identity;
show makepath pencircle scaled 3; show makepen fullcircle; show makepath makepen (unitsquare scaled 3); show intersectiontimes; show (0,0)--(5,5) intersectiontimes (0,5)--(5,0); show fullcircle intersectionpoint unitsquare;
show subpath (.5,2.5) of fullcircle; show direction 1 of fullcircle, precontrol 1 of fullcircle, postcontrol 1 of fullcircle; show directiontime (1,1) of fullcircle; show unitvector (3,4), inverse identity, 3 ++ 4, 5 +-+ 4, abs (3,4);
show red + blue, 2red - green, red = blue, red < blue, (1,2,3,4) + (1,1,1,1); show .5[red,green]; color c; redpart c = 3; show c; cmykcolor d; blackpart d = 2; show d; show known c; c = (1,2,3); d = 2(1,2,3,4) - d; show c; show d;
'''

FIGURES = r'''
prologues := %d; mpprocset := %d; outputtemplate := "%s"; truecorners := %d; defaultscale := 1.1; restoreclipcolor := %d; tracinglostchars := 1;
beginfig(1) draw btex $x^2$ and \TeX etex scaled 1.5; draw (0,0)..(20,30)..(50,5) withcolor red; label.rt("abc (def) \", (3,4)); draw "A" & char 200 infont "ptmr8r"; endfig;
beginfig(-3) fill fullcircle scaled 30 withcolor (.1,.5,.7); draw fullcircle scaled 30 dashed evenly withpen pencircle scaled 1.5; clip currentpicture to unitsquare scaled 20; draw (0,0)--(20,20) withcolor (.1,.5,.7); endfig;
beginfig(70) draw "Some text" infont "cmr10"; draw "more" infont "cmr10" scaled 2; draw "text" infont "cmr10" rotated 90; draw "math" infont "cmmi10"; draw "x" infont "cmsy10" xscaled 2; setbounds currentpicture to unitsquare; endfig;
beginfig(8) draw (0,0)..(1000,3000)..(-2000,1.23456); fill (0,0)--(1,0)--(1,.00002)--cycle; draw origin withpen pencircle scaled 50; endfig;
beginfig(9) endfig; beginfig(10.4) for i = 0 upto 50: draw (i,0)--(0,i) withcolor (i/50)[black,white]; endfor endfig;
beginfig(11) special "one"; draw origin; special "two"; draw textext("a"); endfig;
'''

FILES = r'''
string s; write "one" to "f.txt"; write "two" & char 200 & char 10 & "x" to "f.txt"; write EOF to "f.txt"; s = readfrom "f.txt"; show s; show readfrom "f.txt"; show readfrom "f.txt"; show readfrom "nothere.txt"; closefrom "f.txt"; show readfrom "f.txt";
write 3 to "f.txt"; write "a" to 3; write "again" to "f.txt"; show readfrom 3; scantokens "show 3"; scantokens "show 4; show"; scantokens ""; show scantokens "1+2"; message "hi" & char 7 & char 200; message 3; errmessage "bad"; errhelp "help%%%%more%%lines"; errmessage "bad"; errhelp ""; errmessage "again";
filenametemplate "%%j-%%3c.x"; show outputtemplate; outputtemplate := "%%{charcode}-%%y%%m%%d%%H%%M-%%j%%%%-%%o-%%q-%%{foo}"; beginfig(3) draw origin; endfig; show outputfilename; outputfilename := "x"; jobname := "abc"; show jobname; outputformat := "foo"; shipout nullpicture;
show mpversion; show day, month, year, time, hour, minute; show numbersystem, numberprecision; numberprecision := 5; show prologues; show hppp, vppp; show makepen 3; fontmapfile "nothere.map"; fontmapline "cmr10 Foo <cmr10.pfb"; fontmapline "+x"; fontmapfile 3;
randomseed := 7; show uniformdeviate 5, uniformdeviate 100, normaldeviate, uniformdeviate -3; randomseed := 1.5; show normaldeviate, normaldeviate; warningcheck := 0; show 5000; x := 40000; show 32767+1; show 1/.00001; show 4095*8; fontmaking := 1; show fontmaking;
newinternal string t; t := "abc"; show t; t := 3; newinternal u; u := "x"; show u; newinternal numeric v; show v; tracingstats := 1; show textual 3; show stroked "a"; show clipped (1,2); runscript "x"; maketext "y"; btex a etex; show 1 withcolor red; draw 3; fill (0,0); shipout 3; addto 3 also p; addto x also nullpicture; clip y to unitsquare; clip currentpicture to (0,0); setbounds currentpicture to 3;
'''

# Figures for the pixels of PNG files.
PIXELS = r'''
beginfig(1) fill fullcircle scaled 50; endfig;
beginfig(2) draw (0,0)..(20,30)..(50,5) withpen pencircle scaled 3 withcolor red; endfig;
beginfig(3) draw (0,0)--(20,30)--(50,5)--cycle withpen pencircle scaled 3 withcolor red; endfig;
beginfig(4) fill unitsquare scaled 13.3 withcolor .3; endfig;
beginfig(5) linejoin := mitered; linecap := butt; draw unitsquare scaled 13.3; draw (20,3)--(30,3)--(30,17.2); endfig;
beginfig(6) draw (0,0)--(20,30)--(50,5)--cycle; linecap:=squared; draw (3,3)--(50,3)..(60,40); linejoin:=beveled; draw (0,10)--(20,40)--(50,15); endfig;
beginfig(7) draw (0,0)--(50,0) dashed evenly; draw (0,5)..(50,15)..(70,2) dashed withdots scaled .5; draw (0,10)--(50,10) dashed evenly scaled 2 shifted (3,0) withpen pencircle scaled 2; endfig;
beginfig(8) linecap:=butt; linejoin:=mitered; draw (0,0)--(50,0)--(50,30)--cycle dashed evenly; draw unitsquare scaled 40 dashed evenly scaled 1.7; linecap:=squared; draw unitsquare scaled 30 dashed evenly scaled 1.7; endfig;
beginfig(9) fill fullcircle scaled 30; clip currentpicture to unitsquare scaled 20 rotated 10; draw (0,0)--(20,20) withcolor (.1,.5,.7); endfig;
beginfig(10) draw "Text" infont "cmr10" scaled 2; draw "more" infont "cmmi10" rotated 30; draw "xy" infont "ptmr8r" slanted .3; endfig;
beginfig(11) draw fullcircle scaled 30 withpen pencircle xscaled 3 yscaled .4 rotated 30; fill fullcircle xscaled 30 yscaled 10 withpen pencircle scaled 3 withcolor blue; endfig;
beginfig(12) for i=0 upto 9: draw (0,i*4)..(20,i*4+uniformdeviate 9)..(50+i,i*3)..(70,20) withpen pencircle scaled (i/3) withcolor (i/9)[red,blue]; endfor; endfig;
beginfig(13) linejoin:=mitered; miterlimit:=10; linecap:=butt; draw for i=0 upto 30: (uniformdeviate 90,uniformdeviate 80)-- endfor (0,0) withpen pencircle scaled 1.3; endfig;
beginfig(14) linejoin:=rounded; linecap:=rounded; draw for i=0 upto 30: (uniformdeviate 90,uniformdeviate 80).. endfor (0,0) withpen pencircle scaled 1.3 dashed evenly; endfig;
beginfig(15) fill for i=0 upto 30: (uniformdeviate 90,uniformdeviate 80).. endfor cycle; endfig;
beginfig(16) fill for i=0 upto 30: (uniformdeviate 90,uniformdeviate 80)-- endfor cycle withcolor green; clip currentpicture to fullcircle scaled 60 shifted (40,40); clip currentpicture to unitsquare scaled 50 shifted (10.3,10.4); fill fullcircle scaled 9; endfig;
beginfig(17) for i=0 upto 20: draw (uniformdeviate 90,uniformdeviate 80)--(uniformdeviate 90,uniformdeviate 80) withpen pencircle xscaled 4 yscaled uniformdeviate 2 rotated uniformdeviate 90; endfor clip currentpicture to (0,0)--(50,0)--(50,30)--(20,30)--(20,60)--(0,60)--cycle; endfig;
beginfig(18) linejoin:=beveled; linecap:=squared; for i=0 upto 20: draw (uniformdeviate 90,uniformdeviate 80)--(uniformdeviate 90,uniformdeviate 80)..(uniformdeviate 90,uniformdeviate 80) dashed evenly scaled uniformdeviate 3; endfor endfig;
beginfig(19) fill unitsquare scaled 30; for i=0 upto 20: draw (uniformdeviate 90,floor uniformdeviate 80) withpen pencircle scaled uniformdeviate 7; endfor setbounds currentpicture to unitsquare scaled 50 shifted (20.3,20.7); endfig;
beginfig(20) linejoin:=mitered; linecap:=butt; for i=0 upto 5: draw unitsquare scaled (i*7.7) shifted (i,i/3) withpen pencircle scaled .7; draw (i*8,0)--(i*8,40)--(i*8+4,40) dashed evenly scaled .8; endfor setbounds currentpicture to unitsquare scaled 33.3 shifted (2,3); endfig;
beginfig(21) endfig; beginfig(22) draw (0,0)..(20,20) dashed evenly scaled .01; draw (0,0)--(0,30) dashed evenly scaled .01 withpen pencircle scaled 3; linecap:=rounded; draw (10,0)--(10,30) dashed evenly scaled .02 withpen pencircle scaled 3; draw (20,0)--(30,30) dashed withdots scaled .01 withpen pencircle scaled 3; draw (33,3) withpen pencircle scaled 0; endfig;
beginfig(23) draw "Rotated Text" infont "cmr10" scaled .7 rotated 30; draw "abc" infont "cmti10" xscaled -2 yscaled 3; draw "clip" infont "cmr17" scaled 3; clip currentpicture to fullcircle scaled 50; draw "x" infont "cmr10" xscaled 3 withcolor (.1,.2,.3,.4); endfig;
'''

PENS = r'''
beginfig(1) for p = pencircle, pencircle scaled 1.6, pencircle xscaled 3 yscaled .2, pencircle xscaled .2 yscaled 3 rotated 30, pencircle scaled 0, pensquare scaled 2, pencircle shifted (1,2):
draw (0,0)..(30,20)..(60,0) withpen p; draw (0,10)--(40,10) withpen p dashed evenly; draw (3,4) withpen p; draw fullcircle scaled 20 withpen p; fill fullcircle scaled 20 withpen p withcolor .5white; endfor endfig;
beginfig(2) drawoptions(withcolor (.2,.9,1.4,0)); draw (-10,-20)--(30,40); draw "a<b>&c" & char 5 & char 200 infont "cmr10" rotated 30; special "<!-- mine -->"; clip currentpicture to unitsquare scaled 20;
clip currentpicture to unitsquare scaled 10; setbounds currentpicture to unitsquare scaled 50; draw (1,1) withcolor (0,.5,1,1); fill unitsquare withgreyscale .3; endfig; beginfig(3) endfig;
linejoin := 0; linecap := 0; miterlimit := 4; beginfig(4) draw (0,0)--(3,3)--(0,1); draw btex x etex withprescript "a" withpostscript "b"; fill unitsquare withcolor .3 withprescript "a" withpostscript "b"; endfig;
'''
SYSTEMS = ('double', 'decimal', 'binary', 'interval')
NUMBERS = r'''
show 1e5, 1.5e-3, 2E+2, 3e, 4.e1, .5e1, 1e400, 1e-400, 1e300*1e10, 5000000000000000000, 100000/3, 1/3, 2/3, 1e-7, 123456789012345678;
show uniformdeviate 1, uniformdeviate 10, uniformdeviate -3, normaldeviate, normaldeviate, uniformdeviate 1e10; randomseed := 77; show uniformdeviate 1, normaldeviate, uniformdeviate 0;
for i = 1 upto 120: show uniformdeviate i; endfor
for x = -7.3, -1, -.001, 0, .3, 1, 2.5, 30, 45, 89.9, 90, 100, 1000.7: show sind x, cosd x, mexp x, floor x, round x, odd x, sqrt abs x, mlog (abs x + 1), x ++ 3, 5 +-+ x, angle (x, 1), angle (1, x), x mod 3, x div 3, decimal x, x*x, x/7, dir x, 3x - 5x; endfor
show numbersystem, numberprecision, infinity, epsilon, unity; numberprecision := 40; show numberprecision, 1/3; numberprecision := 5; numberprecision := 5000;
show (0,0)--(10,10) intersectiontimes (0,10)--(10,0), fullcircle intersectiontimes unitsquare, (0,0)..(5,9)..(10,0) intersectiontimes (0,3)..(4,1)..(12,3); show directiontime (1,.3) of fullcircle, arclength fullcircle, arctime 1 of fullcircle, turningnumber fullcircle;
z1 = whatever[(0,0),(3,5)] = whatever[(0,3),(5,0)]; show z1; x3 + y3 = 5; x3 - y3 = 1/3; show z3; 3a + b = 7; showdependencies; b = 2; show a;
show interval_get_left_endpoint 3; show 3 interval_set 4; show 1,000; show 3.1415926535897932384626433832795028841971693993751;
'''
STOPS = (('text', 'abc'), ('no end', 'show 1;'), ('open if', 'if true: show 1; end'), ('open group', 'begingroup show 1; end'), ('dump', 'dump'), ('mpxbreak', 'mpxbreak; etex; show 1; end'),
         ('open btex', 'draw btex abc; end'), ('stop', 'errorstopmode; show 1 2; end'), ('batch', 'batchmode; show 1 2; end'), ('long line', 'show "%s"; end' % ('abcdefghi ' * 60)), ('bytes', b'show "\xe9\xff\x01"; show a\xe9b; end'),
         ('nested input', 'input y; show 3; end'), ('missing input', 'input nothere; end'), ('quoted', 'input "sub/z w"; end'), ('hundred', 'show 1 for i = 1 upto 120: + "a" endfor; end'), ('recursion', 'def a = b enddef; def b = 1 + a enddef; show 3; end'))

# When `a` goes away `c` becomes `b - 60000`, out of range: errors, and ends of the run, while memory is tidied up.
LOST = 'numeric a,b,c; warningcheck := 0; %sb = .5a + 3000*10; c = .5a - 3000*10; %s; show b,c; showdependencies; end\n'
LOSSES = (('numeric', 'numeric a'), ('assign', 'a := 3'), ('capsule', 'show whatever + a; numeric a'), ('macro', 'def f = numeric a; show 5; enddef; f'), ('scan', 'scantokens "numeric a; show 9;"'),
          ('figure', 'beginfig(3); draw (0,0)--(1,1); numeric a; draw (3,3)--(9,9); endfig'), ('write', 'write "x" to "o"; numeric a; write "y" to "o"'), ('hundred', 'for i = 1 upto 120: numeric a,b,c; b = .5a + 3000*10; c = .5a - 3000*10; numeric a; endfor'),
          ('group', 'show 3 + begingroup save a,b,c; b = .5a + 3000*10; c = .5a - 3000*10; 7 endgroup'))

TEX = r'''
verbatimtex \def\foo{Foo} %% comment
etex
beginfig(1) draw btex \foo\ $\sqrt{x^2+1}$ etex; label.top(btex a "quoted" %% bar
 b etex, (3,4)); draw btex \vrule height 10pt width 3pt etex rotated 30; endfig;
beginfig(2) draw btex \special{color push rgb 1 0 0}red \special{color push Orchid}\foo\special{color pop}\special{color pop} \special{color push cmyk 0 1 0 0}x\special{color pop}\special{color push gray .5}y\special{color pop} etex; label(TEX("ab"), origin); endfig;
%s
end
'''

TRACES = ('tracingtitles', 'tracingequations', 'tracingcapsules', 'tracingchoices', 'tracingspecs', 'tracingcommands', 'tracingrestores', 'tracingmacros', 'tracingoutput', 'tracingstats', 'tracingonline')
OPTIONS = (['-help'], ['--version'], ['-version'], ['-bogus'], ['-interaction=foo', 'x'], ['-ini', 'x'], ['-ini', 'nothere'], ['x', 'show 5;', 'end'], ['-jobname=foo', 'x'], ['-jobname=foo.bar', 'x'], ['-jobname', 'a b', 'x'],
           ['-halt-on-error', 'x'], ['-file-line-error', 'x'], ['-recorder', 'x'], ['-output-directory=out', 'x'], ['-recorder', '-output-directory=out', 'x'], ['-interaction=batchmode', 'x'], ['-interaction=nonstopmode', 'x'],
           ['-interaction=errorstopmode', 'x'], ['-8bit', 'x'], ['-progname=foo', 'x'], ['-mem=mfplain', 'x'], ['-mem=nothere', 'x'], ['&mfplain', 'x'], ['&plain', 'x'], ['-s', 'prologues=3', 'x'], ['-s', 'outputformat="svg"', 'x'],
           ['-s', 'foo=3', 'x'], ['-s', 'prologues="a"', 'x'], ['-s', 'outputtemplate="%j-%c.eps"', '-s', 'hour=30000', 'x'], ['-T', 'x'], ['-troff', 'x'], ['-tex=' + CLOCK['TEX'], 't'], ['-restricted', 't'], ['x.mp'], ['./x'], ['sub/y'], ['\\input x'],
           ['\\show 1;', 'end'], ['--', 'x'], ['-debug', 'x'], ['-numbersystem=foo', 'x'], ['-math=scaled', 'x'], ['-parse-first-line', 'f'], ['f'], ['-no-file-line-error', 'x'], [], ['-kpathsea-debug=0', 'x'], ['-dvitomp'], ['-dvitomp', 'nothere'], ['-dvitomp', '-help'])


def run(name, body, args=('-interaction=scrollmode',), files={}):
    return (name, dict({'x.mp': body}, **files), list(args) + ['x'], CLOCK)


def cases():
    files = {'x.mp': b'show 1; message "caf\xe9 \x80 \x7f"; show foo) ;\nshow (1,2;\nerrmessage "oops"; beginfig(1) draw (0,0)--(3,4); endfig; end\n', 'out': None, 'sub/y.mp': 'show jobname; end\n',
             'f.mp': '%&mfplain\nshow mode; end\n', 't.mp': 'beginfig(1) draw btex abc etex; endfig; end\n'}
    for a in OPTIONS:
        yield ('option ' + ' '.join(a), files, a, CLOCK)
    for name, body in (('errors', 'randomseed := 5;\n' + mf.ERRORS), ('statements', mf.STATEMENTS), ('macros', mf.MACROS), ('equations', mf.EQUATIONS), ('paths', mf.PATHS), ('transforms', 'randomseed := 5;\n' + mf.TRANSFORMS), ('titles', mf.TITLES),
                       ('drawing', DRAWING), ('parts', PARTS), ('files', FILES % ())):
        lines = [s + ';' for l in body.strip().split('\n') for s in l.split('; ')]
        yield run(name + ' ini', body + 'end\n', ['-ini', '-interaction=scrollmode'])
        yield run(name + ' plain', 'tracingonline := 1;' + body + 'end\n')
        yield run(name + ' figure', 'beginfig(1)' + body + 'endfig; end\n')
        # the loops at the end of the macros cannot be cut in two: they would read the end of the file forever
        for i in range(0, 60 if name == 'macros' else len(lines), 30):
            text = '\n'.join(lines[i:i + 30])
            if 'deviate' in text:
                text = 'randomseed := 5;\n' + text
            yield run('%s %d' % (name, i), text + '\nend\n')
        yield run(name + ' traced', 'tracingall; tracingonline := 0;' + body + 'end\n')
    for name, body in LOSSES:
        for trace in ('', 'tracingall; '):
            for a in (['-halt-on-error'], ['-interaction=nonstopmode'], ['-numbersystem=double', '-halt-on-error']):
                yield run('loss %s %s%s' % (name, trace, a[-1]), LOST % (trace, body), a)
    for t in TRACES:
        yield run('trace ' + t, t + ' := 2; beginfig(1)' + DRAWING + 'endfig; end\n')
    for f in ((0, 0, '%j.%c', 0, 0), (1, 0, '%j-%4c.mps', 1, 1), (2, 1, '%j%c.eps', 0, 1), (3, 0, '%j%c.eps', 1, 0), (3, 1, '%c', 0, 1), (-1, 0, '%j.%c', 0, 0)):
        yield run('figures %s' % (f,), FIGURES % f + 'end\n')
    for f in ('cmr10', 'cmex10', 'logo10', 'ptmr8r', 'pzdr', 'ecrm1000', 'cmtt10', 'pplri8t'):
        for p in (0, 2, 3):
            yield run('font %s %d' % (f, p), 'prologues := %d; beginfig(1) for i = 0 upto 255: draw char i infont "%s" shifted (10i,0); endfor endfig; end\n' % (p, f))
    for p in (0, 1, 3):
        svg = 'outputformat := "svg"; prologues := %d; ' % p
        yield run('svg drawing %d' % p, svg + 'beginfig(1)' + DRAWING + 'endfig; end\n')
        yield run('svg figures %d' % p, svg + FIGURES % (p, 0, '%j-%c.svg', 0, 0) + 'end\n')
        yield run('svg pens %d' % p, svg + PENS + 'end\n')
        for f in ('cmr10', 'ptmr8r', 'ptmri8r', 'ecrm1000', 'pplri8t', 'nofont'):
            yield run('svg font %s %d' % (f, p), svg + 'beginfig(1) for i = %s: draw char i infont "%s" shifted (10i,0); endfor endfig; end\n' % ('33 upto 126' if p == 3 and f[:3] == 'ptm' else '0 upto 255', f))      # a glyph that is not there ends the release
    for i, (f, a) in enumerate((f, a) for f in ('rgba', 'rgb', 'graya', 'gray') for a in ('none', 'fast', 'good', 'best')):
        for scale in (4, .7):
            yield run('png %s %s %s' % (f, a, scale), 'outputformat := "png"; outputformatoptions := "format=%s antialias=%s"; outputtemplate := "%%j-%%c.png"; hppp := vppp := 1/%s; randomseed := %d;\n' % (f, a, scale, i) + PIXELS + 'end\n')
    drawing = DRAWING.replace('yscaled 0 scaled 3', 'yscaled .1 scaled 3')      # a flat pen ends the drawing in the release
    png = 'outputformat := "png"; outputtemplate := "%j-%c.png"; '
    yield run('png drawing', png + 'beginfig(1)' + drawing + 'endfig; hppp := .3; vppp := .8; beginfig(2)' + drawing.replace('picture pp;', '') + 'endfig; end\n')
    yield run('png figures', png + FIGURES % (0, 0, '%j-%c.png', 0, 0) + 'end\n')
    yield run('png pens', png + PENS + 'end\n')
    for o in ('', 'format=foo', 'antialias=foo', 'format=gray', 'antialias=none format=rgb', 'format = gray', 'foo=1 format=graya', 'format=rgb,antialias=fast'):
        yield run('png options ' + o, png + 'outputformatoptions := "%s"; beginfig(1) draw fullcircle scaled 20 withcolor red; endfig; end\n' % o)
    for f in ('cmr10', 'ptmr8r', 'pplri8t', 'nofont'):
        yield run('png font ' + f, png + 'beginfig(1) for i = 33 upto 126: draw char i infont "%s" shifted (10i,0); endfor endfig; end\n' % f)
    yield run('interval ends', INTERVALS + 'end\n', ['-numbersystem=interval', '-interaction=scrollmode'])
    for system in SYSTEMS:
        for name, body in (('errors', mf.ERRORS), ('equations', mf.EQUATIONS), ('paths', mf.PATHS), ('transforms', mf.TRANSFORMS), ('drawing', DRAWING), ('parts', PARTS), ('numbers', NUMBERS)):
            trace = 'randomseed := 5; tracingall; tracingonline := 0; '
            if system != 'double':
                # The release aborts on the envelope of a pen with corners in `decimal`, and on tracingspecs in
                # `binary`; with fewer than eight digits its times of intersections go wrong. In `binary` the points of
                # a path can have a thousand digits, when their memory was first used by plain.mp.
                body = ';'.join(x for x in body.split(';') if not any(w in x for w in ('envelope', 'pensquare', 'makepen', 'penrazor') + (('evenly',) if system in ('binary', 'interval') else ()))).replace('numberprecision := 5;', 'numberprecision := 12;')
                trace += 'tracingspecs := 0; '
            if system == 'interval':        # it is computed, and then something else is given back
                body = re.sub(r'uniformdeviate', 'floor', body)
            yield run('%s %s' % (system, name), 'randomseed := 5;' + body + 'end\n', ['-numbersystem=' + system, '-interaction=scrollmode'])
            yield run('%s %s figure' % (system, name), trace + 'beginfig(1)' + body + 'endfig; end\n', ['-numbersystem=' + system, '-interaction=scrollmode'])
    for i, (name, body) in enumerate(STOPS):
        yield run('stop ' + name, body, files={'y.mp': 'show 1\n  +2;', 'sub/z w.mp': 'show jobname;\n'})
        yield run('stop here ' + name, body, [], files={'y.mp': 'show 1\n  +2;', 'sub/z w.mp': 'show jobname;\n'})
    for name, more in (('good', ''), ('late error', 'draw btex \\undefined etex;'), ('unclosed', 'draw btex { etex;'), ('vf', 'draw btex \\font\\x=ptmr8t \\x Hello \\font\\y=ptmri8t scaled 2000 \\y f\\char200 etex;'), ('empty', 'draw btex etex;')):
        for p in (0, 3):
            yield run('tex %s %d' % (name, p), 'prologues := %d;' % p + TEX % more)
    for v in (('-1', 0, '1, 2, 3'), ('200', 1, '255'), ('65', 2, '"abc"'), ('300', 3, '"x", 5')):
        yield run('metrics %s' % (v,), 'fontmaking := 1; def cullit = enddef;' + mf.METRICS % v + 'end\n')
    for v in (('10', '-1'), ('0', '3'), ('.5', '250'), ('3000', '255'), ('128', '0')):
        yield run('kerns %s %s' % v, mf.KERNS % v + 'end\n')
    for font in ('cmr10', 'cmex10', 'cmti10', 'cmsy7', 'logo10', 'manfnt', 'msam10', 'rsfs10'):
        yield ('mfplain ' + font, {}, ['-mem=mfplain', '\\mode := proof; prologues := 1; batchmode; input ' + font], CLOCK)
    for name, files, args, env in troff.cases():
        yield (name, files, args, dict(CLOCK, **env))
