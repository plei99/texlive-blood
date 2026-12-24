#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* goto, switch fallthrough, nested exits, do/while with continue */
static int sw(int x) { int r = 0; switch (x) { case 0: r += 1; case 1: r += 10; break; case 2: case 3: r = 5; if (x == 3) break; r++; default: r += 100; case 9: r += 1000; } return r; }
static int fwd(int n) { int i, j, s = 0; for (i = 0; i < n; i++) { for (j = 0; j < n; j++) { if (i * j == 42) goto found; if (j > i) goto next; s += j; } next: s++; } return -s; found: return s; }
static int back(int n) { int k = 0; again: k++; if (k < n) { if (k % 3 == 0) { k += 2; goto again; } goto again; } return k; }
static int cross(int n) { int s = 0; if (n > 3) goto mid; s = 1; top: s += n; mid: s *= 2; if (s > 0 && s < 100) goto top; return s; }
static int into(int n) { int s = 0; if (n == 1) goto inside; while (n-- > 0) { s += 3; if (n == 2) { inside: s += 50; } s++; } return s; }
static int crossarm(int c) { int r = 0; reswitch: switch (c) { case 1: r += 1; c = 3; goto reswitch; case 2: r += 2; goto shared; case 3: r += 4; shared: r += 100; break; case 4: do { r++; if (r == 3) continue; if (r > 6) break; } while (r < 50); break; default: return -1; } return r; }
static int loops(void) { int i = 0, s = 0; do { i++; if (i & 1) continue; s += i; } while (i < 10); while (1) { if (++i > 20) break; switch (i) { case 12: continue; case 15: goto out; } s += i; } out: return s * 100 + i; }
static int sidecond(const char *p) { int n = 0; char c; while ((c = *p++) != 0 && c != 'z') n += c == 'a' ? 2 : 1; return n; }
int main(int argc, char **argv) { int i; for (i = -1; i < 11; i++) printf("%d:%d %d %d %d %d %d\n", i, sw(i), fwd(i), back(i), cross(i), into(i), crossarm(i));
  printf("%d %d %d\n", loops(), sidecond("banana split z no"), argc); return 7; }
