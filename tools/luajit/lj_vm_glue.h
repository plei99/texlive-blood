/* Interfaces between LuaJIT's C sources and tools/luajit/glue.c. */
#ifndef LJ_VM_GLUE_H
#define LJ_VM_GLUE_H
#include <stddef.h>
#include <stdint.h>
#define VM_CALLBACKS 64
struct CTState;
struct CType;
struct CCallState;
extern void lj_vm_ffi_call_kind(struct CCallState *cc, int kind, size_t size);
extern void *lj_vm_callback_ptr(struct CTState *cts, uint32_t slot, struct CType *ct);
extern uint32_t lj_vm_callback_slot(struct CTState *cts, void *p);
extern int lj_vm_callback_claim(struct CTState *cts);
extern void lj_vm_callback_release(struct CTState *cts);
#endif
