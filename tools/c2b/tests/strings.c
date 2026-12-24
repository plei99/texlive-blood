#include <stdio.h>
#include <string.h>
#include <ctype.h>
static void up(char *s){ while(*s){ *s=toupper(*s); s++; } }
static int eq(char*a,char*b){ char x[256],y[256]; strcpy(x,a); strcpy(y,b); up(x); up(y); return strcmp(x,y)==0; }
static void style(char *w){
  if (eq(w,"VOICES")) puts("v"); else if (eq(w,"CLEFS")) puts("c"); else if (eq(w,"VOCAL")) puts("o"); else if (eq(w,"CHORAL")||eq(w,"GROUP")) { if (eq(w,"CHORAL")) puts("h"); else puts("g"); } else if (eq(w,"CONTINUO")) puts("n"); else puts("unknown"); }
int main(int c,char**v){ char b[64]; strcpy(b,"Voices"); style(b); strcpy(b,"Clefs"); style(b); strcpy(b,"Vocal"); style(b); strcpy(b,"Group"); style(b); strcpy(b,"Choral"); style(b); strcpy(b,"Continuo"); style(b); return 0;}
