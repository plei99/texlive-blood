// Classes, virtual calls, templates, loops, switches, small and large returned aggregates.
#include <cstdio>
#include <cstring>
#include <vector>
#include <string>
#include <map>
#include <algorithm>
#include <functional>
#include <memory>
struct Shape { virtual ~Shape() { printf("~Shape\n"); } virtual double area() const = 0; virtual const char *name() const { return "shape"; } };
struct Sq : Shape { double s; Sq(double s) : s(s) {} double area() const override { return s * s; } };
struct Circ : Shape { double r; Circ(double r) : r(r) {} ~Circ() { printf("~Circ\n"); } double area() const override { return 3.25 * r * r; } const char *name() const override { return "circle"; } };
struct P2 { long a, b; };
struct D2 { double x, y; };
struct Big { int v[10]; };
__attribute__((noinline)) P2 mk(long a) { return {a, a * 2}; }
__attribute__((noinline)) D2 mkd(double a) { return {a, a / 2}; }
__attribute__((noinline)) Big mkb(int a) { Big b; for (int i = 0; i < 10; i++) b.v[i] = a * i; return b; }
__attribute__((noinline)) long sum(P2 p, D2 d, Big b) { long s = p.a + p.b + (long)d.x; for (int v : b.v) s += v; return s; }
static int g_init = printf("static init\n");
__attribute__((noinline)) int sw(int x) { switch (x) { case 1: case 7: return 10; case 2: x += 5; case 3: x *= 3; break; case -4: return x - 1; default: if (x > 100) goto out; x = 0; } return x; out: return -x; }
__attribute__((noinline)) int nest(int n) { int c = 0; for (int i = 0; i < n; i++) { for (int j = i; j < n; j++) { if ((i * j) % 7 == 3) continue; if (j > 40) break; if (i + j == 77) goto done; c += i ^ j; } if (c > 100000) return c; } done: return c * 2; }
template <class T> T clampv(T v, T lo, T hi) { return std::max(lo, std::min(v, hi)); }
int main(int argc, char **argv) {
  std::vector<std::unique_ptr<Shape>> v; v.emplace_back(new Sq(3)); v.emplace_back(new Circ(2)); v.emplace_back(new Sq(1.5));
  std::sort(v.begin(), v.end(), [](auto &a, auto &b) { return a->area() < b->area(); });
  for (auto &s : v) printf("%s %.4f\n", s->name(), s->area());
  std::map<std::string, int> m; const char *w[] = {"tex", "bibtex", "metafont", "tex", "a rather long key that needs the heap", "tex"};
  for (auto s : w) m[s]++; for (auto &[k, n] : m) printf("%s=%d\n", k.c_str(), n);
  std::string t = "abc"; for (int i = 0; i < 20; i++) t += std::to_string(i * 7); printf("%s %zu\n", t.c_str(), t.size());
  printf("%ld\n", sum(mk(argc + 4), mkd(9.5), mkb(3)));
  for (int x : {1, 7, 2, 3, -4, 50, 500}) printf("%d ", sw(x)); printf("\n");
  for (int n : {3, 20, 60, 90}) printf("%d ", nest(n)); printf("\n");
  int cap = 5; std::function<int(int)> f = [cap, &t](int z) { return z * cap + (int)t.size(); }; printf("%d\n", f(3));
  signed char sc = -5; unsigned char uc = 250; short sh = -300; printf("%d %d %d %d %u\n", sc >> 1, uc >> 1, sh / 7, clampv<int>(sh, -100, 100), (unsigned)sc);
  float fl = 1.1f; double d = fl; printf("%.9g %.17g %d %d\n", fl, d * 3, (int)-2.7, (int)(unsigned char)3.9f);
  unsigned long long h = 14695981039346656037ull; for (const char *p = "hash me"; *p; p++) h = (h ^ (unsigned char)*p) * 1099511628211ull; printf("%llx %d\n", h, __builtin_popcountll(h));
  return 3;
}
