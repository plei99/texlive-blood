/* Evaluation order, bit-fields and switch shapes that real programs depend on. */
#include <stdio.h>
struct B { unsigned a:1, b:1, c:3; int s:5; unsigned char k; } g = {1, 1, 5, -3, 7};
static int n; static int arr[8]; static int *p = arr;
static int bump(void) { n++; return n * 10; }
static int move(void) { p = arr + 4; return 9; }
static int nested(int v, int w) {
    switch (v) { int q;
    case 1: if (w) { case 2: q = 20; } else { case 3: q = 30; } return q;
    case 4: q = 1; do { q += 5; case 5: q = v + 1; } while (q < 3); return q;
    default: return -1; }
}
int main(void) {
    struct B x = {0};
    x.a = x.b = 1; printf("%d %d %d\n", x.a, x.b, x.c);
    x.a = x.b = 0; printf("%d %d %d\n", x.a, x.b, x.c);
    x.c = x.s = -2; printf("%d %d\n", x.c, x.s);
    x.c += 3; x.s--; printf("%d %d %d\n", x.c, x.s, g.s);
    arr[n] = bump(); printf("%d %d\n", arr[0], arr[1]);
    *p = move(); printf("%d %d\n", arr[0], arr[4]);
    n = 1; arr[n] += bump(); printf("%d %d\n", arr[1], arr[2]);
    n = 5; n += bump(); printf("%d\n", n);
    for (int i = 0; i < 7; i++) printf("%d,%d ", nested(i, 0), nested(i, 1));
    printf("\n"); return 0;
}
