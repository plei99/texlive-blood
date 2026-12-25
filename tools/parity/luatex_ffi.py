#!/usr/bin/env python3
"""The library ffi of LuaTeX (luaffi), or LuaJIT's own, against the release.

`python3 tools/parity/luatex_ffi.py [-k SUBSTRING] [-v] [--bin DIR] [-j N] [--random N] [--seed N] [--engine texluajit]`
A case is a list of pieces of Lua, each run under `pcall`, whose results are printed with addresses left out. `parse-`:
declarations, their errors and constants. `layout-`: sizes and places in structures. `convert-`: every kind of value for every
type. `arith-` and `compare-`: every operator between all kinds of values. `values-`: members, text, metatypes, `ffi.gc`.
`calls-`: functions of the C library. `callback-`: Lua functions that C calls. `random-`: made up structures, constants, types and
callbacks. With `--engine texluajit` also `random-calls-`: functions of all kinds of arguments and results, structures too, in a
library that is compiled for it; they write down what they got and call back.
The release ends itself where one of its assertions fails, and crashes elsewhere: such a piece is counted and left out, and the
others of its case are run one by one.
"""
import argparse, os, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import fonts, luatex

ROOT = luatex.ROOT
START = r'''
io.stdout:setvbuf"no"
local names={}
local function plain(s) return (s:gsub("0x%x+",function(a) return #a<6 and a or "ADDR" end)) end
function show(v)
  if type(v)=="table" then local k={} for n in pairs(v) do k[#k+1]=n end table.sort(k,function(a,b) return tostring(a)<tostring(b) end)
    for i,n in ipairs(k) do k[i]=tostring(n).."="..show(v[n]) end return "{"..table.concat(k," ").."}" end
  if type(v)=="string" then return (string.format("%q",v):gsub("\\\n","\\n")) end
  if type(v)=="number" then return math.type(v)..":"..tostring(v) end
  return type(v)..":"..tostring(v)
end
local env=setmetatable({},{__index=_G})
function piece(n,s)
  local f,m=load(s,"=piece","t",env) if not f then print(n,m) return end
  local r=table.pack(pcall(f)) for i=1,r.n do local ok,t=pcall(show,r[i]) r[i]=ok and t or "?"..tostring(t) end
  print(n,plain(table.concat(r," | ")))
end
'''

# LuaJIT has only one kind of numbers
START_JIT = START.replace('math.type(v)..":"..tostring(v)', 'string.format("%.17g",v)')

DECLARED = r'''ffi.cdef[[
struct S {int a; char b; double c;}; struct V {int n; char v[?];}; enum E {A,B=5,C,D=-3,F}; struct und; typedef struct {int x,y;} P; union U {int i; float f; char s[4];};
struct bf {int a:3; unsigned b:5; int :0; int c:7; long long d:40; bool e:1; unsigned char g:3; unsigned long long h:64;}; struct N {struct S s; P p[2]; struct S *q; int *r; const int k; const char *t; int (*fn)(int); enum E e; complex double z; union U u; bool w; float f; unsigned long long l; uintptr_t up; void *vp;};
struct In {int a; struct {int b; union {int c; float d;};}; int e;}; struct List {struct List *next; int v;};
typedef int (*Fn)(int); typedef unsigned char byte; struct W {int n; double v[?];}; struct WW {char c; struct W w;};
struct M1 {int a;}; struct M2 {int a; int b;}; struct M3 {double x, y;}; union M4 {int a;};
]]
'''

FUNCTIONS = r'''ffi.cdef[[
int abs(int); long labs(long); double sin(double); double pow(double,double); double ldexp(double,int); float sinf(float); float fmaf(float,float,float); size_t strlen(const char*); char *strchr(const char*,int); int strcmp(const char*,const char*); int strncmp(const char*,const char*,size_t);
int snprintf(char*,size_t,const char*,...); int atoi(const char*); double atof(const char*); long strtol(const char*,char**,int); unsigned long strtoul(const char*,char**,int); int isatty(int); int toupper(int); void *malloc(size_t); void free(void*); void *memset(void*,int,size_t); void *memcpy(void*,const void*,size_t);
bool isdigit(int); double fabs(double); double strtod(const char*,char**); unsigned char toascii(unsigned char); short ntohs(short); unsigned short htons(unsigned short); int open(const char*,int,...); int close(int); char *getenv(const char*); int setenv(const char*,const char*,int); double cabs(complex double); complex double cexp(complex double); float cabsf(complex float); complex float conjf(complex float); complex double conj(complex double);
void qsort(void*,size_t,size_t,int(*)(const void*,const void*)); int strcoll(const char*,const char*); void *bsearch(const void*,const void*,size_t,size_t,int(*)(const void*,const void*)); time_t2 nosuchtype(int);
]]'''.replace(' time_t2 nosuchtype(int);', '') + r'''
ffi.cdef[[int fprintf(void*,const char*,...); int fputs(const char*,void*); int printf(const char*,...); int puts(const char*); int dlclose(void*); div_t2 *nothing(int); ]]'''.replace(' div_t2 *nothing(int);', '') + r'''
ffi.cdef[[struct lconv {char *decimal_point; char *thousands_sep;}; struct lconv *localeconv(void); extern char **environ; extern int optind; extern int opterr; extern const char *suboptarg; extern char *optarg; int renamed(int) __asm__("abs"); int nothere(int); int signgam; extern double nodouble; struct S bys(int); void byarg(struct S); int intvar __asm__("optind"); extern const int constvar __asm__("opterr"); int arrvar[3] __asm__("optind"); struct M1 recvar __asm__("optind"); unsigned int uvar __asm__("optind"); char cvar __asm__("optind"); short shvar __asm__("optind"); long long lvar __asm__("optind"); bool bvar __asm__("optind"); void *(*fnvar)(int) __asm__("optarg");]]
buf=ffi.new('char[200]')
'''

# Kinds of values, and types to turn them into.
VALUES = ['nil', 'true', 'false', '0', '1', '-1', '3', '255', '256', '70000', '-129', '2.5', '-2.5', '1e10', '1e30', '-1e30', '0/0', '1/0', '2^53', '2^63', 'math.mininteger', '"abc"', '""', '"65"', '"B"', '"D"', '{}', '{1}', '{1,2}', '{1,2,3,4,5}', '{0}', '{0,5}',
          '{a=1}', '{b=2}', '{a=1,c=2.5}', '{nil,2}', '{"x"}', '{2.5,"y"}', '{{1,2},{3,4}}', '{{1}}', '{true}', '{{}}', 'print', 'function() end', 'io.stdout', 'coroutine.create(print)', 'ffi',
          'ffi.new("int",5)', 'ffi.new("int8_t",-5)', 'ffi.new("uint8_t",200)', 'ffi.new("uint16_t",65535)', 'ffi.new("uint32_t",4000000000)', 'ffi.new("int64_t",-7)', 'ffi.new("uint64_t",7)', 'ffi.cast("uint64_t",-1)', 'ffi.new("float",1.5)', 'ffi.new("double",-3.25)', 'ffi.new("bool",true)',
          'ffi.new("complex",{1,2})', 'ffi.new("complex float",{3,4})', 'ffi.new("uintptr_t",9)', 'ffi.new("enum E",5)', 'ffi.new("int[3]",{7,8,9})', 'ffi.new("char[4]","xyz")', 'ffi.new("double[2]",{1.5,2.5})', 'ffi.new("struct S",{1,2,3})', 'ffi.new("union U",{i=1078530011})', 'ffi.new("P",{4,5})',
          'ffi.new("int*")', 'ffi.new("void*")', 'ffi.new("char*")', 'ffi.new("struct S*")', 'ffi.new("const char*","held in the memory of Lua")', 'ffi.NULL', 'ffi.new("Fn")', 'ffi.typeof("int")', 'ffi.C', 'ffi.new("struct List")', 'ffi.new("int64_t[2]",{1,2})', 'ffi.new("struct V",3)']
TYPES = ['int', 'int8_t', 'uint8_t', 'int16_t', 'uint16_t', 'uint32_t', 'int64_t', 'uint64_t', 'float', 'double', 'bool', 'complex', 'complex float', 'uintptr_t', 'enum E', 'int[3]', 'char[4]', 'char[1]', 'uint8_t[2]', 'double[2]', 'struct S', 'union U', 'P', 'struct N', 'struct M1', 'struct M2', 'struct M3', 'union M4', 'struct In',
         'void*', 'int*', 'char*', 'const char*', 'const void*', 'struct S*', 'const struct S*', 'P*', 'int**', 'Fn', 'int(*)(int,int)', 'struct bf', 'P[2]', 'int[2][2]', 'enum E*', 'const int', 'const int*', 'long double', 'void', 'struct und', 'struct und*', 'char[?]', 'struct V', 'struct List', 'const char*[2]', 'int&', 'enum E[2]']

FAR = r'struct|union|P|Fn|\(\*\)'
HUGE = ['1e10', '1e30', '1/0', '2^53', '2^63']
OWN = ['io.stdout', 'ffi.typeof("int")', 'ffi.C']

SEE = r'''function see(v,t) if type(v)~="cdata" then return show(v) end
  local s={tostring(v):gsub("0x%x+",function(a) return #a<6 and a or "ADDR" end),nil} s={s[1]}
  for _,k in ipairs{"a","b","c","x","y","i","f","d","e","n","v","re","im"} do local ok,r=pcall(function() return v[k] end) if ok then s[#s+1]=k.."="..tostring(r) end end
  local m=tonumber(s[1]:match"%[(%d+)%]>") or s[1]:find"^cdata<int %*" and 3 if m then for k=0,m-1 do local ok,r=pcall(function() return v[k] end) if ok then s[#s+1]=k.."="..tostring(r) end end end
  local ok,n=pcall(ffi.sizeof,v) s[#s+1]=ok and tostring(n) or "" return (table.concat(s,","):gsub("0x%x+",function(a) return #a<6 and a or "ADDR" end)) end
'''

