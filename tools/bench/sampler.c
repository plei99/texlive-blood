/* Statistical profiler for one process: DYLD_INSERT_LIBRARIES=sampler.dylib PROF_OUT=file prog ...
 * Writes the load slide of the main program, then one program counter (and system symbol) per millisecond of CPU time. */
#include <dlfcn.h>
#include <mach-o/dyld.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/time.h>
#include <sys/ucontext.h>

static unsigned long pcs[1 << 20];
static unsigned long lrs[1 << 20];
static volatile int n;

static void tick(int s, siginfo_t *i, void *c)
{
  if (n < 1 << 20) {
    pcs[n] = ((ucontext_t *)c)->uc_mcontext->__ss.__pc;
    lrs[n] = ((ucontext_t *)c)->uc_mcontext->__ss.__lr;
    n++;
  }
}

__attribute__((destructor)) static void done(void)
{
  struct itimerval z = {{0, 0}, {0, 0}};
  setitimer(ITIMER_PROF, &z, 0);
  FILE *f = fopen(getenv("PROF_OUT"), "w");
  if (!f) return;
  int m = 0;
  while (_dyld_get_image_header(m)->filetype != MH_EXECUTE) m++;
  fprintf(f, "%lx\n", (long)_dyld_get_image_vmaddr_slide(m));
  for (int i = 0; i < n; i++) {
    Dl_info d;
    int sys = dladdr((void *)pcs[i], &d) && d.dli_fbase != (void *)_dyld_get_image_header(m);
    fprintf(f, "%lx %lx %s\n", pcs[i], lrs[i], sys && d.dli_sname ? d.dli_sname : "-");
  }
  fclose(f);
}

__attribute__((constructor)) static void start(void)
{
  if (!getenv("PROF_OUT")) return;
  struct sigaction a = {0};
  a.sa_sigaction = tick;
  a.sa_flags = SA_SIGINFO | SA_RESTART;
  sigaction(SIGPROF, &a, 0);
  struct itimerval t = {{0, 1000}, {0, 1000}};
  setitimer(ITIMER_PROF, &t, 0);
}
