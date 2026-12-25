#!/opt/homebrew/bin/bash
# Builds texprof from TeX Live's source with four of its bugs fixed, for `tools/parity/texprof.py --ref texlive-release/bin/ref-fixed`:
# it can load today's LaTeX, writes specials, and has \ifpdfprimitive and \meaning\pdfprimitive right.
cd "$(dirname "$0")/../.."; R=$PWD; S=$R/vendor/texlive-20260301-source/texk; B=$R/vendor/build-ref/texk; T=$(mktemp -d)
python3 - "$B/web2c/texprof.c" "$T/texprof.c" <<'P'
import sys
s = open(sys.argv[1], encoding='latin-1').read()

def sub(old, new, start=''):
    global s
    i = s.index(start)
    assert old in s[i:], old
    s = s[:i] + s[i:].replace(old, new, 1)
sub('#define MAX_MACRO_STACK  40000', '#define MAX_MACRO_STACK 65535')
sub('primitive("ifpdfprimitive",if_test,if_primitive_code);', '')
sub('dump_int(eTeX_mode);', 'dump_int(eTeX_mode+2*pdf_on);')
sub('undump(0,1,eTeX_mode);', 'undump(0,3,eTeX_mode);pdf_on=eTeX_mode>>1;eTeX_mode&=1;')
sub('write_tokens(p)= def_ref;\n}\n}', '''write_tokens(p)= def_ref;
}
{int k,old=selector;synch_h;synch_v;selector=new_string;
show_token_list(link(write_tokens(p)),null,pool_size-pool_ptr);selector=old;str_room(1);
if(cur_length<256){dvi_out(xxx1);dvi_out(cur_length);}else{dvi_out(xxx4);dvi_four(cur_length);}
for(k=str_start[str_ptr];k<=pool_ptr-1;k++)dvi_out(so(str_pool[k]));pool_ptr=str_start[str_ptr];}
}''', 'static void special_out(pointer p)\n{')
open(sys.argv[2], 'w', encoding='latin-1').write(s)
P
cd "$B/web2c" || exit 1
clang -DHAVE_CONFIG_H -I. -I"$S/web2c" -I./w2c -I"$B" -I"$S" -I"$S/web2c/libmd5" -DINIT -DSTAT -DWEB2CVERSION='"2026"' -O2 -w -c -o "$T/texprof.o" "$T/texprof.c" &&
  /bin/sh ./libtool --silent --tag=CC --mode=link clang -O2 -o "$T/texprof" "$T/texprof.o" "$B/kpathsea/libkpathsea.la" libmd5.a &&
  mkdir -p "$R/texlive-release/bin/ref-fixed" && cp "$T/texprof" "$R/texlive-release/bin/ref-fixed/new" && mv -f "$R/texlive-release/bin/ref-fixed/new" "$R/texlive-release/bin/ref-fixed/texprof"