PARSE = {
    'types': ["return tostring(ffi.typeof('%s')),pcall(ffi.sizeof,'%s'),pcall(ffi.alignof,'%s')" % (t, t, t) for t in [
        'int', 'unsigned', 'unsigned int', 'signed', 'signed char', 'unsigned char', 'char', 'short', 'short int', 'unsigned short int', 'long', 'long int', 'long long', 'long long int', 'unsigned long long', 'long unsigned int', 'int unsigned long', 'signed unsigned char', 'float', 'double', 'long double', 'complex', '_Complex',
        'complex float', 'float complex', 'double _Complex', 'complex long double', 'long double complex', 'bool', '_Bool', 'void', 'int8_t', 'uint8_t', 'int16_t', 'uint16_t', 'int32_t', 'uint32_t', 'int64_t', 'uint64_t', 'size_t', 'ssize_t', 'intptr_t', 'uintptr_t', 'ptrdiff_t', 'wchar_t', 'va_list', '__builtin_va_list', '__gnuc_va_list',
        '__int8', 'unsigned __int16', '__int32', 'unsigned __int64', 'register int', 'register', 'const int', 'int const', 'const int const', 'volatile int', 'const int*', 'int* const', 'const int* const', 'int const * const *', 'int**', 'int***', 'int****', 'int*****', 'int[3]', 'int[3][4]', 'int*[3]', 'int(*)[3]', 'int[]', 'int[?]', 'int*[?]', 'int[0]', 'int[-1]', 'int[2+3]', 'int[3][3][3][3]', 'int[?][2]', 'int[2][?]', 'char *restrict', 'int[restrict]',
        'int&', 'int*&', 'void*', 'void[3]', 'void(*)(void)', 'int(*)(int)', 'int(*)(int,char)', 'int(int)', 'int(*)()', 'int(*)(...)', 'int(*)(int,...)', 'int(*)(int a,int b[3])', 'int(*(*)(int))(char)', 'void (*signal(int sig, void (*func)(int)))(int)', 'void(*[3])(int)', 'int(**)(int)', 'int(*const)(int)', 'int (*)(void,int)', 'int (*)(int,void)', 'int(__stdcall*)(int)', 'int __stdcall f(int)', 'int (__attribute__((fastcall)) *)(int)', 'const char*(*)(const void*,size_t)', 'int(*)(int(*)(int))', 'int (*(*(*)(char))(short))(long)',
        'struct S', 'struct S*', 'struct nosuch', 'struct nosuch*', 'struct', 'struct {int a;}', 'struct {int a;char b;}', 'struct foo1 {int a;}', 'struct {}', 'union {int a; char b[9];}', 'enum {X1,X2}', 'enum E', 'enum E*', 'union S', 'struct E', 'enum nosuch', 'P', 'P*', 'Fn', 'Fn*', 'Fn[2]', 'byte', 'unsigned byte', 'nosuch', 'int nosuch', 'int x', 'int x y', '', ' ', '*', '3', '(int)', 'int,int', 'int;', 'int)', 'int(', 'int[', 'int[3', 'int[a]', 'int[A]', 'int[B]', 'int["a"]', 'int:3', 'int:33', 'int*:3', 'double:3', 'bool:1', 'bool:2',
        'int __attribute__((aligned(16)))', 'int __attribute__((aligned))', '__attribute__((aligned(8))) int', '__attribute__((packed)) int', 'int __attribute__((aligned(3)))', 'int __attribute__((aligned(x)))', 'int __attribute__((mode(QI)))', 'int __attribute__((mode(HI)))', 'int __attribute__((mode(DI)))', 'float __attribute__((mode(DF)))', 'double __attribute__((mode(SF)))', 'int __attribute__((mode(foo)))', 'float __attribute__((mode(QI)))', 'int __attribute__((mode(__word__)))', 'int __attribute__((mode(3)))', 'int __attribute__((unknown(1,(2))))', 'int __attribute__', 'int __attribute__((', '__declspec(align(4)) char',
        'extern int', '__extension__ int', 'static int', 'inline int', '__inline__ int', 'int /* c */ *', 'int // c\n*', 'int /* c', 'int // c', 'int @', 'int $x', "int '", 'int\\', 'const', 'volatile', 'char const *const', 'unsigned S', 'long nosuch', 'typedef int']],
    'errors': ["return ffi.cdef[==[%s]==]" % t for t in [
        'int', 'int x', 'int x,y', 'int x,*y;', 'int x z;', ';', ';;', 'int f(', 'int f(int', 'int f(int,', 'int f(int,)', 'int f(,)', 'int f(3)', 'int f(int 3)', 'int f(int...)', 'int f(...,int)', 'int f(void', 'int f(void,int)', 'int f(int,void)', 'int f(int) g;', 'int (f;', 'int (*f;', 'int (*f)x;', 'typedef', 'typedef int', 'typedef int;', 'typedef int T1', 'typedef int T1 T2;', 'typedef int T3,*T4;', 'typedef int T5[?];', 'typedef nosuch T6;', 'typedef int T7(int);', 'typedef struct {int a;} T8, *T9;',
        'struct', 'struct {', 'struct {int', 'struct {int a', 'struct {int a;', 'struct {int a}', 'struct {int a;}', 'struct {int a,;};', 'struct {int a b;};', 'struct {;};', 'struct {void a;};', 'struct {void *a;};', 'struct {struct und a;};', 'struct {struct und *a;};', 'struct {int a[];};', 'struct {int a[?]; int b;} x;', 'struct {int:3;};', 'struct {int a:0;};', 'struct {int a:33;};', 'struct {int a:-1;};', 'struct {float a:3;};', 'struct {3};', 'struct S {int a;};', 'union S {int a;};', 'enum S {Q};', 'struct S;', 'struct new1 {int a;}; struct new1 {int b;};', 'union {int a[?];};', 'union {struct V v;};',
        'enum', 'enum {', 'enum {Q1', 'enum {Q1,', 'enum {Q1 Q2};', 'enum {Q1=};', 'enum {Q1=2,Q2,};', 'enum {};', 'enum {3};', 'enum {Q1=nosuch};', 'enum E;', 'enum E {Z};', 'enum {Q1=1+};', 'enum {Q=1;};', 'enum {Q=(1};', 'enum {Q=(1)};',
        '#pragma pack(1)', '#pragma pack(3)', '#pragma pack(push)', '#pragma pack(pop)', '#pragma pack(push)\n#pragma pack(1)\nstruct Pk {char a; int b;};\n#pragma pack(pop)', '#pragma once', '#define X', '#', '#pragma', '#pragma pack', '#pragma pack(', '#pragma pack(foo)', '#pragma pack(push', '#pragma pack(1',
        'nosuch x;', '\n\nnosuch x;', '/* a\nb */\nnosuch x;', '// a\nnosuch x;', '// a', '/* a', 'int x{};', 'int f(int a) {return a;}', 'int f(int a) {{return a;}', 'inline int f(int a) {return "}";} int g(int);', 'static const int K1=5;', 'static const int K2=5', 'static const int K3=1+2*3;', 'static const double K4=5;', 'static const long K5=5;', 'static const char K6=300;', 'static const unsigned K7=-1;', 'static const int K8;', 'static const int =3;',
        'extern int a1;', 'extern "C" int a2;', '"x"', '3;', '=', '+', '...', '@', '`', '\\', 'int a3 __asm__("b");', 'int a4 __asm__("b" "c");', 'int a5 __asm__(b);', 'int a6 __asm__("b";', 'int a7 __asm__;', 'int a8 __asm__("\\x41\\n\\65\\e");', 'int a9 __asm__("\\q");', 'int a10 __asm__("\\x4");', "int a11 __asm__('x');", 'int __asm__("x") a12;', 'int a13 __attribute__((packed)) __asm__("x");', 'int ****a14;', 'int ***a15[2];', 'int (*****a16)(int);', 'int (*a17[2][2])(int);', 'int (*a18)(int),a19;', 'void (*a20(int))(int);', 'char c \r\n;', 'char c \v;', 'char c \f;', '\u00e9 x;',
        'struct {int a;} __attribute__((packed)) pk1;', 'struct __attribute__((packed)) pk2 {char a; int b;};', 'struct pk3 {char a; int b;} __attribute__((packed));', 'typedef struct pk4 {char a; int b;} __attribute__((aligned(16))) pk4;', 'int f(int) __attribute__((noreturn));', '__attribute__((noreturn)) void f(int);', 'int f(int a[3], char b[]);', 'int f(const char *restrict s, ...);', 'int f(int (*)(int), int);', 'int f(int g(int));', 'unsigned f(register int x);', 'int f() ;', 'int f(void) ;', 'int const f(int);', 'long long int f(long long int);', 'struct {int a;} f(int);', 'enum {Z9} f(int);',
    ]],
    'after': ["ffi.cdef'%s' return %s" % t for t in [
        ('typedef int T7(int);', "ffi.typeof('T7'),ffi.typeof('T7*'),pcall(ffi.sizeof,'T7')"), ('typedef int (*T8)(int),T9;', "ffi.typeof('T8'),ffi.typeof('T9')"), ('typedef struct {int a;} T1,*T2; typedef T2 T3[4];', "ffi.typeof('T1'),ffi.typeof('T2'),ffi.typeof('T3'),ffi.sizeof'T3'"),
        ('enum {a1,b1=10,c1,d1=-1,e1,f1=0x7fffffff,g1};', 'ffi.C.a1,ffi.C.b1,ffi.C.c1,ffi.C.d1,ffi.C.e1,ffi.C.f1,ffi.C.g1'), ('enum G1 {ga,gb};', "ffi.new('enum G1','gb'),ffi.new('enum G1',7),ffi.typeof'enum G1'"), ('static const int K1=5; static const unsigned K2=-1; static const char K3=300; static const short K4=70000;', 'ffi.C.K1,ffi.C.K2,ffi.C.K3,ffi.C.K4'),
        ('struct late *p; struct late {int a,b;};', "ffi.sizeof'struct late',ffi.new('struct late*')"), ('typedef struct late2 L2; typedef L2 *L3; struct late2 {int a; double b;};', "ffi.sizeof'L2',ffi.new('L2',{1,2}).b,ffi.typeof'L3',ffi.alignof'L2'"), ('struct ring {struct ring *n; int v;};', "ffi.new('struct ring',{nil,4}).v"),
        ('struct o {struct {int a;} b; struct in {int c;} d; union {int e; char f;} g[2];};', "ffi.typeof'struct in',ffi.new'struct o'.b,ffi.new'struct o'.g[1]"), ('#pragma pack(1)\\nstruct q1 {char a; int b;};', "ffi.sizeof'struct q1',ffi.sizeof'struct {char a; int b;}'"), ('#pragma pack(push)\\n#pragma pack(2)\\nstruct q2 {char a; int b;};\\n#pragma pack(pop)\\nstruct q3 {char a; int b;};', "ffi.sizeof'struct q2',ffi.sizeof'struct q3'"),
        ('int f1(int) {return 1;} int f2(int);', "pcall(function() return ffi.C.f1 end)"), ('struct {int a;} anon1; struct {int a;} anon2;', "ffi.typeof'struct {int a;}',ffi.debug().next_unnamed"), ('typedef int A2; typedef char A2;', "ffi.typeof'A2'"), ('typedef int B2; struct B2 {int a;};', 'nil'), ('int S;', "ffi.typeof'S'")]],
}

CONSTANTS = ['0', '1', '-1', '010', '0x10', '0X1f', '08', '0x', '0xg', '1u', '1UL', '1ull', '99999999999999999999', '0xffffffff', '4294967296', '2147483648', "'a'", "'\\n'", "'\\x41'", "'\\101'", "'\\0'", "'ab'", "'\\''", "'\\\\'", '"a"', "''", "'\\e'", "'\\q'", '1+2*3', '(1+2)*3', '7/2', '-7/2', '7%3', '-7%3', '1/0', '1%0', '1<<4', '1<<32', '1<<-1', '-8>>1', '1<<2+1',
             '3&1|4^2', '5==5', '5!=5', '3<4', '4<=4', '3>4', '3>=4', '1<2<3', '1&&2', '0&&2', '1&&0', '0||0', '1||2', '0||3', '1||2+3', '0&&2+3', '!3', '!!3', '~0', '~5', '+3', '-+3', '- -3', '1?2:3', '0?2:3', '1?2:0?3:4', '0?2:0?3:4', '1?2', '1?2:', '1?:3', 'B', 'B+1', 'nosuch', 'A?1:2', '(int)3', '(char)300', '(int)(3)', '(int*)3', '(nosuch)3', '(B)', '(B)+1', '((3))', '(int)-1', '-(int)1', '(struct S)3',
             'sizeof(int)', 'sizeof(struct S)', 'sizeof(int[4])', 'sizeof int', 'sizeof(nosuch)', 'sizeof(3)', 'sizeof(void)', 'alignof(double)', '__alignof__(char)', '__alignof(struct S)', 'sizeof(int)*2', 'sizeof(int', 'alignof(struct und)', '1 2', '1,', '1;', '1)', ')', '(', '+', '1+', '*3', '3*', '1.5', '1e3', '0x1p3', 'true', 'NULL', 'i', '...', '1 // c\n+2', '1 /* c */ + 2', 'sizeof(struct V)', 'sizeof(char[?])', '1==1==1', '2*3%4', '10-3-2', '100/10/2', '1|2&&0', '1<<3>>1', '-1>>63', '-1<0', '0xffffffffffffffff', '0x7fffffffffffffff+1']

LAYOUTS = ['char a; int b;', 'char a; short b; char c; long long d;', 'int a:3; int b:5;', 'int a:30; int b:5;', 'char a:3; int b:5;', 'char a:3; int b:28;', 'int a:3; char b;', 'char b; int a:3;', 'int a:3; int :0; int b:3;', 'int a:3; char :0; int b:3;', 'char a; int :0; char b;', 'char a; int :5; char b;', 'int :5;', 'int :0;', 'long long a:40; int b:20;', 'long long a:40; int b:30;', 'long long a:1; char b:8;', 'unsigned a:1,b:1,c:30;', 'bool a:1; bool b:1; char c;', 'bool a; int b:2;', 'short a:9; short b:9;', 'char a:8; char b:8; int c:16;',
           'int a[3]; char b;', 'char a[3]; int b;', 'char *a; char b;', 'struct S a; char b;', 'char a; struct S b;', 'complex a; char b;', 'complex float a; char b;', 'char a; complex float b;', 'long double a; char b;', 'char a; long double b;', 'enum E a; char b;', 'union U a; char b;', 'char a; struct {char b; int c;}; char d;', 'struct {char b; int c;} x; struct {short a; char b2;};', 'union {int a; char b;}; union {char c; double d;};', 'char a; char v[?];', 'char a; double v[?];', 'int n; char *v[?];', 'char a; struct V v;', 'char a; struct W v;',
           'int a __attribute__((packed)); int b;', 'char a; int b __attribute__((packed));', 'char a; __attribute__((packed)) int b;', 'char a; int b __attribute__((aligned(8)));', 'char a; __attribute__((aligned(16))) char b;', 'char a; int b __attribute__((aligned(2)));', 'char a; __declspec(align(8)) char b,c;', 'char a; int b __attribute__((mode(DI)));', 'char a; char *b __attribute__((packed));', 'char a; char b __attribute__((aligned));', 'char a; __attribute__((packed)) int b:20; int c;', '__attribute__((packed)) int a:20; __attribute__((packed)) int b:20;', 'int a:3,b,c:4;', 'char a,*b,c[3];', 'int(*a)(int); char b;', 'char a[0]; int b;', 'char b; int a[0];']
STRUCTS = ['struct {%s}', 'union {%s}', 'struct {%s} __attribute__((packed))', '__attribute__((packed)) struct {%s}', 'struct {char zz; struct {%s} yy; char ww;}', 'struct {struct {%s} yy[2]; char ww;}', '__attribute__((aligned(16))) struct {%s}']
MEMBERS = ['a', 'b', 'c', 'd', 'v', 'b2', 'x', 'yy', 'ww']


def layout(body, form):
    t = form % body
    ask = ','.join("off(t,'%s')" % m for m in MEMBERS)
    return "local t=ffi.typeof[[%s]] return ffi.alignof(t),pcall(ffi.sizeof,t),pcall(ffi.sizeof,t,3),%s" % (t, ask)


OFF = "function off(t,m) local r={pcall(ffi.offsetof,t,m)} if not r[1] then return '-' end local k,a=pcall(ffi.alignof,t,m) return r[2]..'/'..tostring(r[3])..'/'..tostring(r[4])..'/'..tostring(a) end\n"

