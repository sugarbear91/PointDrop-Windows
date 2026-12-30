#define MAX_FRAMES 512
#define wmain engine_entry
#include "../native/engine.c"
#undef wmain
#include <assert.h>
#include <psapi.h>
#include <string.h>

// This binary is only used on a disposable CI desktop, never shipped.
static int benchmark(void) {
    LARGE_INTEGER freq, begin, end;
    PROCESS_MEMORY_COUNTERS_EX mem = {0};
    double total=0, worst=0, load;
    if (!QueryPerformanceFrequency(&freq)) return 1;
    QueryPerformanceCounter(&begin);
    if (!load_plan() || count!=13 || !nframes) return 2;
    QueryPerformanceCounter(&end);
    load=(double)(end.QuadPart-begin.QuadPart)*1000.0/(double)freq.QuadPart;
    mem.cb=(DWORD)sizeof(mem);
    if (!GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS *)&mem,mem.cb)) return 3;
    int ok=display(-1,1);
    int samples=nframes<64 ? nframes : 64;
    for (int i=0;i<samples && ok;i++) {
        QueryPerformanceCounter(&begin);
        ok=display(i,0);
        QueryPerformanceCounter(&end);
        double ms=(double)(end.QuadPart-begin.QuadPart)*1000.0/(double)freq.QuadPart;
        total+=ms;
        if (ms>worst) worst=ms;
    }
    int restored=restore();
    if (!ok || restored) return 4;
    printf("BENCH frames=%d roles=%d load_ms=%.2f private_mib=%.2f update_avg_ms=%.3f update_max_ms=%.3f\n",
           nframes,count,load,(double)mem.PrivateUsage/(1024.0*1024.0),total/samples,worst);
    return 0;
}

int main(int argc, char **argv) {
    if (argc==2 && strcmp(argv[1],"--bench")==0) return benchmark();
    nframes=1;
    assert(select_frame(-1,0,1,0)==-1);
    assert(select_frame(-1,1,1,0)==0);
    assert(select_frame(0,1,300,100)==0);
    assert(select_frame(0,0,320,100)==-1);
    nframes=3;
    assert(select_frame(0,1,99,100)==0);
    assert(select_frame(0,1,100,100)==1);
    assert(select_frame(1,1,200,200)==2);
    assert(select_frame(2,1,300,300)==0);
    assert(select_frame(2,0,290,300)==-1);
    assert(select_frame(-1,1,291,300)==0);
    puts("PASS: pressed, held, release, delay, loop and restart");
    return 0;
}
