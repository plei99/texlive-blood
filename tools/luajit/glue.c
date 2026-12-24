/* What LuaJIT's assembly VM offers to C, around the lifted interpreter `lj_vm_run`.
**
** The VM keeps a frame of 0xd0 bytes per C call and unwinds by loading an old frame into `sp`. Here
** each entry owns such a frame followed by a jmp_buf, and unwinding is a longjmp to it.
*/
#include <setjmp.h>
#include <string.h>

#include "lj_obj.h"
#include "lj_ctype.h"
#include "lj_ccall.h"
#include "lj_ccallback.h"
#include "lj_err.h"
#include "lj_frame.h"
#include "lj_vm.h"
#include "lj_vm_glue.h"

#define FRAME 0xd0

typedef struct VMFrame {
  union { char bytes[FRAME]; uint64_t align; } c;
  uint64_t pc, a0, a1;
  jmp_buf jb;
} VMFrame;

extern uint64_t lj_vm_run(uint64_t pc, uint64_t sp, uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3);

static uint64_t enter(uint32_t pc, uint64_t a0, uint64_t a1, uint64_t a2, uint64_t a3)
{
  VMFrame f;
  if (_setjmp(f.jb) == 0)
    return lj_vm_run(pc, (uint64_t)(f.c.bytes + FRAME), a0, a1, a2, a3);
  return lj_vm_run(f.pc, (uint64_t)f.c.bytes, f.a0, f.a1, 0, 0);
}

static LJ_NORET void unwind(uint32_t pc, void *cframe, uint64_t a1)
{
  VMFrame *f = (VMFrame *)cframe;
  f->pc = pc;
  f->a0 = (uint64_t)cframe;
  f->a1 = a1;
  _longjmp(f->jb, 1);
}

void lj_vm_call(lua_State *L, TValue *base, int nres1)
{
  enter(VM_CALL, (uint64_t)L, (uint64_t)base, (uint32_t)nres1, 0);
}

int lj_vm_pcall(lua_State *L, TValue *base, int nres1, ptrdiff_t ef)
{
  return (int)enter(VM_PCALL, (uint64_t)L, (uint64_t)base, (uint32_t)nres1, (uint64_t)ef);
}

int lj_vm_cpcall(lua_State *L, lua_CFunction func, void *ud, lua_CPFunction cp)
{
  return (int)enter(VM_CPCALL, (uint64_t)L, (uint64_t)func, (uint64_t)ud, (uint64_t)cp);
}

int lj_vm_resume(lua_State *L, TValue *base, int nres1, ptrdiff_t ef)
{
  return (int)enter(VM_RESUME, (uint64_t)L, (uint64_t)base, (uint32_t)nres1, (uint64_t)ef);
}

void lj_vm_unwind_c(void *cframe, int errcode)
{
  unwind(VM_UNWIND_C, cframe, (uint32_t)errcode);
}

void lj_vm_unwind_ff(void *cframe)
{
  unwind(VM_UNWIND_FF, cframe, 0);
}

int32_t lj_vm_modi(int32_t a, int32_t b)
{
  uint32_t x = a < 0 ? 0u - (uint32_t)a : (uint32_t)a, y = b < 0 ? 0u - (uint32_t)b : (uint32_t)b;
  uint32_t r = x % y;                           /* the VM never passes b == 0 */
  if (r != 0 && (a ^ b) < 0) r -= y;
  if ((int32_t)(r ^ (uint32_t)b) < 0) r = 0u - r;
  return (int32_t)r;
}

/* -- Callbacks from C functions ------------------------------------------ */

/* The original writes machine code for each callback. Here every slot has ready-made functions, one per
** way of returning (integer or FP register) and per amount of stack arguments. The amount must be exact:
** a callee may use its argument area as scratch space, so claiming more would overwrite the caller. */

static CTState *owner;

typedef struct { long i; double d; } Ret;