OPERANDS = ['3', '-3', '0', '2.5', '"4"', '"x"', 'nil', 'true', '{}', 'ffi.new("int",7)', 'ffi.new("int",-7)', 'ffi.new("int8_t",100)', 'ffi.new("uint8_t",200)', 'ffi.new("uint16_t",9)', 'ffi.new("uint32_t",5)', 'ffi.new("int64_t",-9)', 'ffi.i64(5)', 'ffi.u64(5)', 'ffi.cast("uint64_t",-1)', 'ffi.new("float",1.5)', 'ffi.new("double",2.5)', 'ffi.new("bool",true)',
            'ffi.new("complex",{1,2})', 'ffi.new("complex",{3,0})', 'ffi.new("complex float",{0,-1})', 'ffi.new("uintptr_t",8)', 'ffi.new("enum E",5)', 'ffi.cast("int*",16)', 'ffi.cast("char*",8)', 'ffi.cast("struct S*",64)', 'ffi.cast("double*",0)', 'ffi.cast("void*",16)', 'ffi.cast("int**",32)', 'ffi.NULL', 'ffi.new("Fn")', 'ffi.new("struct M1")', 'ffi.new("int*[2]")[0]', 'ffi.C.i']
OPERATORS = ['+', '-', '*', '/', '%', '^', '..']
COMPARISONS = ['==', '~=', '<', '<=', '>', '>=']

META = r'''log={} local function l(n) return function(...) local t=table.pack(...) for i=1,t.n do t[i]=type(t[i]) end log[#log+1]=n.."("..table.concat(t,",")..")" return n,2,3 end end
local m={} for _,n in ipairs{"add","sub","mul","div","mod","pow","unm","eq","lt","le","concat","len","pairs","ipairs","call","tostring","index","newindex","new","gc"} do m["__"..n]=l(n) end
ffi.metatype("struct M1",m) ffi.metatype("struct M2",{__index={sum=function(s) return s.a+s.b end,k=5},__newindex=setmetatable({},{__newindex=function(t,k,v) log[#log+1]="set "..tostring(k).."="..tostring(v) rawset(t,k,v) end}),__new=function(t,...) log[#log+1]="new "..select("#",...) return ffi.new(t,...) end,__tostring=function(s) return "M2("..s.a..","..s.b..")" end,__len=function() return 2 end})
ffi.metatype("struct M3",{__index=function(s,k) if k=="len" then return math.sqrt(s.x^2+s.y^2) end end,__add=function(a,b) return ffi.new("struct M3",a.x+b.x,a.y+b.y) end,__eq=function(a,b) return a.x==b.x end,__lt=function(a,b) return a.x<b.x end,__unm=function(a) return ffi.new("struct M3",-a.x,-a.y) end,__call=function(s,...) return s.x,... end,__pairs=function(s) return next,{a=1} end})
function logged(...) local s=table.concat(log,";") log={} return s,... end
m1=ffi.new("struct M1",4) m2=ffi.new("struct M2",4,5) m3=ffi.new("struct M3",3,4) log={}
'''
META_PIECES = ['m1+1', '1+m1', 'm1-m1', 'm1*2', 'm1/m2', 'm1%2', 'm1^2', '-m1', 'm1==m1', 'm1==m2', 'm1~=m1', 'm1<m1', 'm1<=m2', 'm1>1', 'm1.."x"', '"x"..m1', 'm1..m2', '#m1', 'm1(1,2)', 'tostring(m1)', 'm1.a', 'm1.zz', 'm1[1]', 'pcall(function() m1.zz=1 end)', 'pairs(m1)', 'ipairs(m1)', 'ffi.typeof"struct M1"(1)', 'ffi.typeof"struct M1".zz', 'ffi.typeof"struct M1".a',
               'm2:sum()', 'm2.k', 'm2.zz', 'm2.a', 'pcall(function() m2.zz=1 end)', 'pcall(function() m2.a=9 return m2.a end)', '#m2', 'tostring(m2)', 'm2+m2', 'm2==m2', 'm2==ffi.new("struct M2")', 'ffi.typeof"struct M2"(1,2)', 'ffi.typeof"struct M2"()', 'ffi.typeof"struct M2".k', 'ffi.typeof"struct M2".zz', 'ffi.new("struct M2[2]")[1]:sum()', 'ffi.new("struct M2*",m2):sum()', 'ffi.new("struct M2*",m2).k', 'm2(1)', 'm2..""', 'pairs(m2)', 'm2<m2',
               'm3.len', 'm3.x', 'm3.zz', '(m3+m3).x', 'm3==ffi.new("struct M3",3,9)', 'm3<m3', 'm3<=m3', '(-m3).y', 'm3(7,8)', '(function() for k,v in pairs(m3) do return k,v end end)()', 'pcall(ffi.metatype,"struct M3",{})', 'pcall(ffi.metatype,"int",{})', 'pcall(ffi.metatype,"struct S",3)', 'pcall(ffi.metatype,"struct S",nil)', 'pcall(ffi.metatype)', 'pcall(ffi.metatype,"union M4",{__index={z=1}})', 'ffi.new("union M4").z', 'ffi.metatype("complex",{__index={z=1}})', 'pcall(function() return ffi.new("complex").z end)', 'ffi.new("struct M1",m1)', 'ffi.new("struct M1[2]")[0]==m1']

