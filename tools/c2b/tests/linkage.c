#include <stdio.h>
/* `static` on the first declaration holds for the later ones. */
static int twice(int);
static int count;
int main(void) { count = 3; printf("%d %d\n", twice(4), count); return 0; }
int twice(int x) { return 2 * x + count; }
