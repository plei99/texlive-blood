/* LuaJIT's lj_vm_ffi_call: call any C function with the registers and stack slots of a CCallState. */
#include <string.h>

#include "lj_obj.h"
#include "lj_ccall.h"

typedef struct { long r[2]; } IntRet;
typedef struct { double r[4]; } FpRet;
typedef struct { char r[4096]; } MemRet;

#define REGS long, long, long, long, long, long, long, long, \
  double, double, double, double, double, double, double, double
#define S4 long, long, long, long
#define R(i) cc->gpr[i]
#define F(i) cc->fpr[i].d
#define AREGS R(0), R(1), R(2), R(3), R(4), R(5), R(6), R(7), F(0), F(1), F(2), F(3), F(4), F(5), F(6), F(7)
#define A4(i) cc->stack[i], cc->stack[i+1], cc->stack[i+2], cc->stack[i+3]
#define CALL(T, r) \
  if (n == 0) r = ((T (*)(REGS))cc->func)(AREGS); \
  else if (n <= 4) r = ((T (*)(REGS, S4))cc->func)(AREGS, A4(0)); \
  else if (n <= 8) r = ((T (*)(REGS, S4, S4))cc->func)(AREGS, A4(0), A4(4)); \
  else if (n <= 16) r = ((T (*)(REGS, S4, S4, S4, S4))cc->func)(AREGS, A4(0), A4(4), A4(8), A4(12)); \
  else r = ((T (*)(REGS, S4, S4, S4, S4, S4, S4, S4, S4))cc->func)(AREGS, A4(0), A4(4), A4(8), A4(12), \
    A4(16), A4(20), A4(24), cc->stack[28], cc->stack[29], cc->stack[30], 0L);

/* `kind` says where the callee leaves its result: 0 integer registers, 1 FP registers, 2 memory. */
void lj_vm_ffi_call_kind(CCallState *cc, int kind, size_t size)
{
  int n = (cc->nsp + 7) / 8;
  if (kind == 1) {
    FpRet r;
    CALL(FpRet, r)
    memcpy(cc->fpr, &r, sizeof(r));
  } else if (kind == 2) {
    MemRet r;
    CALL(MemRet, r)
    memcpy(cc->retp, &r, size < sizeof(r) ? size : sizeof(r));
  } else {
    IntRet r;
    CALL(IntRet, r)
    memcpy(cc->gpr, &r, sizeof(r));
  }
}