VALUE_PIECES = [
    "local s=ffi.new('struct S',1,2,3) return s.a,s.b,s.c", "local s=ffi.new('struct S',1,2,3) return s.d", "local s=ffi.new('struct S') return s[0]", "local s=ffi.new('struct S') return s[1]", "local s=ffi.new('struct S') s.a='x'", "local s=ffi.new('struct S') s.a=2.5 s.b=300 s.c=1/3 return s.a,s.b,s.c", "local s=ffi.new('struct S') s.zz=1", "local s=ffi.new('struct S') s[1]=1", "local s=ffi.new('struct S') return s[nil],1", "local s=ffi.new('struct S') return s[true]", "local s=ffi.new('struct S') return s[{}]", "local s=ffi.new('struct S') return s[1.5]",
    "local n=ffi.new('struct N') n.s.a=5 return n.s.a,n.s,n.p[1].x,n.q,n.r,n.k,n.t,n.fn,n.e,n.z,n.u,n.w,n.f,n.l,n.up,n.vp", "local n=ffi.new('struct N') n.s={4,5,6} return n.s.a,n.s.b,n.s.c", "local n=ffi.new('struct N') n.k=5", "local n=ffi.new('struct N',{k=5}) return n.k", "local n=ffi.new('struct N') n.t='abc' return ffi.string(n.t),n.t[0],n.t[3]", "local n=ffi.new('struct N') n.t='abc' n.t[0]=65", "local n=ffi.new('struct N') n.q=n.s n.q.a=8 return n.s.a,n.q==n.q,n.q", "local n=ffi.new('struct N') n.q={1}", "local n=ffi.new('struct N') n.r=ffi.new('int[2]',{4,5}) return n.r[1]", "local n=ffi.new('struct N') n.r=ffi.new('char[2]')", "local n=ffi.new('struct N') n.e='B' return n.e", "local n=ffi.new('struct N') n.e='Z'", "local n=ffi.new('struct N') n.z={1,2} return n.z,n.z.re", "local n=ffi.new('struct N') n.w=5 return n.w", "local n=ffi.new('struct N') n.l=-1 return n.l", "local n=ffi.new('struct N') n.p={{1,2},{3,4}} return n.p[0].y,n.p[1].x", "local n=ffi.new('struct N') n.p[1]={7,8} return n.p[1].x,n.p[1].y", "local n=ffi.new('struct N') n.u.f=1 return n.u.i,n.u.s[3]", "local n=ffi.new('struct N') n.fn=print", "local n=ffi.new('struct N') n.vp='x' return n.vp", "local n=ffi.new('struct N') n.vp=16 return n.vp", "local n=ffi.new('struct N') n.up=16 return n.up",
    "local b=ffi.new('struct bf') b.a=3 b.b=31 b.c=-1 b.d=12345678901 b.e=true b.g=7 b.h=5 return b.a,b.b,b.c,b.d,b.e,b.g,b.h", "local b=ffi.new('struct bf') b.a=9 b.b=33 return b.a,b.b", "local b=ffi.new('struct bf') b.h=-1 return b.h", "local b=ffi.new('struct bf',{1,2,3,4}) return b.a,b.b,b.c,b.d", "local b=ffi.new('struct bf') b.a='x'", "local b=ffi.new('struct {enum E a:3;}') return b.a", "local b=ffi.new('struct {short a:3; short b:9;}') b.a=5 b.b=500 return b.a,b.b", "return ffi.new('struct bf',{e=1}).e",
    "local s=ffi.new('struct In',{a=1,b=2,c=3,e=4}) return s.a,s.b,s.c,s.d,s.e", "local s=ffi.new('struct In',{1,2,3}) return s.a,s.b,s.c,s.d,s.e", "local s=ffi.new('struct In',7) return s.a,s.b,s.c,s.d,s.e", "local s=ffi.new('struct In',{0}) return s.a,s.b,s.e", "local s=ffi.new('struct M2',7) return s.a,s.b", "local s=ffi.new('P',1,2) return s.x,s.y", "local s=ffi.new('P',1,2,3)", "local s=ffi.new('union U',1,2)", "local s=ffi.new('union U',5) return s.i", "local s=ffi.new('struct {int a,b,c,d;}',6) return s.a,s.b,s.c,s.d", "local s=ffi.new('struct {struct {int a,b,c;} x;}',{x={1,'q'}})", "local s=ffi.new('struct {struct {int a,b,c;} x[2];}',{x={{1,2},{3,'q'}}})", "ffi.new('int[2][2]',{{1,2},{3,'x'}})", "ffi.new('int[2][2]',{{1},{3,'x'}})", "ffi.new('P[2]',{{1,'x'}})", "ffi.new('P[2]',{{1,{}}})", "ffi.new('struct {int *p;}',{p=ffi.new('char*')})", "ffi.new('struct {enum E e;}',{e='q'})", "ffi.new('struct {int a;}',{a=ffi.new('double*')})", "ffi.new('struct {int a;}',{ffi.new('double*')})", "ffi.new('struct {int a;}',{a=ffi.new('struct S')})", "ffi.new('struct {int a;}',{a=ffi.new('enum E')})", "ffi.new('int[2]',{ffi.new('enum E')})", "ffi.new('int[2]',{ffi.new('enum E'),2})", "ffi.new('enum E[2]',{'q'})", "ffi.new('struct {complex z;}',{z={1,'x'}})", "ffi.new('complex',{1,'x'})", "ffi.new('complex','x')", "ffi.new('complex',1,'x')", "ffi.new('struct {int a; int b;}',{{},1})", "ffi.new('struct {int a,b,c;}',ffi.new('int[2]'))", "ffi.new('int',1,2)", "ffi.new('int*',1,2)", "ffi.new('int[2]',1,2,3)", "ffi.new('int[2]',1,'x')", "return ffi.new('int[2]',1,2)[1]", "return ffi.new('int[3]',5)[2]", "ffi.new('double','x')", "ffi.new('int','x')", "ffi.new('Fn',ffi.new('int*'))",
    "return ffi.new('char[?]',5),ffi.sizeof(ffi.new('char[?]',5)),ffi.sizeof('char[?]',7)", "return ffi.new('char[?]')", "return ffi.new('char[?]','x')", "return ffi.new('char[?]','5')", "return ffi.new('char[?]',3,'abcdef')[2]", "return ffi.new('int[?]',3,{1,2})[1]", "return ffi.new('int[?]',3,{1})[2]", "return ffi.new('int[?]',3,1,2,3)[2]", "return ffi.new('int[?]',3,9)[2]", "local v=ffi.new('struct V',4) v.v='abc' v.n=3 return ffi.string(v.v),v.n,ffi.sizeof(v),v.v,v", "local v=ffi.new('struct V',4,{1,'xyz'}) return ffi.string(v.v),v.n", "local v=ffi.new('struct V',4,1,'xyz') return ffi.string(v.v),v.n", "local v=ffi.new('struct V') return v", "return ffi.sizeof('struct V')", "return ffi.sizeof('struct V',4)", "return ffi.sizeof('struct W',4),ffi.sizeof('struct WW',4)", "local w=ffi.new('struct WW',2) w.w.v[1]=2.5 return w.w.v[1],w.w.v,w.w", "return ffi.cast('struct V*',0),ffi.cast('char[?]',0)", "return ffi.cast('struct V',0)",
    "local a=ffi.new('int[3]',{1,2,3}) return a[0],a[1],a[2],a+1,(a+1)[0],a[ffi.new('int',2)]", "local a=ffi.new('int[3]',{1,2,3}) return a[-1]", "local a=ffi.new('int[3]',{1,2,3}) return a['1']", "local a=ffi.new('int[3]',{1,2,3}) return a.x", "local a=ffi.new('int[3]',{1,2,3}) return #a", "local a=ffi.new('int[3]',{1,2,3}) return a[ffi.new('double',2)]", "local a=ffi.new('int[2][3]') a[1][2]=5 return a[1][2],a[1],a[0]+1", "local a=ffi.new('int[3]') a[0]='x'", "local a=ffi.new('const int[3]') a[0]=1", "local a=ffi.new('int[3]') local p=ffi.new('int*',a) p[1]=5 return a[1],p==a,p+1==a,p<p+1,p<=p,p>p", "local a=ffi.new('int[3]') local p=ffi.cast('const int*',a) p[1]=5", "local p=ffi.new('void*',ffi.new('int[1]')) return p[0]", "local a=ffi.new('struct S[2]') a[1].a=4 a[0]=a[1] return a[0].a,a[1],a[0]", "local p=ffi.new('struct S*',ffi.new('struct S',3)) return p.a,p[0].a,p[0]", "local p=ffi.new('struct S*[1]') return p[0],p[0]==nil,p[0]==ffi.NULL", "local a=ffi.new('bool[2]',{true}) return a[0],a[1]", "local a=ffi.new('float[2]',{1.1}) return a[0],a[1]", "local a=ffi.new('uint32_t[2]',{-1}) return a[0],a[1]", "local a=ffi.new('uint32_t[2]') a[0]=4000000000 return a[0]", "local a=ffi.new('int64_t[2]',{5,6}) return a[0],a[1]+1", "local a=ffi.new('complex[2]',{{1,2},{3}}) return a[0],a[1]", "local a=ffi.new('uintptr_t[1]',{77}) return a[0]", "local a=ffi.new('enum E[2]',{'B','C'}) return a[0],a[1]", "local a=ffi.new('int(*[2])(int)') return a[0],a[1]",
    "return ffi.string('abc')", "return ffi.string(ffi.new('char*'))", "return ffi.string(ffi.NULL,3)", "return ffi.string(ffi.NULL,0)", "ffi.fill(ffi.NULL,3)", "ffi.copy(ffi.NULL,'abc')", "ffi.copy(ffi.new('char[4]'),ffi.new'char*')", "return ffi.new('struct S*').a", "ffi.new('struct S*').a=1", "return ffi.new('int*')[0]", "return ffi.new('struct S',ffi.new'struct S*')", "return ffi.string(ffi.new('char[5]','abc'))", "return ffi.string(ffi.new('char[5]','abc'),5)", "return ffi.string(ffi.new('char[5]','abc'),2)", "return ffi.string(ffi.new('char[3]','abcdef'))", "return ffi.string(ffi.new('uint8_t[3]',{65,66,67}))", "return ffi.string(ffi.new('int[2]'))", "return ffi.string(ffi.cast('void*',ffi.new('char[5]','abc')),4)", "return ffi.string(ffi.cast('void*',ffi.new('char[5]','abc')))", "return ffi.string(ffi.new('const char*','xyz'))", "return ffi.string(ffi.new('const char*','x\\0yz'),4)", "return ffi.string(ffi.new('const char*','x\\0yz'))", "return ffi.string(ffi.new('char[5]','abc'),ffi.new('int',2))", "return ffi.string(ffi.new('char[5]','abc'),ffi.new('double',2))", "return ffi.string(ffi.new('char[5]','abc'),'2')", "return ffi.string(ffi.new('char[5]','abc'),'x')", "return ffi.string()", "return ffi.string(3)", "return ffi.string(io.stdout)", "return ffi.string(ffi.new('struct S'))", "return ffi.string(ffi.typeof'int')",
    "local b=ffi.new('char[9]') ffi.copy(b,'hello') return ffi.string(b)", "local b=ffi.new('char[9]') ffi.copy(b,'hello',3) return ffi.string(b)", "local b=ffi.new('char[9]') ffi.copy(b,ffi.new('char[4]','xyz')) return ffi.string(b)", "local b=ffi.new('char[9]') ffi.copy(b,ffi.new('const char*','xyz')) return ffi.string(b)", "local b=ffi.new('int[2]') ffi.copy(b,ffi.new('int[2]',{5,6}),8) return b[0],b[1]", "local b=ffi.new('int[2]') ffi.copy(b,ffi.new('int[2]',{5,6})) return b[0],b[1]", "ffi.copy()", "ffi.copy(nil,nil,0)", "ffi.copy({},'x')", "ffi.copy(ffi.new('char[9]'),'x','y')", "local s=ffi.new('struct S',1,2,3) local t=ffi.new('struct S') ffi.copy(t,s,ffi.sizeof(s)) return t.a,t.b,t.c", "local b=ffi.new('char[4]') ffi.fill(b,3,65) return ffi.string(b)", "local b=ffi.new('char[4]','abc') ffi.fill(b,2) return b[0],b[2]", "ffi.fill()", "ffi.fill(ffi.new('char[4]'))", "ffi.fill(ffi.new('char[4]'),'x')", "ffi.fill(ffi.new('char[4]'),2,'x')", "ffi.fill(ffi.new('char[4]'),2,1.5)", "ffi.fill({},2)",
    "return ffi.abi'64bit',ffi.abi'32bit',ffi.abi'le',ffi.abi'be',ffi.abi'fpu',ffi.abi'softfp',ffi.abi'win',ffi.abi'eabi',ffi.abi'hardfp',ffi.abi'x'", "return ffi.abi()", "return ffi.abi(3)", "return ffi.abi({})", "return ffi.os,ffi.arch,ffi.version", "local k={} for n,v in pairs(ffi) do k[#k+1]=n..'='..type(v) end table.sort(k) return table.concat(k,' ')", "return ffi.C.x", "return ffi.C[1]", "return ffi.C[{}]", "ffi.C.x=1", "return getmetatable(ffi.C).__index~=nil,getmetatable(ffi)", "local m=getmetatable(ffi.new'int') local k={} for n,v in pairs(m) do if n~='__gc' then k[#k+1]=n..'='..type(v) end end table.sort(k) return table.concat(k,' ')", "local m=getmetatable(ffi.typeof'int') local k={} for n,v in pairs(m) do k[#k+1]=n..'='..type(v) end table.sort(k) return table.concat(k,' ')",
    "return ffi.istype('int',ffi.new'int'),ffi.istype('int',ffi.new'unsigned'),ffi.istype('int',3),ffi.istype('int*',ffi.new'int*'),ffi.istype('int*',ffi.new'int[2]'),ffi.istype('int[2]',ffi.new'int[2]'),ffi.istype('int[3]',ffi.new'int[2]'),ffi.istype('struct S',ffi.new'struct S'),ffi.istype('struct S*',ffi.new'struct S'),ffi.istype('struct S',ffi.new'P'),ffi.istype('const int',ffi.new'int')", "return ffi.istype('int')", "return ffi.istype()", "return ffi.istype(ffi.typeof'int',ffi.typeof'int')", "return ffi.istype('Fn',ffi.new'Fn'),ffi.istype('void*',ffi.NULL),ffi.istype('nosuch',3)",
    "return ffi.typeof(ffi.new'int'),ffi.typeof(ffi.typeof'int'),ffi.typeof'int'=='x',ffi.typeof'int'==ffi.typeof'int'", "return ffi.typeof()", "return ffi.typeof(3)", "return ffi.typeof({})", "return ffi.typeof(io.stdout)", "return ffi.typeof'int'(5)", "return ffi.typeof'int[3]'(5)[1]", "return ffi.typeof'int[?]'(3,5)[1]", "return ffi.typeof'int'.x", "return ffi.typeof'int'()", "ffi.typeof'int'.x=1", "return #ffi.typeof'int'", "return ffi.typeof'int'+1", "return ffi.new(ffi.typeof'int',4),ffi.new(ffi.new('int',3),4)", "return ffi.new()", "return ffi.new(nil)", "return ffi.new('int',nil),ffi.new('int*',nil),ffi.new('struct S',nil).a,ffi.new('int[2]',nil)[1]", "return ffi.new('void')", "return ffi.new('struct und')", "return ffi.new('struct und*')", "return ffi.new('int(int)')", "return ffi.new('Fn')", "return ffi.new('Fn',nil)", "return ffi.new('Fn',print)", "return ffi.new('Fn',function() end)", "return ffi.cast('Fn',0)", "return ffi.cast('Fn',16)",
    "return tonumber(ffi.new('int',5)),tonumber(ffi.new('uint64_t',5)),tonumber(ffi.i64(-3))", "return tonumber(ffi.new('float',5.5))", "return tonumber(ffi.new('double',5.5))", "return tonumber(ffi.new('bool',true))", "return tonumber(ffi.cast('int*',16))", "return tonumber(ffi.new('enum E','B'))", "return tonumber(ffi.new'struct S')", "return tonumber(ffi.new'complex')", "return tonumber(ffi.typeof'int')", "return tonumber('12'),tonumber('z',36),tonumber(nil),tonumber({}),tonumber('0x10')", "return tonumber()", "return tonumber(3,10)", "return tonumber('3',99)", "return ffi.number(ffi.new('int',5)),ffi.number('5'),ffi.number('z',36)", "return ffi.number()", "return ffi.type(3),ffi.type(ffi.new'int'),ffi.type(ffi.typeof'int'),ffi.type(ffi.C),ffi.type(io.stdout)", "return ffi.type()", "return type(ffi.new'int'),type(ffi.typeof'int'),type(ffi.C),type(ffi.NULL)", "return type()",
    "return ffi.i64(5),ffi.i64(-5),ffi.i64(1,2),ffi.i64(-1,2),ffi.i64(2.7)", "return ffi.u64(5),ffi.u64(-5),ffi.u64(1,2)", "return ffi.i64()", "return ffi.i64('x')", "return ffi.i64('5')", "return ffi.i64(1,'x')", "return ffi.i64(4294967295),ffi.i64(4294967296),ffi.i64(1e20)", "return -ffi.i64(5),-ffi.new('int8_t',3),-ffi.new('uint8_t',3)", "return -ffi.new'double'", "return -ffi.new'int*'", "return -ffi.new'struct S'", "return -ffi.new'complex'", "return -ffi.new'bool'",
    "return tostring(ffi.new('int8_t',-5)),tostring(ffi.new('uint8_t',250)),tostring(ffi.new('uint16_t',65535)),tostring(ffi.new('int16_t',-1)),tostring(ffi.new('uint32_t',-1)),tostring(ffi.cast('uint64_t',-1))", "return tostring(ffi.new('float',1/3)),tostring(ffi.new('double',0/0)),tostring(ffi.new('double',-1/0)),tostring(ffi.new('double',-0.0))", "return tostring(ffi.new('double',1e300))", "return tostring(ffi.new('bool',true)),tostring(ffi.new'bool')", "return tostring(ffi.new('enum E','B'))", "return tostring(ffi.new('complex',{1.5,-2})),tostring(ffi.new('complex float',{1/3,1e20}))", "return tostring(ffi.new'uintptr_t'),tostring(ffi.new('uintptr_t',255))", "return tostring(ffi.NULL),tostring(ffi.new'struct S'),tostring(ffi.new'int[2]'),tostring(ffi.C)", "return tostring(ffi.new'long double')", "return ffi.new('int',5)..'x',1 ..ffi.new('int',5),ffi.new('int',5)..ffi.i64(6)", "return ffi.new('int',5)..nil", "return ffi.new('int',5)..{}", "return ffi.typeof'int'..'x'", "return ffi.new'int'()", "return ffi.new'int*'()", "return ffi.new'Fn'.free,ffi.new'Fn'.zz", "ffi.new'Fn':free()", "ffi.new'Fn':set(print)", "ffi.new'Fn':set(3)", "ffi.new'Fn'.x=3", "return pairs(ffi.new'int')", "return ipairs(ffi.new'struct S')",
    "return ffi.new('complex',{1,2}).re,ffi.new('complex',{1,2}).im", "return ffi.new('complex',{1,2}).x", "return ffi.new('complex',{1,2})[1]", "return ffi.new('complex',{1,2})[{}]", "ffi.new('complex',{1,2}).re=3", "return ffi.new('complex',{1,2}).re==1", "return ffi.new('complex',5),ffi.new('complex',{5}),ffi.new('complex',{5,nil}),ffi.new('complex',{}),ffi.new('complex',5,6)", "return ffi.new('complex',ffi.new('complex float',{1,2}))", "return ffi.C.i,ffi.C.i*ffi.C.i,ffi.C.i^2", "return ffi.C.NULL==ffi.NULL,ffi.NULL==nil,nil==ffi.NULL,ffi.NULL==0,ffi.NULL<nil", "return not ffi.NULL",
    "return ffi.sizeof(ffi.new'int[5]'),ffi.sizeof'char*',ffi.sizeof(3)", "return ffi.sizeof()", "return ffi.sizeof'void'", "return ffi.sizeof'nosuch'", "return ffi.alignof'int',ffi.alignof('struct S','c'),ffi.alignof(ffi.new'double')", "return ffi.alignof('struct S','z')", "return ffi.alignof('struct S',{})", "return ffi.offsetof('struct S',1),ffi.offsetof('struct S',3),ffi.offsetof('struct S','b')", "return ffi.offsetof('struct S')", "return ffi.offsetof('struct S','z')", "return ffi.offsetof('struct S',9)", "return ffi.offsetof('struct bf','b')", "return ffi.offsetof('struct In','c'),ffi.offsetof('struct In',4),ffi.offsetof('struct S*','c')", "return ffi.offsetof('struct bf',3)",
    "return ffi.errno(),ffi.errno(5),ffi.errno(),ffi.errno(nil),ffi.errno('7'),ffi.errno()", "return ffi.errno('x')", "return ffi.errno(2.7),ffi.errno()", "return ffi.gc(3)", "return ffi.gc()", "return ffi.gc(ffi.new'int')", "return ffi.gc(ffi.new('int',3),print)", "local n=0 do local x=ffi.gc(ffi.new('int',7),function(v) n=n+tonumber(v) end) end x=nil collectgarbage() collectgarbage() return n", "local n=0 local x=ffi.gc(ffi.new('int',7),function(v) n=n+1 end) ffi.gc(x,nil) x=nil collectgarbage() collectgarbage() return n", "local n=0 local x=ffi.gc(ffi.new('int',7),function(v) n=n+1 error'x' end) x=nil collectgarbage() collectgarbage() return n", "local n=0 ffi.cdef'struct G {int a;};' ffi.metatype('struct G',{__gc=function(s) n=n+s.a end}) local g=ffi.new('struct G',5) local h=ffi.typeof'struct G'(6) local r=ffi.new('struct G[2]') g=nil h=nil collectgarbage() collectgarbage() return n",
    "local x=ffi.gc(ffi.new('int',7),function(v) print('at the end',v) end) keep=x return 1", "local t={} for i=1,2000 do t[i]=ffi.new('int[10]',i) end collectgarbage() local s=0 for i=1,2000 do s=s+t[i][9] end return s", "for i=1,300 do ffi.new('char[?]',1000000) end return 1", "return ffi.getptr(ffi.new'int')~=nil,type(ffi.getptr(3)),ffi.getptr(nil),ffi.getptr(ffi.NULL)", "local a=ffi.new('int[1]') return ffi.getptr(a)==ffi.getptr(a),ffi.getptr(ffi.new('int*',a))==ffi.getptr(a)", "local l={} for i=1,50 do l[i]=ffi.new('const char*','string number '..i) end collectgarbage() local s=ffi.new('const char*',l[7]) return ffi.string(s)~=nil",
    "return ffi.load('nosuchlib')", "return ffi.load()", "return ffi.load({})", "return type(ffi.load('z'))", "return ffi.load('/usr/lib/libz.dylib')~=nil", "local z=ffi.load'z' ffi.cdef'const char *zlibVersion(void); unsigned long crc32(unsigned long,const char*,unsigned); int nofz(void);' return #ffi.string(z.zlibVersion()),z.crc32(0,'abc',3),pcall(function() return z.nofz end)", "local z=ffi.load'z' return z.E,z.A,z.nosuch", "return package.loaded.ffi==ffi,require'ffi'==ffi",
]

