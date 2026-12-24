/* Statistical profiler for one process: DYLD_INSERT_LIBRARIES=sampler.dylib PROF_OUT=file prog ...
 * A second thread stops the main thread about once a millisecond and records where it is. (A SIGPROF
 * timer will not do: macOS delivers it at the next kernel entry, so system calls get all the blame.)
 * Writes the main program's load slide, then one line per sample: program counter, link register,
 * and the system function if the counter lies outside the program. */
#include <dlfcn.h>
#include <mach-o/dyld.h>
#include <mach/mach.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define MAX (1 << 20)
static unsigned long pcs[MAX], lrs[MAX];
static volatile int n, stop;
static thread_t target;
static pthread_t sampler;

static void *run(void *x)
{
  struct timespec ms = {0, 1000000};
  while (!stop && n < MAX) {
    arm_thread_state64_t s;
    mach_msg_type_number_t c = ARM_THREAD_STATE64_COUNT;
    nanosleep(&ms, 0);
    if (thread_suspend(target)) break;
    if (!thread_get_state(target, ARM_THREAD_STATE64, (thread_state_t)&s, &c)) {
      pcs[n] = arm_thread_state64_get_pc(s);
      lrs[n] = arm_thread_state64_get_lr(s);
      n++;
    }
    thread_resume(target);
  }
  return 0;
}

__attribute__((destructor)) static void done(void)
{
  stop = 1;
  if (!sampler) return;
  pthread_join(sampler, 0);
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
  target = mach_thread_self();
  pthread_create(&sampler, 0, run, 0);
}
