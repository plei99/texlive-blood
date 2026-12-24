// Control flow with no structured equivalent: jumps into loops, crossing gotos, Duff's device, state machines.
#include <cstdio>
#include <cstring>
#include <initializer_list>
#define NI __attribute__((noinline))
NI int into(int n, int k) { int s = 0, i = 0; if (k & 1) goto mid; for (; i < n; i++) { s += i; if (s % 11 == 7) goto out; mid: s ^= k; if (s > 900) goto top; } out: return s; top: i += 3; k++; if (i < 2 * n) goto mid; return -s; }
NI int cross(int n) { int a = 0, b = 1; L1: a += n; if (a > 100) goto L3; L2: b += a; if (b % 3 == 0) goto L1; if (b % 5 == 0) { n--; goto L3; } a++; goto L2; L3: b -= n; if (b > 50 && n > 0) { n -= 2; if (n & 1) goto L2; goto L1; } return a * 1000 + b; }
NI void duff(char *to, const char *from, int count) { int n = (count + 7) / 8; switch (count % 8) { case 0: do { *to++ = *from++; case 7: *to++ = *from++; case 6: *to++ = *from++; case 5: *to++ = *from++; case 4: *to++ = *from++; case 3: *to++ = *from++; case 2: *to++ = *from++; case 1: *to++ = *from++; } while (--n > 0); } }
NI int machine(const char *p) { int depth = 0, words = 0, nums = 0;
 st_start: switch (*p) { case 0: goto st_end; case '(': p++; depth++; goto st_open; case ' ': p++; goto st_start; default: if (*p >= '0' && *p <= '9') goto st_num; goto st_word; }
 st_open: if (*p == ')') { p++; depth--; goto st_start; } if (*p == '(') { depth += 2; p++; goto st_open; } goto st_start;
 st_num: nums++; while (*p >= '0' && *p <= '9') p++; if (*p == '.') { p++; goto st_num; } if (*p == '(') goto st_open; goto st_start;
 st_word: words++; while (*p && *p != ' ' && *p != ')') { if (*p == '-') { p++; goto st_num; } p++; } if (*p == ')') { p++; depth--; goto st_open; } goto st_start;
 st_end: return depth * 10000 + words * 100 + nums; }
struct M { short v[4]; unsigned char b; float f; };
NI float mix(M *m, int n) { float t = 0; for (int i = 0; i < n; i++) { switch (m[i].b & 3) { case 0: t += m[i].f; continue; case 1: for (short s : m[i].v) { if (s < 0) goto neg; t += s; } break; case 2: neg: t *= 0.5f; break; default: return t; } t -= 1; } return t; }
int main() {
  for (int k = 0; k < 6; k++) printf("%d ", into(20 + k, k)); printf("\n");
  for (int n = 1; n < 9; n++) printf("%d ", cross(n)); printf("\n");
  char b[64]; for (int c : {1, 7, 8, 9, 30}) { memset(b, '.', 40); b[40] = 0; duff(b, "abcdefghijklmnopqrstuvwxyz0123456789", c); puts(b); }
  for (auto s : {"", "(a b) c12 3.4", "((x) 5-6 y-7 (8(9)))", "a-1.2(b) c"}) printf("%d ", machine(s)); printf("\n");
  M m[5] = {{{1, 2, 3, 4}, 0, 2.5f}, {{1, 2, -3, 4}, 1, 1}, {{5, 6, 7, 8}, 1, 1}, {{0}, 2, 3}, {{1}, 3, 9}}; printf("%g %g\n", mix(m, 5), mix(m, 3));
}
