#include <stdio.h>
/* A float literal keeps single precision when it is widened. */
static const double table[] = { 0.1f, 1.5849625007211563f, 2.3f, -0.7f, 1 / 3.0f, 16777217 };
static const float narrow[] = { 0.1, 1e-3, 3 };
int main(void)
{
  double a = 0.1f, b = 3.3; float c = 0.1, d = 16777217;
  for (int i = 0; i < 6; i++) printf("%a ", table[i]);
  for (int i = 0; i < 3; i++) printf("%a ", narrow[i]);
  printf("%a %a %a %a %a %d %d\n", a, b + 0.2f, c * 0.3f, d, (double)-0.9f, 0.1f == 0.1, c == 0.1f);
  printf("%d %a %a\n", (int)(0.7f * 10), a > 0.1 ? 1.1f : 2.2, (float)0.1 + 0.2);
  return 0;
}