CALLS = [
    "return C.abs(-5),C.abs(5.0),C.abs(-5.7),C.abs('x')", "return C.abs()", "return C.abs(1,2)", "return C.abs(nil),C.abs(true)", "return C.abs({})", "return C.abs(ffi.new('int',-3)),C.abs(ffi.new('int8_t',-3)),C.abs(ffi.new('double',-3.5))", "return C.abs(ffi.new'int*')", "return C.abs(ffi.new'struct S')", "return C.abs(ffi.new'enum E')", "return C.abs(io.stdout)", "return C.abs(print)", "return C.abs(2^31),C.abs(2^40),C.abs(1e30)", "return C.labs(-5),C.labs(ffi.i64(-7)),C.labs(math.mininteger)", "return C.labs('x')", "return C.sin(1),C.sin(1,2)", "return C.sin()", "return C.sin('x')", "return C.sin(ffi.new('float',1.5)),C.sin(ffi.new('int',1)),C.sin(nil),C.sin(true)", "return C.sin(ffi.new'int*')", "return C.pow(2,10),C.pow(2,0.5)", "return C.ldexp(1.5,4),C.ldexp(1.5,'x')", "return C.sinf(1),C.fmaf(2,3,4),C.fmaf(0.1,0.1,0)",
    "return C.strlen('hello'),C.strlen(''),C.strlen('a\\0b'),C.strlen(('x'):rep(100))", "return C.strlen(3)", "return C.strlen(3.5)", "return C.strlen({})", "return C.strlen(ffi.new('char[4]','abc')),C.strlen(ffi.new('const char*','abcd'))", "return C.strlen(ffi.new('int[4]'))", "return C.strlen(ffi.new('uint8_t[4]'))", "return C.strlen(ffi.new('void*',ffi.new('char[4]','abc')))", "local s='find me' local p=C.strchr(s,109) return p,ffi.string(p),p[0]", "return C.strchr('abc',122),C.strchr('abc',122)==nil,C.strchr('abc',122)==ffi.NULL", "return C.strcmp('a','b'),C.strcmp('b','a'),C.strcmp('a','a'),C.strncmp('abc','abd',2)", "return C.atoi('42'),C.atof('2.5'),C.atoi('x')", "local e=ffi.new('char*[1]') local s='123abc' local n=C.strtol(s,e,10) return n,ffi.string(e[0])", "return C.strtol('ff',nil,16),C.strtoul('18446744073709551615',nil,10),C.strtol('-1',ffi.NULL,10)", "return C.strtol('ff',{},16)", "return C.strtol('ff','x',16)",
    "return C.snprintf(buf,200,'plain'),ffi.string(buf)", "return C.snprintf(buf,200,'%s|%s','a','b'),ffi.string(buf)", "return C.snprintf(buf,200,'%g %f %e',1.5,2,1e10),ffi.string(buf)", "return C.snprintf(buf,200,'%d %d',ffi.new('int',5),ffi.new('int',-6)),ffi.string(buf)", "return C.snprintf(buf,200,'%lld %llu',ffi.i64(-5),ffi.cast('uint64_t',-1)),ffi.string(buf)", "return C.snprintf(buf,200,'%d',true),ffi.string(buf)", "return C.snprintf(buf,200,'%p %p',nil,ffi.NULL),ffi.string(buf)", "return C.snprintf(buf,200,'%s',ffi.new('char[4]','abc')),ffi.string(buf)", "return C.snprintf(buf,200,'%s',{})", "return C.snprintf(buf,200,'%s',print)", "return C.snprintf(buf,200,'%s',ffi.new'struct S')", "return C.snprintf(buf,200,'%s',ffi.new'double')", "return C.snprintf(buf,200,'%s',ffi.new'complex')", "return C.snprintf(buf,200,'%s',ffi.new'bool')", "return C.snprintf(buf,200,'%s',ffi.new'enum E')", "return C.snprintf(buf,200,'%s',ffi.new'Fn')", "return C.snprintf(buf,200)", "return C.snprintf(buf)", "return C.snprintf(buf,200,'%g %g %g %g %g %g %g %g %g %g %s %g %s',1,2,3,4,5,6,7,8,9,10,'x',11,'y'),ffi.string(buf)", "return C.snprintf(buf,5,'%s','abcdefgh'),ffi.string(buf)", "return C.snprintf('x',200,'a')", "return C.snprintf(buf,200,3)", "return C.snprintf(buf,-1.5,'')",
    "return C.isdigit(53),C.isdigit(65),C.toupper(97)", "return C.ntohs(1),C.htons(1),C.htons(255),C.ntohs(255),C.htons(65536+1)", "return C.toascii(200),C.toascii(300),C.toascii(65)", "local p=C.malloc(16) C.memset(p,66,15) ffi.cast('char*',p)[15]=0 local s=ffi.string(ffi.cast('char*',p)) C.free(p) return s,p", "return C.malloc('x')", "return C.free(nil)", "return C.memcpy(buf,'xyz',4)==buf,ffi.string(buf)", "return C.fabs(-2.5),C.strtod('1.5x',nil)", "return C.getenv('NOSUCHTHING'),ffi.string(C.getenv'PATH')~=''", "C.setenv('FFITEST','v1',1) return ffi.string(C.getenv'FFITEST'),os.getenv'FFITEST'", "return C.cabs(ffi.new('complex',{3,4})),C.cabs({3,4}),C.cabs(5),C.cabs('x')", "return C.cabs({3,'x'})", "return C.cabs(ffi.new'int*')", "return C.cexp(ffi.C.i),C.conj({1,2}),C.conjf({1,2}),C.cabsf({3,4})", "return C.cabs(ffi.new('double',2)),C.cabs(ffi.new('int',2)),C.cabs(ffi.new('complex float',{6,8}))", "return C.cabs()", "return C.cabs(true)",
    "local r=C.open('/nosuch/file',0) return r,ffi.errno()", "ffi.errno(0) C.open('/nosuch/file',0) local a=ffi.errno() C.abs(1) return a,ffi.errno()", "return C.close(-1),ffi.errno()", "io.stdout:write'one ' C.fputs('two ',io.stdout) io.stdout:write'three ' return C.fprintf(io.stdout,'%s %g\\n','four',5)", "io.write'one ' C.printf('two %s ','x') io.write'three ' return C.puts('four')", "return C.fputs('x',nil)==nil", "local d=C.localeconv() return d,ffi.string(d.decimal_point),d.thousands_sep[0]", "return C.optind,C.opterr,C.intvar,C.constvar,C.uvar,C.cvar,C.shvar,type(C.lvar),C.bvar", "return C.optarg", "return C.fnvar", "return C.arrvar,C.arrvar[0]", "return C.recvar,C.recvar.a", "return C.environ~=nil,C.environ", "C.optind=5 return C.optind,C.intvar", "C.constvar=3", "C.arrvar=3", "C.abs=3", "C.nothere=3", "C.nosuch=3", "C.optind='x'", "return C.renamed(-3)", "return C.nothere", "return C.nodouble", "return C.bys", "return C.byarg", "return C.abs==C.abs,C.abs,type(C.abs)",
    "return ffi.cast('Fn',C.abs)(-4)", "local f=ffi.new('Fn',C.abs) return f(-4),f,ffi.typeof(f)", "local f=ffi.cast('Fn',C.abs) return f()", "local f=ffi.cast('Fn',C.abs) return f(1,2)", "local f=ffi.cast('Fn',C.abs) return f('x')", "local f=ffi.cast('double(*)(double)',C.sin) return f(1)", "local f=ffi.cast('int(*)(struct S)',C.abs) return f(1)", "local f=ffi.cast('struct S(*)(int)',C.abs) return f(1)", "local f=ffi.cast('int(*)(const char*,...)',C.printf) return f('%s\\n','through')", "return tostring(ffi.cast('void*',C.abs))", "local n=ffi.new'struct N' n.fn=C.abs return n.fn(-9)", "local a=ffi.new('int(*[1])(int)',{C.abs}) return a[0](-2)", "local f=ffi.cast('const char*(*)(const char*,int)',C.strchr) return ffi.string(f('abc',98))", "return ffi.cast('int(__stdcall*)(int,...)',C.abs)(1)",
    "C.qsort(ffi.new('int[2]'),2,4,ffi.cast('int(*)(const void*,const void*)',C.strcmp)) return 1", "local a=ffi.new('char[4][2]',{'d','b','c','a'}) C.qsort(a,4,2,ffi.cast('int(*)(const void*,const void*)',C.strcmp)) return ffi.string(a[0]),ffi.string(a[3])", "C.qsort(ffi.new('int[2]'),2,4,C.strcmp) return 1", "C.qsort(ffi.new('int[2]'),2,4,3)", "C.qsort(ffi.new('int[2]'),2,4,'x')", "C.qsort(ffi.new('int[2]'),0,4,nil) return 1", "C.qsort(ffi.new('int[2]'),0,4,ffi.new'Fn') return 1",
    "ffi.cdef'int byptr(struct S*) __asm__(\"abs\"); int bytwo(const char*,struct S*,struct S*) __asm__(\"abs\");' return pcall(C.byptr,{1,'x'})", "return pcall(C.bytwo,'a',{1},{1,2,'x'})", "return pcall(C.bytwo,'a',{1},{nil,'q'})", "return pcall(C.byptr,ffi.new'struct S') and 1", "return pcall(C.byptr,ffi.new'P')", "return pcall(C.byptr,ffi.new'struct S*') ", "ffi.cdef'int first(struct S*) __asm__(\"atoi\"); int last(P*) __asm__(\"strlen\");' return C.first(ffi.new('struct S',{12337})),C.last({0x424241}),C.last({x=0x41})", "ffi.cdef'int choice(enum E) __asm__(\"abs\");' return C.choice('D'),C.choice(-3),C.choice(ffi.new('int',-3))", "return C.choice('zz')", "return C.choice({})", "ffi.cdef'int truth(bool) __asm__(\"abs\"); bool truths(int) __asm__(\"abs\"); char small(int) __asm__(\"abs\"); unsigned char smallu(int) __asm__(\"abs\"); unsigned int un(int) __asm__(\"labs\"); enum E en(int) __asm__(\"abs\"); uintptr_t up(int) __asm__(\"abs\"); void vo(int) __asm__(\"abs\"); int *ip(int) __asm__(\"abs\"); Fn fp(int) __asm__(\"abs\"); short sh(int) __asm__(\"abs\"); unsigned long long ull(long) __asm__(\"labs\"); int inup(uintptr_t) __asm__(\"abs\"); int inchar(char) __asm__(\"abs\"); int inuchar(unsigned char) __asm__(\"abs\"); int inshort(short) __asm__(\"abs\"); int inushort(unsigned short) __asm__(\"abs\");' return C.truth(5),C.truth(false),C.truths(256),C.truths(3),C.small(200),C.smallu(200),C.small(-3)",
    "return C.un(-1),C.en(-5),C.up(-16),C.ip(-16),C.fp(16),C.sh(40000),C.ull(-7)", "return C.vo(3)", "return select('#',C.vo(3))", "return C.inup(-5),C.inchar(200),C.inuchar(200),C.inshort(40000),C.inushort(40000),C.inchar(-3)", "return C.inup(ffi.new('int*'))", "ffi.cdef'int many(char*,size_t,const char*,int,int,int,int,int,char,short,int,long long,double,float,...) __asm__(\"snprintf\");' return pcall(C.many,buf,200,'x',1,2,3,4,5)",
    "ffi.cdef'double manyd(double,double,double,double,double,double,double,double,double,double) __asm__(\"sin\"); int manyi(int,int,int,int,int,int,int,int,int,int,int) __asm__(\"abs\");' return C.manyd(1,2,3,4,5,6,7,8,9,10),C.manyi(-1,2,3,4,5,6,7,8,9,10,11)", "for i=1,20000 do C.strlen('s'..i) end collectgarbage() return C.strlen('done')", "local t={} for i=1,200 do t[i]=ffi.new('const char*',('long string that is kept '):rep(3)..i) end return ffi.string(t[1])~=nil", "local c=0 for i=1,1000 do c=c+C.abs(-i) end return c", "return coroutine.wrap(function() return C.abs(-3) end)()", "return pcall(coroutine.wrap(function() return C.abs('x') end))", "local ok,e=xpcall(function() C.abs() end,debug.traceback) return e:gsub('\\n.*','')", "return select(2,pcall(function() C.abs() end))",
]

