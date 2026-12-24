#include <stdio.h>
#include <stdlib.h>
/* Every form of a*b+c that clang contracts on arm64, and the ones it does not. */
static double side(double x) { static int n; printf("s%d ", ++n); return x; }
int main(void)
{
  double r[7], t = 0; float f = 0;
  srand(5);
  for (int k = 0; k < 40; k++) {
    for (int i = 0; i < 7; i++) r[i] = rand() / 1e9 - 1;
    double a = r[0], b = r[1], c = r[2], d = r[3], e;
    float p = (float)a, q = (float)b, s = (float)c;
    printf("%a %a %a %a\n", a * b + c, c + a * b, a * b - c, c - a * b);
    printf("%a %a %a %a\n", a * b + c * d, a * b - c * d, -(a * b) + c, c - -(a * b));
    printf("%a %a %a\n", (e = a * b) + c, (double)(p * q) + c, (a * b) * c + d);
    printf("%a %a %a\n", (double)(p * q + s), (double)(p * q - s * p), a + b + c * d + a * d);
    t += a * b; t -= c * d; t *= 1.0 + a * 0.5; f += p * q; f -= s;
    r[k % 7] += r[0] * side(b);
    r[k % 7] -= side(a) * side(b);
    printf("%a %a %a %a\n", t, f, side(a) * b + side(c), side(c) - side(a) * b + 2.0 * a);
    printf("%a\n", r[k % 7]);
  }
  return 0;
}
