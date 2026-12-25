#!/opt/homebrew/bin/bash
# builds texlive-release/bin/ref-fixed/aleph, the reference without its undefined behaviour, to run random documents against:
# new_dir gets an integer instead of an unsigned small_number,
# so that `new_dir(dir-64)` at line ends makes the node its authors meant and no table is read past its end
set -e
R=$(cd "$(dirname "$0")/../.." && pwd); W=$R/vendor/build-ref/texk/web2c; S=$R/vendor/texlive-20260301-source/texk
D=$R/build/aleph-fixed; mkdir -p $D; cd $D; O=$R/texlive-release/bin/ref-fixed; mkdir -p $O
cp $W/aleph0.c $W/alephini.c $W/alephd.h $W/alephcoerce.h .
sed -i '' -e 's/halfword znewdir (smallnumber s);/halfword znewdir (integer s);/' -e 's/znewdir((smallnumber) (s))/znewdir((integer) (s))/' alephcoerce.h
sed -i '' -e 's/znewdir ( smallnumber s )/znewdir ( integer s )/' aleph0.c
# an end of direction without a beginning must not put the width over whatever is at the start of the box,
# and the second one in a box must not free the node at 0
python3 - <<'P'
import re
s = open('aleph0.c').read()
a = """	  dvidirh = mem [dirptr + 3 ].hh .v.LH ;
	  dvidirptr = mem [dirptr + 2 ].hh .v.LH ;
	  {"""
assert s.count(a) == 1
s = s.replace(a, """	  dvidirh = dirptr ? mem [dirptr + 3 ].hh .v.LH : 0 ;
	  dvidirptr = dirptr ? mem [dirptr + 2 ].hh .v.LH : -1 ;
	  if ( dirptr ) {""")
a = """	    dviptr = dvidirptr ;
	    if ( ( dirsecondary [dvidirection ]== 0 ) || ( dirsecondary [
	    dvidirection ]== 1 ) ) 
"""
assert s.count(a) == 1
s = s.replace(a, a.replace('if (', 'if ( dvidirptr < 0 ) ; else if (', 1))
i = s.index('dirtmp = newdir ( dvidirection )')
a = 'mem [dirptr + 2 ].hh .v.LH = dviptr ;'
j = s.index(a, i)
assert j - i < 500
s = s[:j] + 'mem [dirptr + 2 ].hh .v.LH = -1 ;' + s[j + len(a):]
open('aleph0.c', 'w').write(s)
a = '''		{
		  dirtmp = dirptr ;'''
assert s.count(a) == 1
open('aleph0.c', 'w').write(s.replace(a, a.replace('{', 'if ( dirptr ) {', 1)))
s = open('alephini.c').read()
a = '''	    {
	      dirtmp = dirptr ;'''
assert s.count(a) == 1
s = s.replace(a, a.replace('{', 'if ( dirptr ) {', 1))
# strings below 65536, single characters, have no place in the table of strings: comparing them reads the words before it
a = 'strstartar = xmallocarray ( poolpointer , maxstrings - 65535L ) ;'
assert s.count(a) == 2
s = s.replace(a, 'strstartar = (poolpointer *) xcalloc ( maxstrings + 9 , sizeof ( poolpointer ) ) + 65536L ;')
a = 'libcfree ( strstartar ) ;'
assert s.count(a) == 1
open('alephini.c', 'w').write(s.replace(a, ';'))
# \\parfillskip with filll and \\lastlinefit wrote behind the end of this array, into final_par_glue
s = open('alephini.c').read()
a = 'fillwidth [mem [q ].hh.b0 - 1 ]= '
assert s.count(a) == 1
open('alephini.c', 'w').write(s.replace(a, 'if ( mem [q ].hh.b0 < 4 ) ' + a))
# nor may the end of a direction for which no place was left
s = open('aleph0.c').read()
a = 'mem [dirptr + 2 ].hh .v.LH = dviptr ;'
assert s.count(a) == 2
i = s.rindex(a)
s = s[:i] + a.replace('dviptr', '-1') + s[i + len(a):]
open('aleph0.c', 'w').write(s)
# a direction asked for as a number was used as the address of a glue specification
s = open('aleph0.c').read()
a = 'while ( curvallevel > level ) {'
assert s.count(a) == 2
i = s.rindex(a)
open('aleph0.c', 'w').write(s[:i] + 'if ( curvallevel > 3 && level < 3 && ( curval % 4 == 3 || curval >= 24 ) ) curval = 0 ;\n' + s[i:])
P
F="-DHAVE_CONFIG_H -I$D -I$W -I$S/web2c -I$W/w2c -I$S/web2c/alephdir -I$R/vendor/build-ref/texk -I$S -Wno-everything -O2 -g ${FIX_FLAGS}"
for f in aleph0 alephini; do /usr/bin/clang $F -c -o $f.o $f.c; done
rm -f aleph
/usr/bin/clang -O2 -g ${FIX_FLAGS} -o aleph $W/alephdir/aleph-aleph.o $W/alephdir/aleph-alephbis.o $W/alephdir/aleph-alephextra.o alephini.o aleph0.o $W/aleph-aleph-pool.o $W/lib/lib.a $R/vendor/build-ref/texk/kpathsea/.libs/libkpathsea.a
cp aleph $O/aleph.new; mv -f $O/aleph.new $O/aleph
for n in lamed inialeph viraleph; do ln -sf aleph $O/$n; done
