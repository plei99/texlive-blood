// Exceptions: matching, cleanup order, rethrow, nesting, propagation through translated frames.
#include <cstdio>
#include <stdexcept>
#include <string>
#include <sstream>
#include <iostream>
struct Tr { const char *n; Tr(const char *n) : n(n) { printf("+%s\n", n); } ~Tr() { printf("-%s\n", n); } };
struct Base { int a = 1; virtual ~Base() {} };
struct Other { int o = 5; virtual ~Other() {} };
struct Err : Other, Base { int code; Err(int c) : code(c) { a = c * 2; } };
struct MyEx : std::runtime_error { using std::runtime_error::runtime_error; };
__attribute__((noinline)) int f(int k) {
  Tr t("f");
  switch (k) { case 0: return 7; case 1: throw 42; case 2: throw Err(9); case 3: throw MyEx("my message"); case 4: throw std::string("text"); case 5: throw "literal"; }
  return std::string("abc").at(k > 6 ? 1 : 0);
}
__attribute__((noinline)) int g(int k) { Tr t("g"); try { return f(k) + 1; } catch (int i) { printf("int %d\n", i); throw; } catch (const MyEx &e) { Tr u("in handler"); throw std::logic_error(std::string("wrapped ") + e.what()); } }
int main() {
  for (int k = 0; k < 7; k++) {
    try { printf("ret %d\n", g(k)); }
    catch (int i) { printf("outer int %d\n", i); }
    catch (Base &b) { printf("base %d\n", b.a); }
    catch (const std::exception &e) { printf("std %s\n", e.what()); }
    catch (const char *s) { printf("cstr %s\n", s); }
    catch (...) { printf("other\n"); }
  }
  try { try { throw 1; } catch (int) { try { throw 2.5; } catch (double d) { printf("inner %g\n", d); } throw; } } catch (int i) { printf("again %d\n", i); }
  std::ostringstream os; os << "n=" << 5 << ' ' << 2.5 << " " << std::string("z") << std::hex << 255; printf("%s\n", os.str().c_str());
  std::istringstream is("12 abc 3.5"); int n; std::string s; double d; is >> n >> s >> d; std::cout << n << s << d << std::endl;
  return 0;
}