# Types of arguments and results of callbacks, and Lua functions in the hands of C. Not done as the release does: it lets a callback
# yield over C's frames, loses the fifth float, and never lets go of a callback's value.
CALLED = ['int', 'unsigned int', 'int8_t', 'uint8_t', 'int16_t', 'uint16_t', 'int64_t', 'uint64_t', 'long', 'bool', 'float', 'double', 'complex', 'complex float', 'uintptr_t', 'enum E', 'int*', 'const char*', 'void*', 'struct S*', 'const struct S*', 'P*', 'int**',
          'struct S', 'union U', 'Fn', 'long double', 'struct S&', 'void']
BACK = r'''
int=ffi.typeof'int*' function order(x,y) x,y=ffi.cast(int,x),ffi.cast(int,y) return x[0]-y[0] end
function sorted(t,f) local a=ffi.new('int[?]',#t,t) C.qsort(a,#t,4,f or order) local r={} for i=1,#t do r[i]=a[i-1] end return table.concat(r,' ') end
function kind(v) if type(v)=='cdata' then return see(v)..':'..tostring(ffi.typeof(v)) end return show(v) end
'''
CALLBACKS = [
    "return sorted{5,3,9,1}", "return sorted({5,3,9,1},function(x,y) return order(y,x) end)", "local n=0 return sorted({5,3,9,1,7,7,2},function(x,y) n=n+1 return order(x,y) end),n", "return sorted({5,3,9},function() error'stop' end)", "return sorted({5,3,9},function() error({1,2}) end)", "return sorted({5,3,9},function() error() end)",
    "return sorted({5,3,9},function() return 'x' end)", "return sorted({5,3,9},function() return {} end)", "return sorted({5,3,9},function() end)", "return sorted({5,3,9},function() return true end)", "return sorted({5,3,9},function(x) return x end)", "return sorted({5,3,9},print) and 1", "return sorted({2,1},function(x,y,z) return z and 1 or select('#',x,y,z) end)",
    "local ok,m=pcall(sorted,{5,3,9},function() error'first' end) return ok,m,sorted{4,3}", "return xpcall(sorted,function(m) return m:upper() end,{5,3},function() error'low' end)", "return pcall(function() return pcall(sorted,{5,3},function() local ok,m=pcall(error,'inner') return m end) end)",
    "return sorted({5,3,9},function(x,y) local s=sorted{7,6,8} assert(s=='6 7 8') return order(x,y) end)", "local d=0 local function deep(x,y) if d<5 then d=d+1 sorted({2,1},deep) d=d-1 end return order(x,y) end return sorted({3,2,1},deep)", "return sorted({5,3,9},function(x,y) if ffi.cast(int,x)[0]==3 then pcall(sorted,{2,1},function() error'in' end) end return order(x,y) end)",
    "return sorted({5,3,9},function(x,y) collectgarbage() return order(x,y) end)", "return coroutine.wrap(function() return sorted{3,2,1} end)()", "return sorted({3,2,1},function(x,y) local f=coroutine.wrap(function() coroutine.yield(order(x,y)) end) return f() end)", "for i=1,300 do assert(sorted({3,2,1},function(x,y) return order(x,y)+0*i end)=='1 2 3') end return 1",
    "local a=ffi.new('int[4]',{1,3,5,7}) local k=ffi.new('int[1]',5) local p=C.bsearch(k,a,4,4,order) return ffi.cast(int,p)[0],ffi.cast(int,p)-a", "local k=ffi.new('int[1]',5) return C.bsearch(k,k,0,4,order)", "io.write'a ' local r=sorted({2,1},function(x,y) io.write'b ' C.printf'c ' return order(x,y) end) print'd' return r",
    "local f=ffi.cast('Fn',function(x) return x*2 end) return f(21),f(-1),f(2.7),type(f),ffi.typeof(f)", "local f=ffi.new('Fn',function(x) return x*2 end) return f(21)", "local f=ffi.typeof'Fn'(function(x) return x*2 end) return f(21)", "local f=ffi.cast('Fn',function(...) return select('#',...) end) return f(1)", "local f=ffi.cast('Fn',function(x) return x end) return f()", "local f=ffi.cast('Fn',function(x) return x end) return f(1,2)", "local f=ffi.cast('Fn',function(x) return x end) return f('x')", "local f=ffi.cast('Fn',function(x) error(x) end) return f(7)", "local f=ffi.cast('Fn',function(x) return x,2,3 end) return f(7)", "local f=ffi.cast('Fn',function(x) end) return f(7)",
    "local f=ffi.new('Fn',nil) return f==nil,f(1)", "local f=ffi.new('Fn',nil) f:set(function(x) return x+1 end) return f(1)", "local f=ffi.cast('Fn',nil) return pcall(f,1)", "local f=ffi.cast('Fn',function(x) return x end) f:set(function(x) return -x end) return f(5)", "local f=ffi.cast('Fn',function(x) return x end) f:set(math.abs) return f(-5)", "local f=ffi.cast('Fn',function(x) return x end) f(1) f:set(function(x) return -x end) return f(5)",
    "local f=ffi.cast('Fn',function(x) return x end) f:set(nil)", "local f=ffi.cast('Fn',function(x) return x end) f:set()", "local f=ffi.cast('Fn',function(x) return x end) f:set(3)", "local f=ffi.cast('Fn',function(x) return x end) f:free() f:set(print)", "local f=ffi.cast('Fn',function(x) return x end) f:free() return f==nil,tostring(f)", "local f=ffi.cast('Fn',function(x) return x end) f:free() f:free() return f==nil", "local f=ffi.new'Fn' f:set(print)", "local f=ffi.cast('Fn',C.abs) f:set(print)", "local f=ffi.cast('Fn',C.abs) f:free() return f(-3)", "local f=ffi.cast('Fn',function(x) return x end) return f.free,f.set,f.nothing,f.x", "local f=ffi.cast('Fn',function(x) return x end) local g=ffi.cast('Fn',f) return g==f,g(3),pcall(g.set,g,print)", "local f=ffi.cast('Fn',function(x) return x end) local g=ffi.new('Fn',f) f:set(function() return 9 end) return g(3)", "for i=1,200 do local f=ffi.cast('Fn',function(x) return x+i end) assert(f(1)==1+i) f:free() end return 1",
    "local f=ffi.cast('Fn',function(x) return x end) return f<f,f==f,f~=nil,f==nil", "local f=ffi.cast('Fn',function(x) return x end) return f+1", "local f=ffi.cast('Fn',function(x) return x end) return tostring(f),ffi.sizeof(f),ffi.istype('Fn',f)", "local f f=ffi.cast('Fn',function(x) if x==0 then return 1 end return x*f(x-1) end) return f(5)", "local f f=ffi.cast('Fn',function(x) return x==0 and error'end' or f(x-1) end) return pcall(f,5)", "local f=ffi.cast('Fn',function(x) return ffi.errno() end) ffi.errno(5) return f(1),ffi.errno()", "local f=ffi.cast('Fn',function(x) ffi.errno(7) return 1 end) ffi.errno(5) return f(1)",
    "local n=ffi.new'struct N' n.fn=function(x) return x+1 end return n.fn(3),n.fn", "local n=ffi.new('struct N',{fn=function(x) return x+1 end}) return n.fn(3)", "local n=ffi.new'struct N' n.fn=ffi.cast('Fn',function(x) return x+1 end) return n.fn(3)", "local n=ffi.new'struct N' n.fn=nil return n.fn==nil", "local a=ffi.new('Fn[2]',{function(x) return x+1 end,function(x) return x+2 end}) return a[0](1),a[1](1)", "local a=ffi.new'Fn[2]' a[1]=function(x) return -x end return a[1](4)",
    "return ffi.cast('void*',function() end)", "return ffi.cast('int',function() end)", "return ffi.cast('uintptr_t',function() end)", "return ffi.new('int*',function() end)", "return ffi.cast('int(*)(int,...)',function() end)", "return ffi.new('Fn*',function() end)", "ffi.cdef'void (*fnset)(int) __asm__(\"optarg\");' C.fnset=function() end return type(C.fnset)",
    "local f=ffi.cast('void(*)(int,double,int,double,const char*)',function(...) local t={...} t[5]=ffi.string(t[5]) got=table.concat(t,' ') end) f(1,2.5,3,4.5,'five') return got", "local f=ffi.cast('int64_t(*)(int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t)',function(...) local s=0 for i,x in ipairs{...} do s=s+i*tonumber(x) end return s end) return f(1,2,3,4,5,6,7,8,9,10)",
    "local f=ffi.cast('int(*)(struct S*,Fn2)',print)", "local f=ffi.cast('int(*)(struct S*)',function(s) collectgarbage() local t={} for i=1,2000 do t[i]={i..'x'} end collectgarbage() return s.a+s.c end) return f{a=3,c=4}", "local f=ffi.cast('struct S*(*)(struct S*)',function(s) return s end) local s=ffi.new('struct S',{1,2,3}) return f(s)==s,f(s).c", "local f=ffi.cast('const char*(*)(const char*)',function(s) return ffi.string(s)..'!' end) return ffi.string(f'text')", "local f=ffi.cast('void(*)(void)',function(...) got=select('#',...) end) return select('#',f()),got",
    "local s=setmetatable({},{__call=function() return 1 end}) return ffi.cast('Fn',s)", "local f=ffi.cast('Fn',string.len) return f(5)", "local f=ffi.cast('Fn',string.rep) return f(5)", "local f=ffi.cast('Fn',select) return f(-1)", "local t={} for i=1,20 do t[i]=ffi.cast('Fn',function(x) return x+i end) end local s=0 for i=1,20 do s=s+t[i](i) end return s",
    "return sorted({5,3,9},function(x,y) return ffi.new('int',ffi.cast(int,x)[0]-ffi.cast(int,y)[0]) end)", "return sorted({5,3,9},function(x,y) return 2.5 end) and 1", "return sorted({5,3,9},function(x,y) return ffi.new'struct S' end)", "return sorted({5,3,9},function(x,y) return nil+1 end)", "return sorted({5,3,9},function(x,y) return x.a end)", "local r r=function() return r() end return pcall(sorted,{5,3},function() return 1+r2() end)",
]


def constants(all_of):
    return ["ffi.cdef[==[enum {Q=%s};]==] return ffi.C.Q" % c for c in all_of] + ["return ffi.sizeof[==[char[%s]]==]" % c for c in all_of if not c.startswith('[')]


def fresh(pieces):
    """One case for each piece, since a declaration stays."""
    return [[p] for p in pieces]


