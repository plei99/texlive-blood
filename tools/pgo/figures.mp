% Drawing, clipping, text, equations and macros, for the profile of MetaPost.
prologues := 3;
input boxes; input graph;
vardef leaf(expr p, d, s) = p{dir d}..{dir (d-40)}(p+s*dir d)..{dir (d+190)}cycle enddef;
for k = 1 upto 6:
beginfig(k)
  path a, b; pair q[]; numeric n; n := 60 + 20k;
  for i = 0 upto n: q[i] = (i, uniformdeviate 30) rotated (2i) + (5k, 0); endfor
  a := q0 for i = 1 upto n: ..q[i] endfor;
  draw a withpen pencircle scaled .4;
  draw q0 for i = 1 upto n: --q[i] endfor dashed evenly withcolor .6white;
  for i = 1 upto n: fill leaf(q[i], 7i, 6) withcolor (i/n)[red, green]; draw leaf(q[i], 7i, 6); endfor
  b := superellipse((40,0), (0,30), (-40,0), (0,-30), .8);
  for i = 1 upto 40: draw b shifted (i, 0) rotated 9i cutbefore (origin--(100,100)); dotlabel.rt("q" & decimal i, point (i/5) of b); endfor
  clip currentpicture to b scaled 3;
  boxit.one("one"); circleit.two("two words"); one.c = origin; two.w - one.e = (30, 10); drawboxed(one, two);
  drawarrow one.c{right}..{up}two.c cutbefore bpath.one cutafter bpath.two;
  numeric u[], t; u0 = 1; for i = 1 upto 80: u[i] = .5u[i-1] + sind(10i); endfor
  (t, whatever) = a intersectiontimes b;
  u100 + 2u101 = 5; u101 - u100 = 1; string s; s := ""; for i = 1 upto 50: s := s & char(65 + i mod 26); endfor
  draw s infont defaultfont scaled .8 shifted (0, -60);
  draw buildcycle(b, (-50,0)--(50,5)) withpen pensquare xscaled 2 rotated 20;
endfig;
endfor
beginfig(20)
  draw begingraph(200, 120); path p; for i = 0 upto 100: augment.p(i, i*i/10 + uniformdeviate 90); endfor gdraw p; endgraph;
endfig;
end