static Ret callback(uint32_t slot, long *g, double *f, long *s)
{
  CTState *cts = owner;
  VMFrame v;
  Ret r;
  lua_State *L;
  memcpy(cts->cb.gpr, g, sizeof(cts->cb.gpr));
  memcpy(cts->cb.fpr, f, sizeof(cts->cb.fpr));
  cts->cb.stack = (intptr_t *)s;
  cts->cb.slot = slot;
  *(CTState **)(v.c.bytes + 8) = cts;           /* SAVE_PC; anything but a real one */
  L = lj_ccallback_enter(cts, v.c.bytes);
  if (_setjmp(v.jb) == 0)
    lj_vm_run(VM_CALLBACK, (uint64_t)v.c.bytes, (uint64_t)L, 0, 0, 0);
  else
    lj_vm_run(v.pc, (uint64_t)v.c.bytes, v.a0, v.a1, 0, 0);
  r.i = cts->cb.gpr[0];
  r.d = cts->cb.fpr[0].d;
  return r;
}

#define REGS long a0, long a1, long a2, long a3, long a4, long a5, long a6, long a7, \
  double d0, double d1, double d2, double d3, double d4, double d5, double d6, double d7
#define S0
#define S2 , long s0, long s1
#define S4 S2, long s2, long s3
#define S6 S4, long s4, long s5
#define S8 S6, long s6, long s7
#define S10 S8, long s8, long s9
#define L0 0
#define L2 s0, s1
#define L4 L2, s2, s3
#define L6 L4, s4, s5
#define L8 L6, s6, s7
#define L10 L8, s8, s9
#define BODY(n, L, m) \
  long g[8] = {a0, a1, a2, a3, a4, a5, a6, a7}, s[] = {L}; \
  double f[8] = {d0, d1, d2, d3, d4, d5, d6, d7}; \
  return callback(n, g, f, s).m;
#define ONE(n, k) \
  static long int_##n##_##k(REGS S##k) { BODY(0##n, L##k, i) } \
  static double fp_##n##_##k(REGS S##k) { BODY(0##n, L##k, d) }
#define EIGHT(X, n, k) X(n##0, k) X(n##1, k) X(n##2, k) X(n##3, k) X(n##4, k) X(n##5, k) X(n##6, k) X(n##7, k)
#define ALL(X, k) EIGHT(X, 0, k) EIGHT(X, 1, k) EIGHT(X, 2, k) EIGHT(X, 3, k) \
  EIGHT(X, 4, k) EIGHT(X, 5, k) EIGHT(X, 6, k) EIGHT(X, 7, k)
ALL(ONE, 0) ALL(ONE, 2) ALL(ONE, 4) ALL(ONE, 6) ALL(ONE, 8) ALL(ONE, 10)
#define INT(n, k) (void *)int_##n##_##k,
#define FP(n, k) (void *)fp_##n##_##k,
#define BOTH(k) { ALL(INT, k) }, { ALL(FP, k) }
static void *const slots[12][VM_CALLBACKS] = { BOTH(0), BOTH(2), BOTH(4), BOTH(6), BOTH(8), BOTH(10) };

/* Pointer for a slot whose callback has function type `ct`. */
void *lj_vm_callback_ptr(CTState *cts, uint32_t slot, CType *ct)
{
  uint32_t ngpr = 0, nfpr = 0, nsp = 0;
  int fp = ctype_isfp(ctype_rawchild(cts, ct)->info) != 0;
  CTypeID fid = ct->sib;
  while (fid) {
    CType *ctf = ctype_get(cts, fid);
    if (!ctype_isattrib(ctf->info)) {
      CType *cta = ctype_rawchild(cts, ctf);
      uint32_t *n = ctype_isfp(cta->info) ? &nfpr : &ngpr;
      if (*n < 8) (*n)++;
      else nsp = ((nsp + cta->size - 1) & ~(cta->size - 1)) + cta->size;
    }
    fid = ctf->sib;
  }
  nsp = (nsp + 15) / 16;
  return owner == cts && nsp < 6 ? slots[2 * nsp + fp][slot] : NULL;
}

uint32_t lj_vm_callback_slot(CTState *cts, void *p)
{
  uint32_t i;
  if (owner == cts)
    for (i = 0; i < 12 * VM_CALLBACKS; i++)
      if (slots[0][i] == p)
        return i % VM_CALLBACKS;
  return ~0u;
}

int lj_vm_callback_claim(CTState *cts)
{
  if (owner == NULL) owner = cts;
  return owner == cts;
}

void lj_vm_callback_release(CTState *cts)
{
  if (owner == cts) owner = NULL;
}