def cases(count, seed):
    out = []
    for name, pieces in PARSE.items():
        if name == 'types':
            out.append(('parse-types', DECLARED, pieces))
        else:
            out += [('parse-%s-%d' % (name, i), DECLARED, [p]) for i, p in enumerate(pieces)]
    whole = constants(CONSTANTS)
    out += [('parse-constant-%d' % i, DECLARED, [p]) for i, p in enumerate(whole)]
    for k, form in enumerate(STRUCTS):
        out.append(('layout-%d' % k, DECLARED + OFF, [layout(b, form) for b in LAYOUTS]))
    for t in TYPES:
        for how in ('new', 'cast'):
            # what stands after a short string or in the libraries' own data is not of interest
            pieces = ["local v=%s return %s(ffi.%s('%s',v))" % (v, 'type' if v in OWN and re.search(r'Fn|\(\*\)', t) else 'tostring' if (v[0] == '"' or v in OWN) and re.search(FAR, t) else 'see', how, t) for v in VALUES
                      if not (v == 'nil' and how == 'cast' or v in HUGE and t in ('char[?]', 'struct V'))]
            out.append(('convert-%s-%s' % (how, t.replace(' ', '_')), DECLARED + SEE, pieces))
            if how == 'new' and '?' not in t and t not in ('void', 'struct und', 'long double', 'int&'):
                out.append(('convert-set-%s' % t.replace(' ', '_'), DECLARED + SEE, ["local v=%s local s=ffi.new('struct {int o; %s;}') s.m=v return see(s.m)" % (v, member(t)) for v in VALUES if v not in OWN or not re.search(FAR, t)]))
                out.append(('convert-init-%s' % t.replace(' ', '_'), DECLARED + SEE, ["local v=%s local s=ffi.new('struct {int o; %s; int z;}',{m=v}) return see(s.m)" % (v, member(t)) for v in VALUES if v not in OWN or not re.search(FAR, t)]))
    for i, x in enumerate(OPERANDS):
        for name, ops in (('arith', OPERATORS), ('compare', COMPARISONS)):
            pieces = ["local x,y=%s,%s return x%sy" % (x, y, op) for y in OPERANDS for op in ops if 'ffi' in x or 'ffi' in y]
            out.append(('%s-%d' % (name, i), DECLARED, pieces))
    out.append(('values-meta', DECLARED + META, ['return logged(%s)' % p for p in META_PIECES]))
    out += [('values-%d' % i, DECLARED, [p]) for i, p in enumerate(VALUE_PIECES)]
    # the release has read its own options with these variables
    out.append(('calls', DECLARED + FUNCTIONS + 'C=ffi.C C.optind=1 C.opterr=1\n', CALLS))
    back = DECLARED + FUNCTIONS + 'C=ffi.C\n' + SEE + BACK
    out += [('callback-%d' % i, back, [p]) for i, p in enumerate(CALLBACKS)]
    for t in CALLED:
        name = t.replace(' ', '_')
        out.append(('callback-get-' + name, back, ["local v,g=%s local f=ffi.cast('void(*)(%s)',function(...) g=kind(...) end) f(v) return g" % (v, t) for v in VALUES if v not in OWN or not re.search(FAR, t)]))
        out.append(('callback-give-' + name, back, ["local v=%s local f=ffi.cast('%s(*)(void)',function() return v end) return kind(f())" % (v, t) for v in VALUES if v not in OWN and v[0] not in '"{' or not re.search(FAR + r'|\*|&', t)]))
    r = random.Random(seed)
    for i in range(count):
        pieces = []
        for _ in range(12):
            n = r.randrange(1, 7)
            body = ' '.join(random_member(r, 'abcdvx'[k]) for k in range(n))
            pieces.append(layout(body, r.choice(STRUCTS)))
        pieces += constants_in_types(r)
        pieces += ["return ffi.typeof[[%s]],pcall(ffi.sizeof,[[%s]])" % (t, t) for t in (random_type(r) for _ in range(12))]
        out.append(('random-%d' % i, DECLARED + OFF, pieces))
        out.append(('random-callback-%d' % i, back, [random_callback(r) for _ in range(12)]))
    return out


def member(t):
    """The declaration of a member `m` of type `t`."""
    if '(*)' in t:
        return t.replace('(*)', '(*m)')
    k = t.find('[')
    return t + ' m' if k < 0 else t[:k] + ' m' + t[k:]


def random_member(r, name):
    base = r.choice(['char', 'short', 'int', 'long long', 'unsigned', 'bool', 'float', 'double', 'char*', 'struct S', 'complex float', 'enum E', 'long double', 'P', 'union U', 'unsigned char'])
    if r.random() < .45:
        base = r.choice(['char', 'short', 'int', 'long long', 'unsigned', 'bool', 'unsigned short'])
        most = {'char': 8, 'short': 16, 'unsigned short': 16, 'int': 32, 'unsigned': 32, 'long long': 64, 'bool': 1}[base]
        if r.random() < .15:
            return '%s :%d;' % (base, r.choice([0, r.randint(0, most)]))
        return '%s %s:%d;' % (base, name, r.randint(1, most))
    attribute = r.choice([''] * 12 + [' __attribute__((packed))', ' __attribute__((aligned(8)))', ' __attribute__((aligned(16)))', ' __attribute__((aligned(2)))'])
    tail = '' if r.random() < .7 else '[%d]' % r.randint(0, 4)
    if r.random() < .1:
        return '%s {%s %s%s%s; char %s2;};' % (r.choice(['struct', 'union']), base, name, tail, attribute, name)
    return '%s %s%s%s;' % (base, name, tail, attribute)


def random_constant(r, depth):
    if depth == 0 or r.random() < .2:
        return r.choice(['0', '1', '2', '3', '7', '10', '-1', '0x1f', '017', "'a'", 'A', 'B', 'D', '100', '65535', '2147483647', '4294967296', 'sizeof(int)', '(char)9', '!0', '~3'])
    k = r.random()
    if k < .1:
        return '(%s)' % random_constant(r, depth - 1)
    if k < .2:
        return r.choice(['-', '~', '!', '+', '- ']) + ' ' + random_constant(r, depth - 1)
    if k < .28:
        return '%s?%s:%s' % tuple(random_constant(r, depth - 1) for _ in range(3))
    return random_constant(r, depth - 1) + r.choice(['+', '-', '*', '/', '%', '<<', '>>', '&', '|', '^', '&&', '||', '==', '!=', '<', '<=', '>', '>=', ' + ', '-']) + random_constant(r, depth - 1)


def constants_in_types(r):
    return ["ffi.cdef[[enum {R%d=%s};]] return ffi.C.R%d" % (n, random_constant(r, 3), n) for n in range(12)]


def random_type(r, depth=3):
    t = r.choice(['int', 'const char', 'unsigned long', 'void', 'struct S', 'const struct S', 'P', 'Fn', 'double', 'enum E', 'uint8_t', 'complex', 'bool const', 'const union U'])

    def inner(d):
        k = r.random()
        if d == 0 or k < .2:
            return ''
        if k < .5:
            return '*' + r.choice(['', '', 'const ']) + inner(d - 1)
        if k < .65:
            return inner(d - 1) + '[%d]' % r.randint(0, 5)
        if k < .8:
            return '(' + inner(d - 1) + ')(%s)' % ','.join(random_type(r, 1) for _ in range(r.randrange(3)))
        return '(*' + inner(d - 1) + ')(%s)' % ','.join(random_type(r, 1) for _ in range(r.randrange(3)))
    return t + ' ' + inner(depth)


def random_callback(r):
    """A callback with arguments that all go in registers, or on the stack as whole words."""
    if r.random() < .3:
        types = [r.choice(['int64_t', 'double', 'const char*', 'uint64_t']) for _ in range(r.randrange(9, 24))]
        types = [t for i, t in enumerate(types) if types[:i].count('double') < 4 or t != 'double']
        while len(types) - types.count('double') > 16:
            types.pop()
    else:
        types = [r.choice(CALLED[:16]) for _ in range(r.randrange(1, 9))]
        while sum({'float': 1, 'double': 1, 'complex': 2, 'complex float': 2}.get(t, 0) for t in types) > 4:
            types.pop()
    value = {'const char*': lambda: '"s%d"' % r.randrange(99), 'bool': lambda: r.choice(['true', 'false', '1', '0'])}
    args = [value.get(t, lambda: r.choice([str(r.randrange(-300, 300)), str(r.randrange(-1 << 40, 1 << 40)), str(r.randrange(-900, 900) / 8)]))() for t in types]
    result = r.choice(CALLED[:16])
    gives = value.get(result, lambda: str(r.randrange(-1 << 33, 1 << 33)))()
    return "local g={} local f=ffi.cast('%s(*)(%s)',function(...) for i=1,select('#',...) do g[i]=kind((select(i,...))) end return %s end) return kind(f(%s)),table.concat(g,' ')" % (result, ','.join(types), gives, ','.join(args))


# Structures for calls, with their members: alike floats, small ones, and those that go by their address. LuaJIT itself passes arrays of
# floats wrongly, so there are none.
PASSED = {'F1': 'float a', 'F2': 'float a,b', 'F3': 'float a,b,c', 'F4': 'float a,b,c,d', 'F5': 'float a,b,c,d,e', 'D1': 'double a', 'D2': 'double a,b', 'D3': 'double a,b,c', 'D4': 'double a,b,c,d', 'D5': 'double a,b,c,d,e',
          'FD': 'float a; double b', 'FI': 'float a; int b', 'I1': 'int a', 'I2': 'int a,b', 'I3': 'int a,b,c', 'C1': 'char a', 'C3': 'char a,b,c', 'C7': 'char a[7]', 'S5': 'short a[5]', 'L1': 'long long a', 'L2': 'long long a,b', 'L3': 'long long a,b,c', 'LC': 'long long a; char b',
          'FF': 'struct F2 a; float b', 'UI': 'union {float a; int b;}', 'CF': 'complex float a', 'B9': 'char a[90]', 'A16': 'int a __attribute__((aligned(16)))', 'BF': 'int a:5; int b:20'}
SCALARS = {'char': 1, 'signed char': 1, 'unsigned char': 1, 'short': 2, 'unsigned short': 2, 'int': 4, 'unsigned': 4, 'long long': 8, 'unsigned long long': 8, 'bool': 1, 'float': 4, 'double': 8, 'const char*': 8, 'void*': 8, 'enum Q': 4, 'complex float': 8, 'complex double': 16}
TAGS = ''.join('struct %s {%s;};\n' % (n, b) for n, b in PASSED.items()) + 'enum Q {QA,QB=7,QC=-2};\n'
WRITERS = r'''
#include <stdio.h>
#include <string.h>
#include <stdbool.h>
#include <stdarg.h>
#include <complex.h>
%s
char seen[20000]; static char *at=seen;
static void bytes(const char *what,const void *p,int n) {const unsigned char *b=p; at+=sprintf(at,"%%s:",what); for(int i=0;i<n;i++) at+=sprintf(at,"%%02x",b[i]); *at++=' '; *at=0;}
void again(void) {at=seen; *at=0;}
unsigned char given[100];
// without a NaN, whose other bits LuaJIT itself takes for a value of another type
void prepare(int seed) {for(int i=0;i<100;i++) given[i]=(seed*31+i*37)&127;}
'''


def random_value(r, t):
    """A Lua value for an argument of a C type."""
    if t.startswith('struct '):
        n = r.randrange(4)
        tag = t[7:]
        if tag in ('FF', 'C7', 'S5', 'B9', 'UI', 'CF'):
            return "ffi.new('%s')" % t if n == 0 else "fill(ffi.new('%s'),%d)" % (t, r.randrange(200))
        return '{%s}' % ','.join(str(r.randrange(-14, 14)) for _ in range(PASSED[tag].count(',') + PASSED[tag].count(';') + 1)) if n else "fill(ffi.new('%s'),%d)" % (t, r.randrange(200))
    if t == 'const char*':
        return r.choice(['"text"', 'nil', '"%d"' % r.randrange(999)])
    if t == 'void*':
        return r.choice(['nil', "ffi.cast('void*',%d)" % r.randrange(1 << 40)])
    if t == 'bool':
        return r.choice(['true', 'false'])
    if t == 'enum Q':
        return r.choice(['"QB"', '"QC"', '3', "ffi.new('enum Q',1)"])
    if t.startswith('complex'):
        return r.choice(['3', '2i', "ffi.new('%s',1.5,-2)" % t, "ffi.new('complex',4,5)"])
    if t in ('float', 'double'):
        return r.choice([str(r.randrange(-900, 900) / 8), "ffi.new('float',2.5)", '%dLL' % r.randrange(99), str(r.randrange(1 << 40))])
    return r.choice([str(r.randrange(-100, 100)), str(r.randrange(1 << 31)), str(r.randrange(-900, 900) / 8), '%dLL' % r.randrange(1 << 50), '-%dLL' % r.randrange(1 << 50), "ffi.new('short',-7)", '1e10'])


