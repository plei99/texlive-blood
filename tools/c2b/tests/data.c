#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <stddef.h>
#include <ctype.h>
#include <math.h>
#include <limits.h>
typedef union { struct { int rh; union { int lh; struct { short b1, b0; } u; } v; } hh; double gr; unsigned char q[8]; } mw;
static mw mem[50]; enum col { RED, GREEN = 5, BLUE };
struct opt { const char *name; int (*fn)(int); enum col c; unsigned f:3, g:7; signed h:4; double d; struct { char t[6]; long n; } in; };
static int inc(int x) { return x + 1; } static int dbl(int x) { return x * 2; }
static struct opt opts[] = { { "inc", inc, GREEN, 5, 99, -3, 1.5, { "abc", -7L } }, { .name = "dbl", .fn = dbl, .in = { .n = 1L << 40 } }, { 0 } };
static const char *msgs[] = { "one\n", "tw\"o", "\303\251\0x", "" }; static int grid[3][4] = { { 1, 2 }, { 0, 0, 7 } }; int *gp = &grid[1][2]; char buf[] = "hello"; float ff = 0.1f;
static const char *const *mp = msgs + 1;
static struct opt mk(int n) { struct opt o; memset(&o, 0, sizeof o); o.in.n = n; o.name = "made"; o.g = n; o.h = -n; return o; }
static long total(struct opt o) { o.in.n++; return o.in.n + o.g + o.h; }
static int cmp(const void *a, const void *b) { return *(const int *)a - *(const int *)b; }
static void say(const char *fmt, ...) { char b[200]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap); fputs(b, stdout); }
static int sum(int n, ...) { va_list ap, aq; int s = 0; double d; va_start(ap, n); va_copy(aq, ap); while (n--) s += va_arg(ap, int); d = va_arg(ap, double); s += (int)d; s += va_arg(aq, int); va_end(ap); return s; }
static int counter(void) { static int n = 3; static char seen[4] = { 1, 2 }; return n++ + seen[1]; }
static void kr(a, p) short a; char *p; { *p = a; }
static void bump(int *p) { (*p)++; }
int main(void) { int i, a[6] = { 5, 3, 9, 1 }, x = 4; struct opt *o, l = opts[0]; char c = (char)200; unsigned char uc = 200; signed char sc = -1; unsigned u = 3000000000u; long long ll = -5; char tmp[8] = "ab"; double dd; size_t z;
  for (o = opts; o->name; o++) say("%s %d %d %u %u %d %g [%s] %ld\n", o->name, o->fn(10), o->c, o->f, o->g, o->h, o->d, o->in.t, o->in.n);
  mem[3].hh.rh = 0x01020304; mem[3].hh.v.u.b0 = -2; mem[3].hh.v.u.b1 = 77; printf("%d %d %d %d %zu\n", mem[3].q[0], mem[3].hh.v.lh, (int)sizeof(mw), (int)sizeof(struct opt), offsetof(struct opt, in.n));
  mem[4] = mem[3]; mem[4].hh.rh += 5; mem[4].hh.rh <<= 2; printf("%x %d\n", mem[4].hh.rh, mem[4].hh.v.u.b1);
  qsort(a, 6, sizeof(int), cmp); for (i = 0; i < 6; i++) printf("%d ", a[i]); printf("| %d %s %s %s %.9g\n", *gp, *mp, msgs[2], buf, ff);
  printf("%d %d %d %d %u %lld %d %d\n", c, uc, sc, c >> 1, u / 7, ll / 2, (int)(ll % 3), u > ll);
  printf("%ld %ld %d %d\n", total(mk(9)), total(l), counter(), counter() + sum(3, 1, 2, 3, 4.5)); kr(65, tmp + 1); bump(&x); l.f--; l.g += 100; l.h ^= 5; printf("%s %d %d %d %d\n", tmp, x, l.f, l.g, l.h);
  i = 5; i += i > 3 ? 2 : 1; i = i++ + 0; { int *p = a; *p++ += 10; *++p -= 1; printf("%d %d %d %d %ld\n", i, a[0], a[2], *p, (long)(p - a)); }
  dd = 7.9; printf("%d %d %u %.3f %.3f %d %d\n", (int)dd, (int)-dd, (unsigned char)dd, sqrt(dd), floor(-dd), isalpha('q') != 0, toupper('q')); x = INT_MIN; x -= 1; z = strlen(buf); printf("%d %zu %d %d %d\n", x, z, x ? 3 : 4, !z, ~x); x = (i = 3, i + 1); printf("%d %s\n", x, z > 3 && buf[0] == 'h' || !buf[1] ? "yes" : "no");
  { int v = 0; sscanf("42 zz", "%d %s", &v, tmp); fprintf(stderr, "%d%s\n", v, tmp); } u = 1u << 31; printf("%d %u %lu %d\n", (int)(u >> 31), -u, (unsigned long)(int)-1, (short)70000); for (i = 0; i < 300; i += 100) printf("%c%c", "xyz"[i / 100], i ? ',' : '\n'); puts(""); exit(x); }
