/* setjmp/longjmp the way Lua, libpng and MetaPost use it. */
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
struct job { struct job *prev; jmp_buf b; volatile int status; } *top;
static int depth, log_[8], nlog;
static void fail(int code) { top->status = code; longjmp(top->b, 1); }
static int deep(int n, int k) { char pad[100]; memset(pad, n, sizeof pad); if (n == 0) { if (k) fail(k); return 1; } return deep(n - 1, k) + pad[5]; }
static int protected(int (*f)(int, int), int n, int k, int *out) {
    struct job j; int saved = depth, tag = n * 100 + k; j.status = 0; j.prev = top; top = &j;
    if (setjmp(j.b) == 0) { depth++; *out = f(n, k); log_[nlog++ & 7] = tag; }
    top = j.prev; depth = saved;
    return j.status * 1000 + tag;
}
static int nested(int n, int k) { int r = 0, s = protected(deep, n, k, &r); if (s > 3000) fail(9); return s + r; }
int main(void) {
    int i, r = -1; jmp_buf e; volatile int tries = 0;
    for (i = 0; i < 6; i++) { r = -1; int s = protected(i & 1 ? nested : deep, 7 + i, i > 2 ? i : 0, &r); printf("%d: %d %d depth %d\n", i, s, r, depth); }
    if (setjmp(e) < 3) { tries++; longjmp(e, tries); }
    printf("tries %d log %d %d\n", tries, nlog, log_[1]); return 0;
}