def random_calls(r, count):
    """C functions of random types: their code, their declarations for Lua, and pieces with calls of them."""
    def some(k):
        return ['struct ' + r.choice(list(PASSED)) if r.random() < .35 else r.choice(list(SCALARS)) for _ in range(k)]
    code, declared, pieces = [], [], []
    for n in range(count):
        types = some(r.choice([0, 1, 2, 3, 5, 8, 12, 17, 24]))
        result = r.choice(['void'] + some(2))
        body = ''.join('bytes("%d",&a%d,sizeof a%d); ' % (i, i, i) for i in range(len(types)))
        body = body.replace('bytes("%d",&a%d,sizeof a%d); ', '')
        for i, t in enumerate(types):
            if t in ('struct FD', 'struct LC', 'struct A16'):
                # what is between and after the members means nothing
                last = {'struct FD': 'a', 'struct LC': 'b', 'struct A16': 'a'}[t]
                body = body.replace('bytes("%d",&a%d,sizeof a%d); ' % (i, i, i), 'bytes("%d",&a%d.%s,sizeof a%d.%s); ' % (i, i, last, i, last))
            elif t == 'struct BF':
                body = body.replace('bytes("%d",&a%d,sizeof a%d); ' % (i, i, i), '{int x=a%d.a,y=a%d.b; bytes("%d",&x,4); bytes("",&y,4);} ' % (i, i, i))
            elif t == 'const char*':
                body = body.replace('bytes("%d",&a%d,sizeof a%d); ' % (i, i, i), 'at+=sprintf(at,"%d:%%s ",a%d?a%d:"null"); ' % (i, i, i))
        names = ','.join('%s a%d' % (t, i) for i, t in enumerate(types))
        give = '' if result == 'void' else 'return "given";' if result == 'const char*' else 'return given[3]&1;' if result == 'bool' else '%s z; memcpy(&z,given,sizeof z); return z;' % result
        code.append('%s f%d(%s) {%s%s}\n' % (result, n, names or 'void', body, give))
        declared.append('%s f%d(%s);' % (result, n, names))
        for _ in range(3):
            args = ','.join(random_value(r, t) for t in types)
            pieces.append("return checked(%d,lib.f%d,'%s','%s'%s)" % (r.randrange(200), n, result, ';'.join(types), ',' + args if args else ''))
        pieces.append("lib.again() return lib.f%d(%s)" % (n, ','.join(random_value(r, t) for t in types[1:])))
        # the same with a function for C, which gets and gives scalars
        plain = [t for t in types if not t.startswith(('struct', 'complex'))][:16]
        back = result if not result.startswith(('struct', 'complex')) else 'int'
        k = ','.join('%s a%d' % (t, i) for i, t in enumerate(plain))
        code.append('%s g%d(%s(*f)(%s)%s) {%sf(%s);}\n' % (back, n, back, ','.join(plain) or 'void', ',' + k if k else '', '' if back == 'void' else 'return ', ','.join('a%d' % i for i in range(len(plain)))))
        declared.append('%s g%d(%s(*f)(%s)%s);' % (back, n, back, ','.join(plain), ',' + k if k else ''))
        for _ in range(2):
            gives = random_value(r, back) if back != 'void' else ''
            pieces.append("return answered(lib.g%d,'%s',function() return %s end,'%s'%s)" % (n, back, gives or 'nil', ';'.join(plain), ''.join(',' + random_value(r, t) for t in plain)))
    # any number of arguments
    code.append('int v(int n,const char *k,...) {va_list l; va_start(l,k); for(int i=0;i<n;i++) switch(k[i]) {case \'d\': {double x=va_arg(l,double); bytes("d",&x,8); break;} case \'i\': {int x=va_arg(l,int); bytes("i",&x,4); break;} case \'l\': {long long x=va_arg(l,long long); bytes("l",&x,8); break;} case \'s\': at+=sprintf(at,"s:%s ",va_arg(l,char*)); break; case \'p\': {void *p=va_arg(l,void*); bytes("p",p,4); break;}} va_end(l); return n;}\n')
    declared.append('int v(int n,const char *k,...);')
    kinds = {'d': ['1', '2.5', "ffi.new('float',1.5)", "ffi.new('double',7)"], 'i': ["ffi.new('int',-3)", "ffi.new('short',-3)", "ffi.new('uint8_t',200)", 'true', "ffi.new('enum Q',7)"], 'l': ['5LL', '6ULL', 'nil'], 's': ['"abc"', "ffi.new('char[4]','xyz')"], 'p': ["ffi.new('int[2]',5,6)", "ffi.new('struct I2',7,8)"]}
    for _ in range(20):
        k = [r.choice('dilsp') for _ in range(r.randrange(14))]
        pieces.append("lib.again() local n=lib.v(%d,'%s'%s) return n,ffi.string(lib.seen)" % (len(k), ''.join(k), ''.join(',' + r.choice(kinds[x]) for x in k)))
    return WRITERS % TAGS + ''.join(code), 'ffi.cdef[==[' + TAGS + 'extern char seen[20000]; extern unsigned char given[100]; void again(void); void prepare(int seed); ' + ' '.join(declared) + ']==]', pieces


PLAINLY = r'''
function fill(x,n) local p=ffi.cast('unsigned char*',x) for i=0,ffi.sizeof(x)-1 do p[i]=(n*7+i*5)%%256 end return x end
function plainly(x) if type(x)~="cdata" then return type(x)=="number" and string.format("%%.17g",x) or tostring(x) end
  local t=tostring(ffi.typeof(x)):gsub(" &>",">") if t:find"%%*" then return x==nil and "null" or t end
  if not t:find"struct" then return tostring(x) end
  local tag=t:match"struct (%%w+)" if tag=="FD" or tag=="FI" or tag=="LC" or tag=="BF" then return t..plainly(x.a)..","..plainly(x.b) elseif tag=="A16" then return t..x.a end
  local p,s=ffi.cast("const unsigned char*",x),{} for i=1,ffi.sizeof(ffi.typeof(t:match"<(.-)[ &]*>")) do s[i]=string.format("%%02x",p[i-1]) end return t..table.concat(s) end
lib=ffi.load("%s")
-- what C has to see of a value that is given for a type
function converted(t,v) if t=="const char*" then return v end local p=ffi.new(t.."[1]") p[0]=v return p end
function bytes(p,n) local b,s=ffi.cast("const unsigned char*",p),{} for i=1,n do s[i]=string.format("%%02x",b[i-1]) end return table.concat(s) end
function checked(seed,f,result,types,...) lib.again() lib.prepare(seed) local x,seen=plainly(f(...)),ffi.string(lib.seen)
  local i,w,good=0,{},true
  for t in types:gmatch"[^;]+" do local v=select(i+1,...) local p=converted(t,v)
    if t=="const char*" then v=v or "null" elseif t=="struct BF" then v=bytes(ffi.new("int[1]",p[0].a),4).." :"..bytes(ffi.new("int[1]",p[0].b),4)
    elseif t=="struct FD" or t=="struct A16" then v=bytes(p,4) elseif t=="struct LC" then v=bytes(ffi.cast("char*",p)+8,1) else v=bytes(p,ffi.sizeof(t)) end
    w[i+1]=i..":"..v.." " i=i+1 end
  if table.concat(w)~=seen then good=false end
  if result~="void" and result~="bool" and result~="const char*" then local p=ffi.new(result.."[1]") ffi.copy(p,lib.given,ffi.sizeof(result)) if plainly(p[0])~=x then good=false end end
  return good and "right" or "WRONG",x,seen,good and "" or table.concat(w) end
function answered(f,back,gives,types,...) local g,w,i={},{},0 local x=plainly(f(function(...) for i=1,select('#',...) do g[i]=plainly((select(i,...))) end return gives() end,...))
  for t in types:gmatch"[^;]+" do local p=converted(t,(select(i+1,...))) i=i+1 if t=="const char*" then w[i]=p==nil and "null" or "ctype<const char *>" else w[i]=plainly(p[0]) end end
  g,w=table.concat(g," "),table.concat(w," ") return g==w and "right" or "WRONG",x,g,g~=w and w or "" end
'''


def call_cases(count, seed, folder):
    r = random.Random(seed)
    out = []
    for n in range(count):
        code, declared, pieces = random_calls(r, 25)
        name = os.path.join(folder, 'calls%d' % n)
        with open(name + '.c', 'w') as f:
            f.write(code)
        subprocess.run(['clang', '-w', '-O1', '-dynamiclib', '-o', name + '.dylib', name + '.c'], check=True)
        out += [('random-calls-%d-%d' % (n, i // 40), 'ffi=require"ffi" ' + declared + PLAINLY % (name + '.dylib'), pieces[i:i + 40]) for i in range(0, len(pieces), 40)]
    return out


def run(bin_dir, start, pieces):
    with tempfile.TemporaryDirectory(prefix='ffi') as d:
        code = (START_JIT if ENGINE != 'luatex' else START) + start + ''.join('piece(%d,%s)\n' % (i, long_text(p)) for i, p in enumerate(pieces))
        with open(os.path.join(d, 'x.lua'), 'w') as f:
            f.write(code)
        env = dict(os.environ, **luatex.ENV, PATH=bin_dir + ':/usr/bin:/bin', TZ='UTC')
        r = subprocess.run([os.path.join(ROOT, 'tools/limited'), '-m', '4', '-f', '1', '-o', '20', 'timeout', '60', os.path.join(bin_dir, ENGINE)] + ['--luaonly'] * (ENGINE == 'luatex') + ['x.lua'], cwd=d, env=env, stdin=subprocess.DEVNULL, capture_output=True)
        # where the assertion stands is not of interest
        out = re.sub(rb'(?m)^(Assertion failed:.*|\.\./.*/luaffi/\w+\.c:\d+)\n', b'', r.stdout + b'== errors ==\n' + r.stderr)
        return r.returncode, re.sub(rb'0x[0-9a-f]{4,}', b'ADDR', out).replace(d.encode(), b'WORK')


def long_text(s):
    return '[====[%s]====]' % s


ENGINE = 'luatex'

# what falls in the library of C
FATAL = ["return C.fputs('x',nil)==nil"]
# 137: it was stopped, as it filled the memory
CRASHED = (134, 137, 133, 138, 139, -6, -5, -10, -11)


def steady(want, again, got):
    """Leaves out the lines that the release itself writes in another way when it runs again (addresses in too few bytes)."""
    lines = [r[1].split(b'\n') for r in (want, again, got)]
    if len({len(x) for x in lines}) > 1:
        return want, got
    for i, (x, y) in enumerate(zip(*lines[:2])):
        if x != y:
            lines[0][i] = lines[2][i] = b'varies'
    return (want[0], b'\n'.join(lines[0])), (got[0], b'\n'.join(lines[2]))


WRONG = b'"WRONG"'


def judged(want, got):
    """Leaves out the calls that the release makes wrongly and ours rightly. LuaJIT puts small structures and what callbacks get in
    other places on the stack than C does."""
    w, g = want[1].split(b'\n'), got[1].split(b'\n')
    for i in range(min(len(w), len(g))):
        if WRONG in g[i]:
            g[i] += b' (ours)'
        elif WRONG in w[i] and b'"right"' in g[i]:
            w[i] = g[i]
    return (want[0], b'\n'.join(w)), (got[0], b'\n'.join(g))


def compare(a, release, mine, case):
    """What differs, and in how many pieces the release fails."""
    name, start, pieces = case
    want, got = run(release, start, pieces), run(mine, start, pieces)
    failed = want[0] in CRASHED or b'dasm_link error' in want[1]
    if name.startswith('random-calls') and not failed:
        want, got = judged(want, got)
    if not failed:
        for _ in range(16):
            if want != got:
                want, got = steady(want, run(release, start, pieces), got)
        return ([] if want == got else [(pieces, want, got)]), 0
    if len(pieces) == 1:
        if name.startswith('random-calls'):
            return ([] if got[0] == 0 and WRONG not in got[1] else [(pieces, want, got)]), 1
        # ours has to stand, unless it is C that falls
        if pieces[0] in FATAL:
            return ([] if got[0] in CRASHED else [(pieces, want, got)]), 1
        return ([(pieces, want, got)] if got[0] in CRASHED or got[0] > 128 else []), 1
    half = len(pieces) // 2
    left, right = compare(a, release, mine, (name, start, pieces[:half])), compare(a, release, mine, (name, start, pieces[half:]))
    return left[0] + right[0], left[1] + right[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--bin', default='new')
    ap.add_argument('--lines', type=int, default=6)
    ap.add_argument('--width', type=int, default=240)
    ap.add_argument('--random', type=int, default=40)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('-j', type=int, default=8)
    ap.add_argument('--engine', default='luatex', choices=['luatex', 'texluajit'])
    a = ap.parse_args()
    global ENGINE
    ENGINE = a.engine
    release, mine = fonts.BINS[0] if a.engine == 'luatex' else os.path.join(ROOT, 'texlive-release/bin/ref'), os.path.join(ROOT, 'texlive-release/bin', a.bin)
    folder = tempfile.TemporaryDirectory(prefix='ffi')
    todo = cases(a.random, a.seed)
    if a.engine == 'texluajit':
        # ours has room for fewer callbacks, which here nobody gives back
        parts = lambda c: 20 if 'callback' in c[0] else len(c[2])
        todo = [('%s-%d' % (c[0], i), 'ffi=require"ffi" ' + c[1], c[2][i:i + parts(c)]) for c in todo for i in range(0, len(c[2]), parts(c))]
        todo += call_cases(max(a.random // 8, 1), a.seed, folder.name)
    todo = [c for c in todo if a.k in c[0]]
    bad = crashed = 0
    with ThreadPoolExecutor(a.j) as pool:
        for case, (found, lost) in zip(todo, pool.map(lambda c: compare(a, release, mine, c), todo)):
            crashed += lost
            bad += bool(found)
            for pieces, want, got in found:
                print('DIFF %s (%s, %s) %s' % (case[0], want[0], got[0], pieces[0][:300] if len(pieces) == 1 else ''))
                w, g = want[1].split(b'\n'), got[1].split(b'\n')
                n = 0
                for i in range(max(len(w), len(g))):
                    x, y = (w[i:i + 1] or [b'-'])[0], (g[i:i + 1] or [b'-'])[0]
                    if x != y:
                        n += 1
                        if a.v or n <= a.lines:
                            k = x.split(b'\t')[0]
                            if len(pieces) > 1 and k.isdigit() and int(k) < len(pieces):
                                print('  # ' + pieces[int(k)][:200])
                            print('  < %s\n  > %s' % (x[:a.width].decode('latin-1'), y[:a.width].decode('latin-1')))
                print('  %d lines of %d' % (n, len(w)))
    print('%d cases with %d pieces, %d differ%s' % (len(todo), sum(len(c[2]) for c in todo), bad, ', the release fails in %d' % crashed if crashed else ''))
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
