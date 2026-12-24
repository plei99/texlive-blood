/* Prototypes of everything the VM calls, in the form tools/luajit/lift.py reads them. */
#include <math.h>
#include "lj_obj.h"
#include "lj_buf.h"
#include "lj_ccallback.h"
#include "lj_dispatch.h"
#include "lj_err.h"
#include "lj_func.h"
#include "lj_gc.h"
#include "lj_lib.h"
#include "lj_meta.h"
#include "lj_state.h"
#include "lj_str.h"
#include "lj_strfmt.h"
#include "lj_tab.h"
#include "lj_vm.h"
extern void lj_ffh_coroutine_wrap_err(lua_State *L, lua_State *co);
#define REF(f) (void *)f,
void *decls[] = {
  REF(acos) REF(asin) REF(atan) REF(atan2) REF(cos) REF(cosh) REF(exp) REF(fmod) REF(frexp) REF(ldexp)
  REF(lj_buf_putstr_lower) REF(lj_buf_putstr_reverse) REF(lj_buf_putstr_upper) REF(lj_buf_tostr)
  REF(lj_ccallback_enter) REF(lj_ccallback_leave) REF(lj_dispatch_call) REF(lj_dispatch_ins)
  REF(lj_dispatch_profile) REF(lj_ffh_coroutine_wrap_err) REF(lj_func_closeuv) REF(lj_func_newL_gc)
  REF(lj_gc_barrieruv) REF(lj_gc_step) REF(lj_gc_step_fixtop) REF(lj_meta_arith) REF(lj_meta_call)
  REF(lj_meta_cat) REF(lj_meta_comp) REF(lj_meta_equal) REF(lj_meta_equal_cd) REF(lj_meta_for)
  REF(lj_meta_istype) REF(lj_meta_len) REF(lj_meta_tget) REF(lj_meta_tset) REF(lj_state_growstack)
  REF(lj_str_new) REF(lj_strfmt_number) REF(lj_tab_dup) REF(lj_tab_get) REF(lj_tab_getinth)
  REF(lj_tab_len) REF(lj_tab_new) REF(lj_tab_newkey) REF(lj_tab_next) REF(lj_tab_reasize)
  REF(lj_tab_setinth) REF(log) REF(log10) REF(modf) REF(pow) REF(sin) REF(sinh) REF(tan) REF(tanh) REF(lj_vm_resume)
};
