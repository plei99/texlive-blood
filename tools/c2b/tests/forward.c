/* Records declared before they are defined, and tables of them. */
#include <stdio.h>
typedef struct Opt Opt;
int count(const Opt *o, int n);
struct Opt { const char *name; int ch; union { int i; double d; } u; };
static const Opt table[] = {{"alpha", 'a', {1}}, {"beta", 'b', {2}}, {0, 0, {.d = 2.5}}};
Opt global = {"g", 'g', {7}};
int count(const Opt *o, int n) { int k = 0; while (n--) if (o[n].name) k += o[n].ch; return k; }
int main(void) {
    Opt local = {"loc", 'l', {3}}, copy = table[1];
    printf("%d %s %s %g %s %d %s\n", count(table, 3), table[0].name, copy.name, table[2].u.d, global.name, global.u.i, local.name);
    return 0;
}
